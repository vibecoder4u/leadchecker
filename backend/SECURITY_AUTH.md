# Authentication and workspace isolation

Local API milestone: registration/login, PBKDF2-HMAC-SHA256 password hashes
with unique salts, opaque server-side sessions, HttpOnly/SameSite=Lax cookies,
CSRF tokens on writes, workspace ownership and server-derived workspace scope.

POST /api/register accepts email, password (12+ chars), workspace_name, industry.
POST /api/login accepts email/password. GET /api/me returns current user,
workspace and csrf_token. POST /api/logout requires X-CSRF-Token. Leads,
analytics and CSV imports require a session; all writes require CSRF.

Run from backend/: python -m leadchecker.server. It binds to 127.0.0.1.
Set LEADCHECKER_COOKIE_SECURE=1 only behind HTTPS.

Not public-launch ready: UI login is not connected yet. Before deployment add
HTTPS, rate limits, email verification, password reset, session revocation,
backups, monitoring, abuse protection and independent security review.


## Operational workflow API

Authenticated, CSRF-protected endpoints:
- GET /api/tasks lists this workspace's follow-up tasks.
- POST /api/tasks creates a task for a lead owned by this workspace. Payload: lead_id, title, optional ISO-8601 due_at (defaults to 24 hours).
- POST /api/tasks/{task_id}/complete marks a workspace-owned task complete.
- POST /api/leads/{lead_id}/stage changes a lead to a valid stage in its industry playbook.
- GET /api/activities returns the latest 50 workspace activity events.

Lead creation, task creation/completion and stage changes write persistent activity events. Task and activity queries are workspace-scoped. This is an operational foundation; reminders are currently visible in-app/API only, not yet sent by email or WhatsApp.
