# # routes/docker_admin.py
# from fastapi import APIRouter, Depends, Request, status
# from fastapi.responses import JSONResponse
# from fastapi.templating import Jinja2Templates
# from pathlib import Path
# from utils.auth_guard import login_required, role_required
# from routes.auth import _issue_csrf, _valid_csrf
# import docker, os

# router = APIRouter(prefix="/admin/docker", tags=["admin-docker"])
# templates = Jinja2Templates(directory=Path(__file__).resolve().parent.parent / "templates")

# DOCKER_HOST = os.getenv("DOCKER_HOST", "unix:///var/run/docker.sock")
# THIS_CONTAINER = os.getenv("THIS_CONTAINER", "log_server_app_mini")

# def _allowed() -> set[str]:
#     raw = os.getenv("ALLOWED_DOCKER_CONTAINERS", "")
#     # include self so we can show it (we’ll block start/stop but allow restart)
#     s = {x.strip() for x in raw.split(",") if x.strip()}
#     s.add(THIS_CONTAINER)
#     return s

# def _client():
#     return docker.DockerClient(base_url=DOCKER_HOST)

# def _deny(reason: str, code=status.HTTP_403_FORBIDDEN):
#     return JSONResponse(status_code=code, content={"ok": False, "reason": reason})

# @router.get("", dependencies=[Depends(login_required), Depends(role_required("admin"))])
# def docker_admin_page(request: Request):
#     return templates.TemplateResponse("docker_admin.html", {"request": request})

# @router.get("/containers", dependencies=[Depends(login_required), Depends(role_required("admin"))])
# def list_allowed_containers(request: Request):
#     try:
#         allowed = _allowed()
#         cli = _client()
#         out = []
#         for c in cli.containers.list(all=True):
#             if c.name not in allowed:
#                 continue
#             out.append({
#                 "name": c.name,
#                 "id": c.id[:12],
#                 "status": c.status,
#                 "self": (c.name == THIS_CONTAINER)
#             })
#         return {"ok": True, "items": out, "csrf": _issue_csrf(request)}
#     except Exception as e:
#         return JSONResponse(status_code=500, content={"ok": False, "error": str(e)})

# def _guard_common(request: Request, name: str):
#     if name not in _allowed():
#         return _deny(f"Container '{name}' is not in ALLOWED_DOCKER_CONTAINERS.")
#     token = request.headers.get("x-csrf-token")
#     if not _valid_csrf(request, token):
#         return _deny("Invalid or missing CSRF token.")
#     return None

# @router.post("/start/{name}", dependencies=[Depends(login_required), Depends(role_required("admin"))])
# def start_container(name: str, request: Request):
#     deny = _guard_common(request, name)
#     if deny: return deny
#     if name == THIS_CONTAINER:
#         # cannot start self from self once stopped
#         return _deny("Starting the running app itself is not possible from inside the app. Use Restart, or a sidecar.")
#     try:
#         _client().containers.get(name).start()
#         return {"ok": True, "action": "start", "name": name}
#     except Exception as e:
#         return JSONResponse(status_code=500, content={"ok": False, "error": str(e)})

# @router.post("/stop/{name}", dependencies=[Depends(login_required), Depends(role_required("admin"))])
# def stop_container(name: str, request: Request):
#     deny = _guard_common(request, name)
#     if deny: return deny
#     if name == THIS_CONTAINER:
#         # you can stop self, but you won’t be able to start again from here
#         # keep it allowed only if you really want that behavior
#         return _deny("Stopping this app from itself will take the UI down. Use Restart, or a sidecar.")
#     try:
#         _client().containers.get(name).stop(timeout=15)
#         return {"ok": True, "action": "stop", "name": name}
#     except Exception as e:
#         return JSONResponse(status_code=500, content={"ok": False, "error": str(e)})

# @router.post("/restart/{name}", dependencies=[Depends(login_required), Depends(role_required("admin"))])
# def restart_container(name: str, request: Request):
#     deny = _guard_common(request, name)
#     if deny: return deny
#     # ✅ Restart works for self: Docker daemon stops then starts us again
#     try:
#         _client().containers.get(name).restart(timeout=10)
#         return {"ok": True, "action": "restart", "name": name}
#     except Exception as e:
#         return JSONResponse(status_code=500, content={"ok": False, "error": str(e)})
