# 项目内接口 项目本身 变化轮询 问答文档 资料 提问流
from typing import Any

from fastapi import APIRouter, Body, Query, Request
from fastapi.responses import StreamingResponse

from app.core.exception import BusinessException, ErrorCode
from app.schemas.ask import AskRequest
from app.schemas.common import ok
from app.services import storage, topic_prep
from app.services.ask_service import ask_stream

router = APIRouter()


# 项目本身 topic.json 标题底稿变了的轮询用
@router.get("/topic/{slug}")
async def get_topic(slug: str) -> dict:
    return ok({"topic": storage.require_topic(storage.root(), slug)})


# 手工重跑一次开题 后台重新起标题写底稿（页面不再调它 没写成会自己重试）
@router.post("/topic/{slug}/prepare")
async def prepare_again(slug: str) -> dict:
    dir_path, question = storage.restart_prepare(slug)
    topic_prep.launch(dir_path, slug, question)
    return ok({"slug": slug, "preparing": True})


# 页面每两秒问一次哪些变了 只回版本号不背数据
@router.get("/topic/{slug}/rev")
async def get_rev(slug: str) -> dict:
    return ok(storage.rev(slug))


# 列一个集合的全部文档 打开学习页时取 qa 集合
@router.get("/topic/{slug}/docs")
async def docs(
    slug: str,
    col: str = Query(default="qa"),
    orderBy: str = Query(default=""),  # 与旧接口同名参数 按字段排序
) -> dict:
    return ok({"docs": storage.list_docs(slug, col, orderBy)})


# 读一份问答文档
@router.get("/topic/{slug}/doc")
async def get_doc(slug: str, path: str = Query(...)) -> dict:
    return ok({"data": storage.get_doc(slug, path)})


# 写一份问答文档 页面问答结束后保存
@router.put("/topic/{slug}/doc")
async def put_doc(slug: str, path: str = Query(...), body: dict[str, Any] = Body(...)) -> dict:
    storage.put_doc(slug, path, body)
    return ok({"ok": True})


# 删一条备注 挪进 _deleted 不是真删
@router.delete("/topic/{slug}/doc")
async def delete_doc(slug: str, path: str = Query(...)) -> dict:
    storage.delete_doc(slug, path)
    return ok({"ok": True})


# 新加一份问答 服务端生成 id
@router.post("/topic/{slug}/doc")
async def add_doc(slug: str, col: str = Query(...), body: dict[str, Any] = Body(...)) -> dict:
    return ok({"id": storage.add_doc(slug, col, body)})


# 资料列表
@router.get("/topic/{slug}/files")
async def files(slug: str) -> dict:
    storage.require_topic(storage.root(), slug)
    return ok({"files": storage.list_files(slug)})


# 读一份资料文本
@router.get("/topic/{slug}/file")
async def file_text(slug: str, name: str = Query(...)) -> dict:
    return ok(storage.read_file_text(slug, name))


# 提问 流式回 SSE 页面边收边画 断连就取消后台任务
@router.post("/topic/{slug}/ask")
async def ask(slug: str, body: AskRequest, request: Request) -> StreamingResponse:
    root_dir = storage.root()
    dir_path = storage.check_slug(root_dir, slug)
    turns = [{"role": turn.role, "content": turn.content} for turn in body.turns if turn.content.strip()]
    if not turns:
        raise BusinessException(ErrorCode.MISSING_PARAM, "turns 不能为空", 400)
    stream = ask_stream(dir_path, slug, turns, body.tools)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )
