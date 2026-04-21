# utils/auth_guard.py
from fastapi import Request, HTTPException

def login_required(request: Request):
    """
    Use as a dependency to protect routes.
    Redirects to /auth/login with ?next=<path> if not logged in.
    """
    if not request.session.get("user_id"):
        # 307 redirect via HTTPException (so it works as a dependency)
        raise HTTPException(status_code=307, headers={"Location": f"/auth/login?next={request.url.path}"})

def role_required(*roles: str):
    """
    Use as a dependency to require specific roles.
    Example: dependencies=[Depends(role_required("admin"))]
    """
    def _dep(request: Request):
        if not request.session.get("user_id"):
            raise HTTPException(status_code=307, headers={"Location": f"/auth/login?next={request.url.path}"})
        if request.session.get("role") not in roles:
            # 403 forbidden for unauthorized role
            raise HTTPException(status_code=403, detail="Forbidden")
    return _dep
