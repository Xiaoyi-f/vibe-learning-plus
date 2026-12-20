# FastAPI 入口 注册路由与生命周期 只做装配不写业务
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from sqlalchemy import text

from app.api import account, home, media, topic
from app.core.config import Settings, settings
from app.core.exception import BusinessException, ErrorCode
from app.core.log import get_logger
from app.db.session import open_database
from app.services import storage, topic_prep
from app.services.account import AccountService

logger = get_logger(__name__)
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}  # 只读方法不做来源校验


# 生命周期 启动与关闭各打一条 便于对齐容器日志时间线
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("服务启动 数据目录 %s 端口 %s", os.environ.get("VIBE_LEARNING_HOME", "~/.vibe-learning"), Settings().port)
    db = await open_database()
    try:
        app.state.accounts = AccountService(db)
        # 上次没写完的开题接着写 底稿不许缺
        async with db.connect() as conn:
            spaces = (await conn.scalars(text("SELECT workspace FROM accounts"))).all()
        for space in spaces:
            with storage.workspace(space):
                if os.path.isdir(storage.root(create=False)):
                    topic_prep.resume_all()
        yield
    finally:
        await db.dispose()
        logger.info("服务关闭")


app = FastAPI(title="vibe-learning", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")

# 跨域 带凭证不许写 * 只认白名单里的前端地址
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 来源校验 非只读请求若带 Origin 必须是同源或白名单 挡住别的网页偷调本机接口
@app.middleware("http")
async def guard_origin(request: Request, call_next):
    if request.method not in SAFE_METHODS:
        origin = request.headers.get("origin")
        host = request.headers.get("host", "")
        same = origin in (f"http://{host}", f"https://{host}")
        if origin and not same and origin not in settings.cors_origins:
            logger.warning("来源被拒 %s %s", request.method, origin)
            return JSONResponse(
                status_code=403,
                content={"code": ErrorCode.FORBIDDEN, "message": "来源不允许", "data": None},
            )
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


# 业务异常转统一返回体 同时改 HTTP 状态码
@app.exception_handler(BusinessException)
async def business_handler(_request: Request, exc: BusinessException) -> JSONResponse:
    return JSONResponse(
        status_code=exc.http_status,
        content={"code": exc.code, "message": exc.message, "data": exc.data},
    )


# 入参校验失败 统一成 400 与 40002 错误码 只回第一条原因
@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    where = ".".join(str(part) for part in first.get("loc", []) if part != "body")
    if _request.url.path.startswith("/api/auth/"):
        message = {
            "email": "请填写有效的邮箱地址",
            "password": "密码长度应为 10 至 128 个字符",
            "captchaId": "请刷新图片验证码",
            "captcha": "请填写 4 位图片验证码",
            "code": "请填写 6 位邮箱验证码",
        }.get(where, "请检查表单内容")
    else:
        message = f"参数不对 {where} {first.get('msg', '')}".strip()
    return JSONResponse(status_code=400, content={"code": ErrorCode.PARAM_INVALID, "message": message, "data": None})


# 未捕获异常 记日志 对外只说系统错误 不泄露堆栈
@app.exception_handler(Exception)
async def unhandled_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未处理的异常 %s", exc)
    return JSONResponse(status_code=500, content={"code": ErrorCode.INTERNAL_ERROR, "message": "服务内部错误", "data": None})


app.include_router(account.router, prefix="/api", tags=["account"])
protected = [Depends(account.require_user)]
app.include_router(home.router, prefix="/api", tags=["home"], dependencies=protected)
app.include_router(topic.router, prefix="/api", tags=["topic"], dependencies=protected)
app.include_router(media.router, prefix="/api", tags=["media"], dependencies=protected)


# 前端构建产物目录 相对 server 目录解析
def _dist_dir() -> str:
    server_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.abspath(os.path.join(server_dir, os.environ.get("WEB_DIST", "../web/dist")))


DIST = _dist_dir()
if os.path.isdir(os.path.join(DIST, "assets")):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")


# 单页应用兜底 静态文件存在就发文件 其余回 index.html 交给前端路由
@app.get("/{full_path:path}")
async def spa(full_path: str) -> FileResponse:
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"code": ErrorCode.NOT_FOUND, "message": "接口不存在", "data": None})
    index = os.path.join(DIST, "index.html")
    if os.path.isfile(index):
        target = os.path.abspath(os.path.join(DIST, full_path))
        if full_path and target.startswith(DIST + os.sep) and os.path.isfile(target):
            return FileResponse(target)
        return FileResponse(index)
    return JSONResponse(
        status_code=404,
        content={"code": ErrorCode.NOT_FOUND, "message": "前端还没构建 先到 web 目录跑 pnpm build", "data": None},
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=settings.host, port=settings.port)
