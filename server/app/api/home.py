# 首页与项目级接口 首页数据 开新项目 删项目 健康检查 回答格式
from fastapi import APIRouter

from app.core.config import settings
from app.core.exception import BusinessException, ErrorCode
from app.schemas.common import ok
from app.schemas.home import DeleteData, NewTopicRequest
from app.services import storage, topic_prep

router = APIRouter()


# 健康检查 给探针与反代用 不查任何数据
@router.get("/health")
async def health() -> dict:
    return ok({"status": "ok"})


# 首页数据 学过的项目与收进来的思维模型 顺手把没写完的开题补上
@router.get("/home")
async def home() -> dict:
    topic_prep.resume_all()
    return ok(storage.home_data())


# 回答格式全文 学习页打开时取一次 拼材料用
@router.get("/spec")
async def spec() -> dict:
    return ok({"spec": storage.answer_spec(), "page": storage.page_rev()})


# 开新项目 马上建目录 后台任务起标题写底稿
@router.post("/topic/new")
async def new_topic(body: NewTopicRequest) -> dict:
    question = body.q.strip()
    if not question:
        raise BusinessException(ErrorCode.MISSING_PARAM, "写一句想学什么", 400)
    slug = storage.new_topic(question)
    dir_path = storage.check_slug(storage.root(), slug)
    topic_prep.launch(dir_path, slug, question)
    return ok({"slug": slug})


# 删项目 挪进 _deleted 不是真删
@router.delete("/topic/{slug}")
async def delete_topic(slug: str) -> dict:
    storage.delete_topic(slug)
    return ok(DeleteData(ok=True).model_dump())
