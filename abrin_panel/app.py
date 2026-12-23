import asyncio
import contextlib
import hmac
import secrets
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .ami import AMIError
from .config import Settings
from .database import Database, USERNAME
from .pbx import DemoPBX, PBX

STATIC = Path(__file__).parent / "static"
COOKIE = "abrin_session"


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


class Login(StrictBody):
    username: str = Field(min_length=3, max_length=48)
    password: str = Field(min_length=1, max_length=256)


class NewUser(Login):
    role: Literal["admin", "operator", "viewer"] = "viewer"
    extension: str = Field(default="", pattern=r"^(?:[0-9]{2,8})?$")


class PasswordChange(StrictBody):
    current: str = Field(max_length=256)
    password: str = Field(min_length=12, max_length=256)


class CallAction(StrictBody):
    action: Literal["dial", "hangup", "transfer"]
    target: str = Field(default="", pattern=r"^(?:[0-9]{2,8})?$")
    call_id: str = Field(default="", pattern=r"^(?:[a-f0-9]{24})?$")


def create_app(cfg=None):
    cfg = (cfg or Settings.from_env()).validate()
    db = Database(cfg.database)
    pbx = DemoPBX(cfg) if cfg.demo else PBX(cfg)
    if cfg.demo:
        with db.connect() as conn:
            row = conn.execute("SELECT id FROM users WHERE username='demo-viewer'").fetchone()
        if not row:
            db.create_user("demo-viewer", secrets.token_urlsafe(32), "viewer")

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(pbx.run())
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            if not cfg.demo:
                await pbx.ami.close()

    app = FastAPI(title="ABRIN Operator Panel", docs_url=None, redoc_url=None,
                  openapi_url=None, lifespan=lifespan)
    app.state.cfg, app.state.db, app.state.pbx = cfg, db, pbx
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[urlsplit(cfg.public_url).hostname])

    def secure_response(response):
        response.headers.update({
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY", "Cache-Control": "no-store",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
        })
        if cfg.secure_cookie:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    @app.middleware("http")
    async def boundary(request, call_next):
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            if request.headers.get("origin") != cfg.public_url:
                return secure_response(JSONResponse({"detail": "invalid_origin"}, 403))
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return secure_response(JSONResponse({"detail": "json_required"}, 415))
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 16384:
                    return secure_response(JSONResponse({"detail": "body_too_large"}, 413))
            request._body = bytes(body)
        return secure_response(await call_next(request))

    @app.exception_handler(RequestValidationError)
    async def validation_failed(request, exc):
        # Pydantic's default response includes input values, including passwords.
        return JSONResponse({"detail": "invalid_input"}, 422)

    def user(request: Request):
        result = db.resolve(request.cookies.get(COOKIE, ""), cfg.session_idle, cfg.session_lifetime)
        if not result:
            raise HTTPException(401, "authentication_required")
        return result

    def mutation(request: Request, actor=Depends(user)):
        if not hmac.compare_digest(request.headers.get("x-csrf-token", "").encode(), actor["csrf"].encode()):
            raise HTTPException(403, "invalid_csrf")
        return actor

    def admin(actor=Depends(user)):
        if actor["role"] != "admin":
            raise HTTPException(403, "admin_required")
        return actor

    def admin_mutation(actor=Depends(mutation)):
        if actor["role"] != "admin":
            raise HTTPException(403, "admin_required")
        return actor

    def issue_session(request, response, actor):
        if request.cookies.get(COOKIE):
            db.logout(request.cookies[COOKIE])
        token, csrf = db.session(actor["id"])
        response.set_cookie(COOKIE, token, max_age=cfg.session_lifetime, secure=cfg.secure_cookie,
                            httponly=True, samesite="strict", path="/")
        return {**actor, "csrf": csrf}

    @app.get("/healthz")
    def health():
        return {"status": "ok"}

    @app.get("/api/public")
    def public(request: Request):
        authenticated = db.resolve(request.cookies.get(COOKIE, ""), cfg.session_idle, cfg.session_lifetime) is not None
        return {"demo": cfg.demo, "brand": "ABRIN", "version": "0.1.0rc1", "authenticated": authenticated}

    @app.post("/api/login")
    def login(payload: Login, request: Request, response: Response):
        ip = request.client.host if request.client else "unknown"
        allowed = db.throttle("login-ip:" + ip, 25, 300)
        allowed = db.throttle("login-account:" + payload.username.lower(), 8, 300) and allowed
        if not allowed:
            raise HTTPException(429, "try_later", headers={"Retry-After": "300"})
        actor = db.authenticate(payload.username, payload.password)
        if not actor:
            db.audit("anonymous", "login", "account", "denied")
            raise HTTPException(401, "invalid_credentials")
        db.audit(actor["username"], "login", "account", "success")
        return issue_session(request, response, actor)

    @app.post("/api/demo")
    def demo(request: Request, response: Response):
        if not cfg.demo:
            raise HTTPException(404)
        ip = request.client.host if request.client else "unknown"
        if not db.throttle("demo:" + ip, 25, 300):
            raise HTTPException(429, "try_later")
        with db.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE username='demo-viewer'").fetchone()
        if not row or row["role"] != "viewer" or not row["active"]:
            raise HTTPException(403, "demo_account_disabled")
        return issue_session(request, response, db.public_user(row))

    @app.get("/api/me")
    def me(actor=Depends(user)):
        return actor

    @app.post("/api/logout")
    def logout(request: Request, response: Response, actor=Depends(mutation)):
        db.logout(request.cookies.get(COOKIE, ""))
        response.delete_cookie(COOKIE, secure=cfg.secure_cookie, httponly=True, samesite="strict", path="/")
        return {"ok": True}

    @app.post("/api/password")
    def password(payload: PasswordChange, actor=Depends(mutation)):
        if cfg.demo and actor["username"] == "demo-viewer":
            raise HTTPException(403, "demo_read_only")
        if not db.throttle("password:"+str(actor["id"]), 5, 300):
            raise HTTPException(429, "try_later")
        if not db.authenticate(actor["username"], payload.current):
            raise HTTPException(403, "invalid_credentials")
        db.change_password(actor["id"], payload.password)
        db.audit(actor["username"], "password", "self", "success")
        return {"ok": True}

    @app.get("/api/snapshot")
    def snapshot(actor=Depends(user)):
        if not db.throttle("snapshot:"+str(actor["id"]), 120, 60):
            raise HTTPException(429, "try_later")
        data = pbx.snapshot()
        for call in data["calls"]:
            call["can_control"] = bool(data["controls_enabled"] and not data["stale"] and data["connected"] and
                                       (actor["role"] == "admin" or (actor["role"] == "operator" and
                                        actor["extension"] == call["extension"])))
        return data

    @app.post("/api/actions")
    async def action(payload: CallAction, request: Request, actor=Depends(mutation)):
        if actor["role"] not in ("operator", "admin"):
            raise HTTPException(403, "operator_required")
        if cfg.demo or not cfg.controls_enabled:
            raise HTTPException(403, "controls_disabled")
        data = pbx.snapshot()
        if data["stale"] or not data["connected"]:
            raise HTTPException(503, "pbx_unavailable")
        if not db.throttle("action:"+str(actor["id"]), 15, 60):
            raise HTTPException(429, "try_later")
        key = request.headers.get("x-request-id", "")
        if not 16 <= len(key) <= 64 or not all(c in "0123456789abcdef-" for c in key):
            raise HTTPException(422, "request_id_required")
        if not db.claim_action(actor["id"], key):
            raise HTTPException(409, "already_submitted")
        try:
            await pbx.control(actor, payload.action, payload.target, payload.call_id)
        except PermissionError:
            db.audit(actor["username"], payload.action, payload.target or "call", "denied")
            raise HTTPException(403, "not_your_call")
        except ValueError:
            db.audit(actor["username"], payload.action, payload.target or "call", "invalid")
            raise HTTPException(409, "call_or_extension_invalid")
        except AMIError:
            db.audit(actor["username"], payload.action, payload.target or "call", "rejected")
            raise HTTPException(502, "pbx_rejected")
        except (OSError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            db.audit(actor["username"], payload.action, payload.target or "call", "unknown")
            raise HTTPException(503, "outcome_unknown_check_phone")
        db.audit(actor["username"], payload.action, payload.target or "call", "accepted")
        return {"ok": True, "status": "accepted"}

    @app.get("/api/users")
    def users(actor=Depends(admin)):
        return db.users()

    @app.post("/api/users")
    def add_user(payload: NewUser, actor=Depends(admin_mutation)):
        if not db.throttle("users:"+str(actor["id"]), 10, 60):
            raise HTTPException(429, "try_later")
        if not USERNAME.fullmatch(payload.username) or payload.username == "demo-viewer":
            raise HTTPException(422, "invalid_username")
        if payload.role == "operator" and payload.extension not in {e["id"] for e in cfg.extensions}:
            raise HTTPException(422, "inventory_extension_required")
        try:
            created = db.create_user(payload.username, payload.password, payload.role, payload.extension)
        except ValueError:
            raise HTTPException(422, "invalid_input")
        except sqlite3.IntegrityError:
            raise HTTPException(409, "username_exists")
        db.audit(actor["username"], "create_user", payload.username, "success")
        return {"id": created}

    @app.post("/api/users/{user_id}/disable")
    def disable_user(user_id: int, actor=Depends(admin_mutation)):
        if user_id == actor["id"]:
            raise HTTPException(409, "cannot_disable_self")
        db.disable(user_id)
        db.audit(actor["username"], "disable_user", str(user_id), "success")
        return {"ok": True}

    @app.get("/api/audit")
    def audit(actor=Depends(admin)):
        return db.audits()

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
