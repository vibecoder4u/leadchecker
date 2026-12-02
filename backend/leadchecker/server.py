"""Local MVP HTTP API for LeadChecker (stdlib only).

Run from backend/: python -m leadchecker.server
This server is intentionally bound to 127.0.0.1. It has no user authentication
or tenant isolation and must not be exposed to the public internet.
"""
from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .industries import list_playbooks, get_playbook
from .pipeline import ImportValidationError, analyze_leads, import_csv
from .scoring import score_lead

BACKEND_DIR = Path(__file__).resolve().parents[1]
WEB_DIR = BACKEND_DIR.parent / "web"
DB_PATH = Path(os.environ.get("LEADCHECKER_DB_PATH", BACKEND_DIR / "data" / "leadchecker.sqlite3"))
MAX_BODY = 1_100_000


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS leads (
        id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL, industry TEXT NOT NULL,
        full_name TEXT NOT NULL, phone TEXT NOT NULL DEFAULT '', email TEXT NOT NULL DEFAULT '',
        source TEXT NOT NULL DEFAULT 'manual', need TEXT NOT NULL DEFAULT '',
        consent_status TEXT NOT NULL DEFAULT 'unknown', stage TEXT NOT NULL,
        score INTEGER NOT NULL, score_band TEXT NOT NULL, score_reasons TEXT NOT NULL,
        lead_type TEXT NOT NULL DEFAULT 'inbound', created_at TEXT NOT NULL
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_leads_workspace_industry ON leads(workspace_id, industry)")
    db.commit()
    return db


def serialize(row):
    item = dict(row)
    item["name"] = item.pop("full_name")
    item["type"] = item.pop("lead_type")
    item["score_reasons"] = json.loads(item["score_reasons"])
    return item


def save_lead(db, data, industry):
    pack = get_playbook(industry)
    name = str(data.get("full_name") or data.get("name") or "").strip()
    if not name:
        raise ValueError("full_name is required")
    phone = str(data.get("phone") or "").strip()
    email = str(data.get("email") or "").strip().lower()
    if not phone and not email:
        # Keep uncontactable leads, but don't fabricate a contact channel.
        pass
    consent = str(data.get("consent_status") or "unknown").lower()
    if consent not in {"granted", "denied", "unknown"}:
        consent = "unknown"
    source = str(data.get("source") or "manual").strip()[:120]
    need = str(data.get("need") or data.get("requirement") or "").strip()[:1000]
    stage = str(data.get("stage") or pack["stages"][0]).strip()
    if stage not in pack["stages"]:
        raise ValueError("stage is not valid for the selected industry")
    scored = score_lead({**data, "phone": phone, "email": email, "source": source,
                         "need": need, "consent_status": consent})
    lead_id = str(uuid.uuid4())
    created = datetime.now(timezone.utc).isoformat()
    db.execute("""INSERT INTO leads
        (id,workspace_id,industry,full_name,phone,email,source,need,consent_status,
         stage,score,score_band,score_reasons,lead_type,created_at)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (lead_id, "local-workspace", industry, name, phone, email, source, need, consent,
         stage, scored.score, scored.band, json.dumps(list(scored.reasons)), "inbound", created))
    return lead_id


class Handler(BaseHTTPRequestHandler):
    server_version = "LeadCheckerLocal/0.1"

    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 1 or length > MAX_BODY:
            raise ValueError("Request body is empty or exceeds the 1.1 MB limit")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/" or parsed.path == "/index.html":
            try:
                body = (WEB_DIR / "index.html").read_bytes()
            except OSError:
                return self.send_json(404, {"error": "Dashboard file not found"})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if parsed.path == "/api/health":
            return self.send_json(200, {"ok": True, "storage": "sqlite", "mode": "local-single-workspace"})
        if parsed.path == "/api/industries":
            return self.send_json(200, {"industries": list_playbooks()})
        if parsed.path in {"/api/leads", "/api/analytics"}:
            query = parse_qs(parsed.query)
            industry = query.get("industry", ["gym"])[0].strip().lower()
            try:
                get_playbook(industry)
            except KeyError as exc:
                return self.send_json(400, {"error": str(exc)})
            with connect() as db:
                rows = db.execute("SELECT * FROM leads WHERE workspace_id=? AND industry=? ORDER BY created_at DESC",
                                   ("local-workspace", industry)).fetchall()
            leads = [serialize(row) for row in rows]
            if parsed.path == "/api/analytics":
                return self.send_json(200, {"analysis": analyze_leads(leads), "industry": industry})
            return self.send_json(200, {"leads": leads, "industry": industry})
        return self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        try:
            data = self.read_json()
            if self.path == "/api/leads":
                industry = str(data.get("industry") or "general").strip().lower()
                with connect() as db:
                    lead_id = save_lead(db, data, industry)
                    row = db.execute("SELECT * FROM leads WHERE id=?", (lead_id,)).fetchone()
                return self.send_json(201, {"lead": serialize(row)})
            if self.path == "/api/import":
                industry = str(data.get("industry") or "general").strip().lower()
                result = import_csv(data.get("csv_text", ""), industry)
                imported, duplicates = 0, 0
                with connect() as db:
                    for lead in result["leads"]:
                        # Prevent duplicate contacts across separate imports in this workspace.
                        duplicate = db.execute("""SELECT 1 FROM leads WHERE workspace_id=? AND industry=?
                            AND ((? <> '' AND phone=?) OR (? <> '' AND email=?)) LIMIT 1""",
                            ("local-workspace", industry, lead["phone"], lead["phone"],
                             lead["email"], lead["email"])).fetchone()
                        if duplicate:
                            duplicates += 1
                            continue
                        save_lead(db, lead, industry)
                        imported += 1
                    rows = db.execute("SELECT * FROM leads WHERE workspace_id=? AND industry=? ORDER BY created_at DESC",
                                      ("local-workspace", industry)).fetchall()
                return self.send_json(200, {"imported": imported, "duplicates_skipped": result["duplicates_skipped"] + duplicates,
                                            "invalid_rows": result["invalid_rows"], "errors": result["errors"],
                                            "analysis": analyze_leads([serialize(x) for x in rows])})
            return self.send_json(404, {"error": "Not found"})
        except (ValueError, ImportValidationError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            return self.send_json(400, {"error": str(exc)})
        except Exception:
            return self.send_json(500, {"error": "Internal server error"})

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))


def main():
    host = os.environ.get("LEADCHECKER_HOST", "127.0.0.1")
    port = int(os.environ.get("LEADCHECKER_PORT", "8000"))
    connect().close()
    print(f"LeadChecker running at http://{host}:{port}")
    print(f"SQLite database: {DB_PATH}")
    print("Local MVP only: no authentication; do not expose this server publicly.")
    ThreadingHTTPServer((host, port), Handler).serve_forever()


if __name__ == "__main__":
    main()
