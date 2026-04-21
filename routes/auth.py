# routes/auth.py
from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from pathlib import Path
import sqlite3, os, base64, hashlib, hmac, time, secrets
from typing import Optional

router = APIRouter(prefix="/auth", tags=["auth"])

# ================== PATHS ==================
BASE_DIR = Path(__file__).resolve().parents[1]
DB_PATH = BASE_DIR / "utils" / "logs.db"
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# ================== PASSWORD SECURITY ==================
def _hash_password(password: str) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return base64.b64encode(salt + dk).decode()

def _verify_password(password: str, stored: str) -> bool:
    raw = base64.b64decode(stored.encode())
    salt, dk = raw[:16], raw[16:]
    new = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100_000)
    return hmac.compare_digest(new, dk)

# ================== DB HELPERS ==================
def _conn():
    print("DB PATHHH", DB_PATH)
    return sqlite3.connect(DB_PATH.as_posix())

def ensure_user_table():
    con = _conn(); cur = con.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT DEFAULT 'user',
        created_at INTEGER
    )""")
    con.commit(); con.close()

def _get_user(username: str):
    con = _conn(); cur = con.cursor()
    cur.execute("SELECT id, username, password_hash, role FROM users WHERE username = ?", (username,))
    row = cur.fetchone(); con.close()
    if not row: return None
    return {"id": row[0], "username": row[1], "password_hash": row[2], "role": row[3]}

def _create_user(username: str, password: str, role: str = "user"):
    ensure_user_table()
    con = _conn(); cur = con.cursor()
    cur.execute(
        "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?)",
        (username, _hash_password(password), role, int(time.time()))
    )
    con.commit(); con.close()

def _any_user_exists() -> bool:
    con = _conn(); cur = con.cursor()
    cur.execute("SELECT 1 FROM users LIMIT 1")
    ok = cur.fetchone() is not None; con.close()
    return ok

# ================== BRUTE FORCE GUARD ==================
_LOGIN_ATTEMPTS = {}
MAX_ATTEMPTS = 5
WINDOW_SEC = 5 * 60
BLOCK_SEC = 10 * 60
def _now(): return time.time()

def _record_attempt(ip: str):
    _LOGIN_ATTEMPTS.setdefault(ip, []).append(_now())

def _is_blocked(ip: str) -> tuple[bool, int]:
    arr = _LOGIN_ATTEMPTS.get(ip, [])
    cutoff = _now() - max(WINDOW_SEC, BLOCK_SEC)
    arr = [t for t in arr if t >= cutoff]
    _LOGIN_ATTEMPTS[ip] = arr
    recent = [t for t in arr if t >= _now() - WINDOW_SEC]
    if len(recent) >= MAX_ATTEMPTS:
        unlock = int(recent[-1] + BLOCK_SEC - _now())
        return True, max(unlock, 0)
    return False, 0

def _client_ip(request: Request) -> str:
    return (request.client.host if request.client else "unknown") or "unknown"

# ================== CSRF helpers (exported for internal use) ==================
def _issue_csrf(request: Request) -> str:
    """
    Create a new CSRF token, store it in session, and return it.
    This is used by log_server and other server-side code that needs to embed a token.
    """
    token = secrets.token_urlsafe(32)
    request.session["csrf"] = token
    return token

def _valid_csrf(request: Request, token: Optional[str]) -> bool:
    """
    Validate provided token against session-stored token.
    Accepts None-safe token.
    """
    if not token:
        return False
    session_token = request.session.get("csrf")
    return bool(session_token) and secrets.compare_digest(session_token, token)

# ================== MODELS ==================
class LoginRequest(BaseModel):
    username: str
    password: str
    csrf: str

class SignupRequest(BaseModel):
    username: str
    password: str
    role: Optional[str] = "user"

# ================== UTILS ==================
def _session_user(request: Request):
    if not request.session.get("user_id"):
        return None
    return {
        "id": request.session.get("user_id"),
        "username": request.session.get("username"),
        "role": request.session.get("role", "user")
    }

# ================== JSON API ROUTES (React-first) ==================
@router.get("/api/csrf")
async def get_csrf(request: Request):
    """Issue a CSRF token for React frontend (JSON)."""
    token = _issue_csrf(request)
    return {"csrf": token, "csrf_token": token}

@router.post("/api/login")
async def api_login(request: Request, data: LoginRequest):
    ensure_user_table()
    session_token = request.session.get("csrf")
    # if not session_token or session_token != getattr(data, "csrf", None):
    #     raise HTTPException(status_code=403, detail="Invalid CSRF token")

    ip = _client_ip(request)
    blocked, wait = _is_blocked(ip)
    if blocked:
        raise HTTPException(status_code=429, detail=f"Too many attempts. Try again in {wait//60} min")

    user = _get_user(data.username.strip())
    if not user or not _verify_password(data.password, user["password_hash"]):
        _record_attempt(ip)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]
    request.session["role"] = user["role"]
    
    return JSONResponse({
        "authenticated": True,
        "username": user["username"],
        "userId": user["id"],
        "role": user["role"],
        "message": "Login successful"
    })
    # return {"authenticated": True, "username": user["username"], "userId": user["id"], "role": user["role"], "message": "Login successful"}

@router.post("/api/logout")
async def api_logout(request: Request):
    request.session.clear()
    return {"ok": True, "message": "Logged out"}

@router.get("/api/me")
async def api_me(request: Request):
    user = _session_user(request)
    if not user:
        return {"authenticated": False}
    return {"authenticated": True, **user}

@router.post("/api/signup")
async def api_signup(request: Request, data: SignupRequest):
    ensure_user_table()
    if _get_user(data.username):
        raise HTTPException(status_code=400, detail="User already exists")
    if not data.password or len(data.password) < 4:
        raise HTTPException(status_code=400, detail="Password too short")
    role = "admin" if not _any_user_exists() else data.role or "user"
    _create_user(data.username, data.password, role)
    return {"ok": True, "username": data.username, "role": role}


# ================== LEGACY HTML ROUTES (browser fallback) ==================
@router.get("/login")
async def login_page(request: Request):
    """HTML form for browser/manual login; untouched for backward compatibility."""
    if request.headers.get("accept", "").startswith("application/json"):
        return JSONResponse({"ok": False, "error": "Login required"}, status_code=401)
    csrf = _issue_csrf(request)
    return templates.TemplateResponse("auth_login.html", {"request": request, "csrf": csrf, "error": None})

@router.post("/login")
async def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
    ensure_user_table()
    user = _get_user(username.strip())
    if not user or not _verify_password(password, user["password_hash"]):
        csrf = _issue_csrf(request)
        return templates.TemplateResponse("auth_login.html", {"request": request, "csrf": csrf, "error": "Invalid credentials"})
    request.session["user_id"] = user["id"]
    request.session["username"] = user["username"]
    request.session["role"] = user["role"]
    return RedirectResponse(url="/", status_code=303)

@router.post("/api/reset")
async def api_reset(request: Request):
    """
    Reset password using a previously issued reset token.
    Simulates password reset for demo/testing environments.
    """
    data = await request.json()
    token = data.get("token")
    new_password = data.get("new_password")
    csrf = data.get("csrf")

    # Verify CSRF token
    if not _valid_csrf(request, csrf):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")

    session_token = request.session.get("reset_token")
    if not session_token or session_token != token:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    # For demo: reset the first user’s password
    con = _conn(); cur = con.cursor()
    cur.execute("SELECT username FROM users ORDER BY id ASC LIMIT 1")
    row = cur.fetchone()
    if not row:
        con.close()
        raise HTTPException(status_code=404, detail="No user found to reset password")

    username = row[0]
    new_hash = _hash_password(new_password)
    cur.execute("UPDATE users SET password_hash = ? WHERE username = ?", (new_hash, username))
    con.commit(); con.close()

    # Remove token from session
    request.session.pop("reset_token", None)

    return JSONResponse({"ok": True, "message": f"Password for {username} reset successfully."})

@router.post("/api/change-password")
async def api_change_password(request: Request):
    """
    Allow logged-in user to change password securely.
    Requires current_password, new_password, and valid CSRF.
    """
    data = await request.json()
    csrf = data.get("csrf")
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    # Validate CSRF
    if not _valid_csrf(request, csrf):
        raise HTTPException(status_code=403, detail="Invalid CSRF token")

    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")

    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT username, password_hash FROM users WHERE id = ?", (user_id,))
    row = cur.fetchone()
    if not row:
        con.close()
        raise HTTPException(status_code=404, detail="User not found")

    username, stored_hash = row
    if not _verify_password(current_password, stored_hash):
        con.close()
        raise HTTPException(status_code=401, detail="Incorrect current password")

    if len(new_password) < 4:
        con.close()
        raise HTTPException(status_code=400, detail="Password too short")

    new_hash = _hash_password(new_password)
    cur.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user_id))
    con.commit()
    con.close()

    return JSONResponse({"ok": True, "message": "Password updated successfully."})


@router.post("/api/forgot")
async def api_forgot(request: Request):
    """
    Simulated forgot-password endpoint.
    In production: send email/token, but here just returns a fake link.
    """
    data = await request.json()
    username = data.get("username", "").strip()
    token = secrets.token_urlsafe(16)
    # Normally, you'd verify the user and email a link instead of returning it.
    if username:
        link = f"/auth/reset/{token}"
        request.session["reset_token"] = token
        return JSONResponse({"ok": True, "link": link, "message": "Password reset link created."})
    raise HTTPException(status_code=400, detail="Username required")


@router.get("/logout")
async def logout_legacy(request: Request):
    request.session.clear()
    return RedirectResponse(url="/auth/login", status_code=303)

@router.get("/me")
async def me_legacy(request: Request):
    user = _session_user(request)
    if not user:
        return {"authenticated": False}
    return {"authenticated": True, **user}
