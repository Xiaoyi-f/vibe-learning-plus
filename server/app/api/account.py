# 统一登录入口，浏览器仅持有随机会话标识
from collections.abc import AsyncIterator

from fastapi import APIRouter, Request, Response

from app.core.exception import BusinessException
from app.schemas.account import CodeRequest, Login, Verification
from app.schemas.common import ok
from app.services import account, mail, storage

router = APIRouter(prefix="/auth")
COOKIE = "vl_session"


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def session_body(user: account.Identity | None) -> dict:
    return ok({
        "email": user.email if user else "",
        "id": user.id if user else "",
        "mailReady": mail.settings().ready,
    })


async def current(request: Request) -> account.Identity | None:
    token = request.cookies.get(COOKIE, "")
    if not token:
        return None
    return await account.lookup(request.app.state.accounts.db, token)


# 学习相关路由共用同一依赖，包含文件、媒体和流式提问
async def require_user(request: Request) -> AsyncIterator[None]:
    if request.url.path == "/api/health":
        yield
        return
    user = await current(request)
    if not user:
        raise BusinessException(40100, "请先登录", 401)
    with storage.workspace(user.workspace):
        yield


@router.get("/session")
async def session(request: Request) -> dict:
    return session_body(await current(request))


@router.get("/captcha")
async def image(request: Request) -> dict:
    return ok(await account.picture(request.app.state.accounts.db, client_ip(request)))


@router.post("/code")
async def code(body: CodeRequest, request: Request) -> dict:
    await account.send_code(request.app.state.accounts.db, body, client_ip(request))
    return ok({"retryAfter": account.SEND_INTERVAL})


@router.post("/register")
async def register(body: Verification, request: Request) -> dict:
    await request.app.state.accounts.verify(body, "register", client_ip(request))
    return ok()


@router.post("/reset")
async def reset(body: Verification, request: Request) -> dict:
    await request.app.state.accounts.verify(body, "reset", client_ip(request))
    return ok()


@router.post("/login")
async def login(body: Login, request: Request, response: Response) -> dict:
    user, token = await request.app.state.accounts.login(
        body, client_ip(request), request.cookies.get(COOKIE, "")
    )
    response.set_cookie(
        COOKIE, token, max_age=account.SESSION_SECONDS, httponly=True,
        secure=request.url.scheme == "https", samesite="strict", path="/api",
    )
    return session_body(user)


@router.post("/logout")
async def logout(request: Request, response: Response) -> dict:
    await account.revoke(request.app.state.accounts.db, request.cookies.get(COOKIE, ""))
    response.delete_cookie(COOKIE, path="/api", httponly=True, samesite="strict")
    return ok()
