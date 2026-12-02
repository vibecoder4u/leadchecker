"""Authenticated local LeadChecker API; bind to localhost, not public internet."""
import os,json,sqlite3,uuid,secrets,hashlib,hmac
from datetime import datetime,timezone,timedelta
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from .industries import list_playbooks,get_playbook
from .pipeline import import_csv,analyze_leads,ImportValidationError
from .scoring import score_lead
ROOT=Path(__file__).resolve().parents[1]; WEB=ROOT.parent/"web"
DB_PATH=Path(os.getenv("LEADCHECKER_DB_PATH",ROOT/"data"/"leadchecker.sqlite3"))
def ts(): return datetime.now(timezone.utc)
def connect():
 DB_PATH.parent.mkdir(parents=True,exist_ok=True); d=sqlite3.connect(DB_PATH,timeout=10); d.row_factory=sqlite3.Row; d.execute("PRAGMA foreign_keys=ON")
 d.executescript("""
 CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,email TEXT UNIQUE NOT NULL,password_hash TEXT NOT NULL,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS workspaces(id TEXT PRIMARY KEY,name TEXT NOT NULL,industry TEXT NOT NULL,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS memberships(user_id TEXT REFERENCES users(id) ON DELETE CASCADE,workspace_id TEXT REFERENCES workspaces(id) ON DELETE CASCADE,role TEXT NOT NULL,PRIMARY KEY(user_id,workspace_id));
 CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,csrf TEXT NOT NULL,expires_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS leads(id TEXT PRIMARY KEY,workspace_id TEXT NOT NULL,industry TEXT NOT NULL,full_name TEXT NOT NULL,phone TEXT DEFAULT '',email TEXT DEFAULT '',source TEXT DEFAULT 'manual',need TEXT DEFAULT '',consent_status TEXT DEFAULT 'unknown',stage TEXT NOT NULL,score INTEGER NOT NULL,score_band TEXT NOT NULL,score_reasons TEXT NOT NULL,lead_type TEXT DEFAULT 'inbound',created_at TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS leads_workspace_idx ON leads(workspace_id,industry);
 CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,workspace_id TEXT NOT NULL,lead_id TEXT NOT NULL,title TEXT NOT NULL,due_at TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'open',created_at TEXT NOT NULL,completed_at TEXT);
 CREATE INDEX IF NOT EXISTS tasks_workspace_due_idx ON tasks(workspace_id,status,due_at);
 CREATE TABLE IF NOT EXISTS activities(id TEXT PRIMARY KEY,workspace_id TEXT NOT NULL,lead_id TEXT,kind TEXT NOT NULL,description TEXT NOT NULL,created_at TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS activities_workspace_created_idx ON activities(workspace_id,created_at);
 """); d.commit(); return d
def hashpw(p):
 salt=secrets.token_bytes(16); v=hashlib.pbkdf2_hmac("sha256",p.encode(),salt,310000)
 return "pbkdf2$310000$"+salt.hex()+"$"+v.hex()
def checkpw(p,s):
 try:
  a,n,salt,v=s.split("$"); return a=="pbkdf2" and hmac.compare_digest(hashlib.pbkdf2_hmac("sha256",p.encode(),bytes.fromhex(salt),int(n)).hex(),v)
 except Exception:return False
def lead_json(r):
 x=dict(r); x["name"]=x.pop("full_name"); x["type"]=x.pop("lead_type"); x["score_reasons"]=json.loads(x["score_reasons"]); return x
def log_activity(d,wid,kind,description,lead_id=None):
 d.execute("INSERT INTO activities VALUES(?,?,?,?,?,?)",(str(uuid.uuid4()),wid,lead_id,kind,description[:500],ts().isoformat()))
def save(d,x,industry,wid):
 p=get_playbook(industry); name=str(x.get("full_name") or x.get("name") or "").strip()
 if not name: raise ValueError("full_name is required")
 consent=str(x.get("consent_status") or "unknown").lower()
 if consent not in ("granted","denied","unknown"): consent="unknown"
 stage=str(x.get("stage") or p["stages"][0])
 if stage not in p["stages"]: raise ValueError("Invalid stage")
 phone=str(x.get("phone") or "").strip(); email=str(x.get("email") or "").strip().lower(); need=str(x.get("need") or x.get("requirement") or "").strip()[:1000]; source=str(x.get("source") or "manual")[:120]
 sc=score_lead({**x,"phone":phone,"email":email,"need":need,"source":source,"consent_status":consent}); lid=str(uuid.uuid4())
 d.execute("INSERT INTO leads VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(lid,wid,industry,name,phone,email,source,need,consent,stage,sc.score,sc.band,json.dumps(list(sc.reasons)),"inbound",ts().isoformat()))
 log_activity(d,wid,"lead_created","Lead created: "+name,lid); return lid
class Handler(BaseHTTPRequestHandler):
 server_version="LeadCheckerLocal/0.3"
 def out(self,n,x,h=None):
  b=json.dumps(x).encode(); self.send_response(n); self.send_header("Content-Type","application/json"); self.send_header("Content-Length",str(len(b))); self.send_header("Cache-Control","no-store")
  for k,v in (h or {}).items():self.send_header(k,v)
  self.end_headers(); self.wfile.write(b)
 def body(self):
  n=int(self.headers.get("Content-Length","0"))
  if not 1<=n<=1100000:raise ValueError("Invalid request size")
  x=json.loads(self.rfile.read(n))
  if not isinstance(x,dict):raise ValueError("JSON object required")
  return x
 def token(self):
  c=SimpleCookie()
  try:c.load(self.headers.get("Cookie",""))
  except Exception:return ""
  return c["lc_session"].value if c.get("lc_session") else ""
 def auth(self,d,write=False):
  t=self.token()
  if not t:self.out(401,{"error":"Please sign in"});return
  s=d.execute("SELECT s.*,u.email FROM sessions s JOIN users u ON u.id=s.user_id WHERE token_hash=? AND expires_at>?",(hashlib.sha256(t.encode()).hexdigest(),ts().isoformat())).fetchone()
  if not s:self.out(401,{"error":"Session expired"});return
  if write and not hmac.compare_digest(self.headers.get("X-CSRF-Token",""),s["csrf"]):self.out(403,{"error":"Invalid CSRF token"});return
  w=d.execute("SELECT w.* FROM memberships m JOIN workspaces w ON w.id=m.workspace_id WHERE m.user_id=? LIMIT 1",(s["user_id"],)).fetchone()
  if not w:self.out(403,{"error":"No workspace"});return
  return s,w
 def cookie(self,t,age=604800):
  secure="; Secure" if os.getenv("LEADCHECKER_COOKIE_SECURE")=="1" else ""
  return "lc_session="+t+"; HttpOnly; SameSite=Lax; Path=/; Max-Age="+str(age)+secure
 def do_GET(self):
  p=urlparse(self.path).path
  if p in ("/","/index.html"):
   b=(WEB/"index.html").read_bytes(); self.send_response(200); self.send_header("Content-Type","text/html"); self.send_header("Content-Length",str(len(b))); self.end_headers(); return self.wfile.write(b)
  if p=="/api/health":return self.out(200,{"ok":True,"storage":"sqlite","mode":"authenticated-local"})
  with connect() as d:
   if p=="/api/me":
    a=self.auth(d)
    if not a:return
    s,w=a; return self.out(200,{"user":{"email":s["email"]},"workspace":dict(w),"csrf_token":s["csrf"]})
   a=self.auth(d)
   if not a:return
   s,w=a
   if p=="/api/industries":return self.out(200,{"industries":list_playbooks()})
   if p=="/api/tasks":
    rows=d.execute("SELECT t.*,l.full_name AS lead_name,l.industry AS industry FROM tasks t JOIN leads l ON l.id=t.lead_id WHERE t.workspace_id=? ORDER BY CASE WHEN t.status='open' THEN 0 ELSE 1 END,t.due_at LIMIT 200",(w["id"],)).fetchall()
    return self.out(200,{"tasks":[dict(r) for r in rows]})
   if p=="/api/activities":
    rows=d.execute("SELECT a.*,l.full_name AS lead_name FROM activities a LEFT JOIN leads l ON l.id=a.lead_id WHERE a.workspace_id=? ORDER BY a.created_at DESC LIMIT 50",(w["id"],)).fetchall()
    return self.out(200,{"activities":[dict(r) for r in rows]})
   if p in ("/api/leads","/api/analytics"):
    ind=parse_qs(urlparse(self.path).query).get("industry",[w["industry"]])[0].lower(); get_playbook(ind)
    rows=d.execute("SELECT * FROM leads WHERE workspace_id=? AND industry=? ORDER BY created_at DESC",(w["id"],ind)).fetchall(); leads=[lead_json(r) for r in rows]
    return self.out(200,{"industry":ind,"leads":leads} if p=="/api/leads" else {"industry":ind,"analysis":analyze_leads(leads)})
  return self.out(404,{"error":"Not found"})
 def do_POST(self):
  try:
   x=self.body(); p=urlparse(self.path).path
   if p in ("/api/register","/api/login"):
    email=str(x.get("email") or "").strip().lower(); password=x.get("password")
    if p=="/api/register":
     name=str(x.get("workspace_name") or "").strip(); ind=str(x.get("industry") or "general").lower()
     if "@" not in email or len(email)>254:raise ValueError("Enter a valid email")
     if not isinstance(password,str) or not 12<=len(password)<=256:raise ValueError("Password must be 12–256 characters")
     if not name or len(name)>100:raise ValueError("Workspace name required (max 100)")
     get_playbook(ind); uid,wid=str(uuid.uuid4()),str(uuid.uuid4()); t=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24); now=ts()
     with connect() as d:
      if d.execute("SELECT 1 FROM users WHERE email=?",(email,)).fetchone():return self.out(409,{"error":"Email already registered"})
      d.execute("INSERT INTO users VALUES(?,?,?,?)",(uid,email,hashpw(password),now.isoformat())); d.execute("INSERT INTO workspaces VALUES(?,?,?,?)",(wid,name,ind,now.isoformat())); d.execute("INSERT INTO memberships VALUES(?,?,?)",(uid,wid,"owner")); d.execute("INSERT INTO sessions VALUES(?,?,?,?)",(hashlib.sha256(t.encode()).hexdigest(),uid,csrf,(now+timedelta(days=7)).isoformat()))
     return self.out(201,{"user":{"email":email},"workspace":{"id":wid,"name":name,"industry":ind},"csrf_token":csrf},{"Set-Cookie":self.cookie(t)})
    with connect() as d:
     u=d.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
     if not u or not isinstance(password,str) or not checkpw(password,u["password_hash"]):return self.out(401,{"error":"Email or password incorrect"})
     t=secrets.token_urlsafe(32); csrf=secrets.token_urlsafe(24); now=ts(); d.execute("INSERT INTO sessions VALUES(?,?,?,?)",(hashlib.sha256(t.encode()).hexdigest(),u["id"],csrf,(now+timedelta(days=7)).isoformat()))
    return self.out(200,{"user":{"email":email},"csrf_token":csrf},{"Set-Cookie":self.cookie(t)})
   with connect() as d:
    a=self.auth(d,True)
    if not a:return
    s,w=a; wid=w["id"]
    if p=="/api/logout":
     d.execute("DELETE FROM sessions WHERE token_hash=?",(hashlib.sha256(self.token().encode()).hexdigest(),));return self.out(200,{"ok":True},{"Set-Cookie":self.cookie("",0)})
    if p.startswith("/api/leads/") and p.endswith("/stage"):
     parts=p.strip("/").split("/"); lid=parts[2]
     row=d.execute("SELECT * FROM leads WHERE id=? AND workspace_id=?",(lid,wid)).fetchone()
     if not row:return self.out(404,{"error":"Lead not found"})
     stage=str(x.get("stage") or "")
     if stage not in get_playbook(row["industry"])["stages"]:raise ValueError("Invalid stage for this industry")
     old=row["stage"]; d.execute("UPDATE leads SET stage=? WHERE id=? AND workspace_id=?",(stage,lid,wid))
     log_activity(d,wid,"stage_changed",row["full_name"]+": "+old+" → "+stage,lid)
     return self.out(200,{"ok":True,"stage":stage})
    if p=="/api/tasks":
     lid=str(x.get("lead_id") or ""); row=d.execute("SELECT * FROM leads WHERE id=? AND workspace_id=?",(lid,wid)).fetchone()
     if not row:return self.out(404,{"error":"Lead not found in this workspace"})
     title=str(x.get("title") or "").strip()
     if not title or len(title)>160:raise ValueError("Task title is required (max 160 characters)")
     due=str(x.get("due_at") or (ts()+timedelta(days=1)).isoformat())
     try: datetime.fromisoformat(due.replace("Z","+00:00"))
     except ValueError:raise ValueError("due_at must be an ISO-8601 date/time")
     tid=str(uuid.uuid4()); now=ts().isoformat()
     d.execute("INSERT INTO tasks(id,workspace_id,lead_id,title,due_at,status,created_at) VALUES(?,?,?,?,?,'open',?)",(tid,wid,lid,title,due,now))
     log_activity(d,wid,"task_created","Follow-up task created: "+title,lid)
     return self.out(201,{"task":{"id":tid,"lead_id":lid,"title":title,"due_at":due,"status":"open"}})
    if p.startswith("/api/tasks/") and p.endswith("/complete"):
     tid=p.strip("/").split("/")[2]
     task=d.execute("SELECT * FROM tasks WHERE id=? AND workspace_id=?",(tid,wid)).fetchone()
     if not task:return self.out(404,{"error":"Task not found"})
     now=ts().isoformat(); d.execute("UPDATE tasks SET status='completed',completed_at=? WHERE id=? AND workspace_id=?",(now,tid,wid))
     log_activity(d,wid,"task_completed","Follow-up completed: "+task["title"],task["lead_id"])
     return self.out(200,{"ok":True,"status":"completed"})
    if p=="/api/leads":
     ind=str(x.get("industry") or w["industry"]).lower(); lid=save(d,x,ind,wid); return self.out(201,{"lead":lead_json(d.execute("SELECT * FROM leads WHERE id=?",(lid,)).fetchone())})
    if p=="/api/import":
     ind=str(x.get("industry") or w["industry"]).lower(); result=import_csv(x.get("csv_text",""),ind); added=dups=0
     for item in result["leads"]:
      found=d.execute("SELECT 1 FROM leads WHERE workspace_id=? AND industry=? AND ((?<>'' AND phone=?) OR (?<>'' AND email=?))",(wid,ind,item["phone"],item["phone"],item["email"],item["email"])).fetchone()
      if found:dups+=1;continue
      save(d,item,ind,wid);added+=1
     rows=d.execute("SELECT * FROM leads WHERE workspace_id=? AND industry=?",(wid,ind)).fetchall()
     return self.out(200,{"imported":added,"duplicates_skipped":dups+result["duplicates_skipped"],"invalid_rows":result["invalid_rows"],"errors":result["errors"],"analysis":analyze_leads([lead_json(r) for r in rows])})
   return self.out(404,{"error":"Not found"})
  except (ValueError,KeyError,ImportValidationError,json.JSONDecodeError) as e:return self.out(400,{"error":str(e)})
  except sqlite3.IntegrityError:return self.out(409,{"error":"Account already exists or constraint failed"})
  except Exception:return self.out(500,{"error":"Internal server error"})
 def log_message(self,fmt,*args):print(fmt%args)
def main():
 host=os.getenv("LEADCHECKER_HOST","127.0.0.1"); port=int(os.getenv("LEADCHECKER_PORT","8000"));connect().close()
 print("Local LeadChecker at http://"+host+":"+str(port)+" — not public-launch ready")
 ThreadingHTTPServer((host,port),Handler).serve_forever()
if __name__=="__main__":main()
