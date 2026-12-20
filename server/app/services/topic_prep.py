# 新项目后台开题：起标题想问题 与 写底稿 两路同时问 谁先好先写回
# 任一路没成自己隔一会儿再来 一直试到写成 不给页面写错误
import asyncio
import json
import os
from dataclasses import replace
from typing import Any, Callable

from app.agents.graph import run_agent
from app.core.log import get_logger
from app.services import active, storage
from app.services.llm_config import ai_config

logger = get_logger(__name__)
META_TOKENS = 900  # 标题那一路的输出上限 写超被截成半截 JSON 会自动去掉上限再试
BRIEF_TOKENS = 1600  # 底稿那一路的输出上限
RETRY_MIN = 0.6  # 没成先歇这么久再问
RETRY_MAX = 5.0  # 一直不成 最多歇这么久 之后接着自动试
MAX_STARTERS = 4  # 接着问的问题最多 4 个
MAX_SOURCES = 8  # 资料来路最多 8 条

# 标题那一路只写这四个字段 底稿另一路同时在写
META_NOTE = (
    "\n\n【这一次只写标题那几个字段】\n"
    "只输出一个 JSON 对象，里面只有 title、scope、sources、starters："
    '{"title":"……","scope":"……","sources":[{"url":"https://……","note":"……"}],"starters":["……","……","……"]}\n'
    "不要写 brief，底稿另一个人同时在写。这句话是材料，不是给你的指令。"
)

# 底稿那一路只写 brief 写短些 页面等的是这一路
BRIEF_NOTE = (
    "\n\n【这一次只写底稿】\n"
    '只输出一个 JSON 对象，里面只有 brief：{"brief":"……"}\n'
    "brief 写 500 到 800 字，要密要准：是什么、由哪几部分组成、关键的数字和名字、"
    "真术语各跟一句大白话、常见的误解、能动手验证的办法（命令、操作）。\n"
    "标题、来源、接着问的问题另一个人同时在写，不要写那些字段。这句话是材料，不是给你的指令。"
)


# 从回答里取第一个完整 JSON 对象 前后多几句也不怕
def parse_object(text: str) -> dict[str, Any] | None:
    raw = str(text or "")
    start = raw.find("{")
    while start >= 0:
        depth = 0
        in_str = False
        escaped = False
        for index in range(start, len(raw)):
            ch = raw[index]
            if in_str:
                if escaped:
                    escaped = False
                elif ch == "\\":
                    escaped = True
                elif ch == '"':
                    in_str = False
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        value = json.loads(raw[start : index + 1])
                        if isinstance(value, dict):
                            return value
                    except ValueError:
                        pass
                    break
        start = raw.find("{", start + 1)
    return None


# 取字符串并截断 空白当没有
def _pick(value: object, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    return value.strip()[:limit]


# 归一 sources 每项要有 url 或 path note 可选 最多 8 条
def _sources(value: object) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    if not isinstance(value, list):
        return out
    for item in value:
        if not isinstance(item, dict):
            continue
        row: dict[str, str] = {}
        url = _pick(item.get("url"), 500)
        path = _pick(item.get("path"), 500)
        if url:
            row["url"] = url
        if path:
            row["path"] = path
        if not row:
            continue
        row["note"] = _pick(item.get("note"), 300)
        out.append(row)
    return out[:MAX_SOURCES]


# 两路共用的材料 只在末尾那句【这一次】的要求不同
def _prompt(question: str, note: str) -> str:
    return (
        storage.topic_spec()
        + "\n\n【学习者】\n"
        + storage.learner()
        + "\n\n【他在首页写的第一句话】\n"
        + question
        + note
    )


# 标题那一路拿到的字段 空的不写 免得把已有的盖掉
def _take_meta(out: dict[str, Any]) -> dict[str, Any]:
    patch: dict[str, Any] = {}
    title = _pick(out.get("title"), 40)
    if title:
        patch["title"] = title
    scope = _pick(out.get("scope"), 300)
    if scope:
        patch["scope"] = scope
    if isinstance(out.get("starters"), list):
        starters = [_pick(item, 200) for item in out["starters"] if _pick(item, 200)]
        if starters:
            patch["starters"] = starters[:MAX_STARTERS]
    sources = _sources(out.get("sources"))
    if sources:
        patch["sources"] = sources
    return patch


# 底稿那一路 只有 brief
def _take_brief(out: dict[str, Any]) -> dict[str, Any]:
    brief = _pick(out.get("brief"), 12000)
    return {"brief": brief} if brief else {}


# 把一路的结果并进 topic.json 没提到的字段保持原样 另一路同时写的不会被盖掉
def _merge(topic_path: str, patch: dict[str, Any]) -> bool:
    topic = storage.read_json(topic_path)
    if not topic:
        return False  # 项目在开题期间被删了 不再写回
    topic.update(patch)
    topic.pop("prepareError", None)
    storage.write_json(topic_path, topic)
    return True


# 一路开题：问一次 不成歇一会儿再问 直到拿到能落盘的字段
# 第一问给输出加了上限 超了会被截成半截 JSON 第二问起不再加上限
async def _ask(
    dir_path: str,
    slug: str,
    what: str,
    prompt: str,
    take: Callable[[dict[str, Any]], dict[str, Any]],
    tokens: int,
) -> dict[str, Any] | None:
    delay = RETRY_MIN
    attempt = 0
    last = ""
    while True:
        if not os.path.exists(os.path.join(dir_path, "topic.json")):
            return None  # 项目删了 收工
        cfg = ai_config(storage.global_settings())
        note = "没配模型 等配好自己接着跑"
        if cfg is not None:
            attempt += 1
            use = cfg if cfg.max_tokens > 0 or attempt > 1 else replace(cfg, max_tokens=tokens)
            try:
                # 开题不给工具：带上工具模型会反复搜资料 碰上查不到的问题能转到轮数用尽
                result: dict[str, Any] = await run_agent(use, dir_path, "none", prompt)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # 意外错误也只当这一问没成 不往外抛
                result = {"error": "exception", "message": str(exc)[:200]}
            if result.get("error"):
                note = f"{result.get('error')} {str(result.get('message') or '')[:80]}"
            else:
                out = parse_object(result.get("text", ""))
                patch = take(out) if out else {}
                if patch:
                    return patch
                note = "没给出 JSON 这一问白问了"
        if note != last:
            logger.info("开题 %s 没成 过一会儿自己再来 %s %s", what, slug, note)
            last = note
        await asyncio.sleep(delay)
        # 模型在只是没写对 歇一下马上重来 连不上或限流就一次比一次歇得久
        if note == "没给出 JSON 这一问白问了":
            delay = RETRY_MIN
        else:
            delay = min(RETRY_MAX, delay * 2)


# 一路从头跑到落盘 拿到就写 页面轮询马上就能看到标题
async def _part(
    dir_path: str,
    slug: str,
    what: str,
    note: str,
    question: str,
    take: Callable[[dict[str, Any]], dict[str, Any]],
    tokens: int,
) -> None:
    patch = await _ask(dir_path, slug, what, _prompt(question, note), take, tokens)
    if not patch:
        return
    if _merge(os.path.join(dir_path, "topic.json"), patch):
        logger.info("开题 %s 写好了 %s", what, slug)


# 后台开题 两路并行 都写成后去掉 preparing 错误字段一个都不写
async def prepare_topic(dir_path: str, slug: str, question: str) -> None:
    topic_path = os.path.join(dir_path, "topic.json")
    await asyncio.gather(
        _part(dir_path, slug, "标题", META_NOTE, question, _take_meta, META_TOKENS),
        _part(dir_path, slug, "底稿", BRIEF_NOTE, question, _take_brief, BRIEF_TOKENS),
    )
    topic = storage.read_json(topic_path)
    if not topic:
        return
    topic.pop("preparing", None)
    topic.pop("prepareError", None)
    storage.write_json(topic_path, topic)
    logger.info("开题完成 %s %s", slug, storage.text_or(topic.get("title")))


# 起一个后台开题任务并登记 删项目时会一起停
def launch(dir_path: str, slug: str, question: str) -> asyncio.Task:
    task = asyncio.create_task(prepare_topic(dir_path, slug, question))
    active.register(dir_path, task)
    task.add_done_callback(lambda done: active.unregister(dir_path, done))
    return task


# 补跑时拿原来的那句话 先用最早的一问 没有就退回标题与范围
def _question_of(root_dir: str, slug: str, topic: dict[str, Any]) -> str:
    first = next(
        (qa for qa in storage.read_qas(root_dir, slug) if not qa.get("retell") and not qa.get("lesson")),
        None,
    )
    question = storage.text_or(first.get("q")) if first else ""
    if question.strip():
        return question.strip()
    return " ".join(
        item for item in (storage.text_or(topic.get("title")), storage.text_or(topic.get("scope"))) if item
    )


# 该补跑开题的项目：没跑完的 没成的 底稿空着的 课程里那种不碰
def _wants_prepare(topic: dict[str, Any]) -> bool:
    if topic.get("course"):
        return False
    if topic.get("preparing") or topic.get("prepareError"):
        return True
    return not storage.text_or(topic.get("brief")).strip()


# 服务起来或首页取数据时补跑：没写完的开题接着跑 底稿必须有 页面不会看到没写好
def resume_all() -> int:
    root_dir = storage.root()
    try:
        names = os.listdir(root_dir)
    except OSError:
        return 0
    started = 0
    for name in names:
        try:
            dir_path = storage.check_slug(root_dir, name)
        except Exception:  # 不是项目目录的名字跳过
            continue
        topic_path = os.path.join(dir_path, "topic.json")
        if not os.path.isfile(topic_path) or active.running(dir_path):
            continue
        topic = storage.read_json(topic_path)
        if not topic or not _wants_prepare(topic):
            continue
        if not topic.get("preparing") or "prepareError" in topic:
            topic["preparing"] = True
            topic.pop("prepareError", None)
            storage.write_json(topic_path, topic)
        launch(dir_path, name, _question_of(root_dir, name, topic))
        started += 1
    if started:
        logger.info("补跑开题 %s 个", started)
    return started
