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
