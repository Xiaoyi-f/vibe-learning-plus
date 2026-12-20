# 数据目录存储层 只读写 <VIBE_LEARNING_HOME> 下的 json 文本与资料 格式与旧 Node 版完全兼容
import json
import os
import random
import re
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

from app.core.config import data_home, prompts_dir
from app.core.exception import BusinessException, ErrorCode
from app.services import active

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")  # 项目目录名 只许小写字母数字连字符
DOC_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,80}$")  # 问答 id 与文件名一致 最长 80
COLS = ["qa"]  # 文档集合白名单 只允许问答集合
MAX_FILE_BYTES = 512 * 1024  # 单个资料文件最大 512KB 与旧版一致
MAX_LIST_FILES = 300  # 资料列表最多列 300 个 防止大目录卡页面
DEFAULT_LEARNER = (
    "没有特别说明。当他从零学起：讲真概念、真术语，每个术语紧跟一句大白话；"
    "图上的字写成完整的话，不用暗号式的缩写。"
)
_SKIP_DIRS = {".git", "node_modules", ".cache", "dist", "build", ".next", "__pycache__"}


# 当前时间 ISO 串 精确到毫秒 与旧数据 at 字段同格式
def now_iso() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="milliseconds")
        .replace("+00:00", "Z")
    )


# 取非空字符串 空白串当没有
def text_or(value: Any) -> str:
    return value.strip() if isinstance(value, str) and value.strip() else ""


# 取列表 非数组一律当空数组
def as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


# 36 进制时间戳 拼随机尾巴做短 id
def base36(num: int) -> str:
    chars = "0123456789abcdefghijklmnopqrstuvwxyz"
    out = ""
    while num > 0:
        num, rem = divmod(num, 36)
        out = chars[rem] + out
    return out or "0"


# 生成新的问答 id 与旧版 newId 同形
def new_id() -> str:
    ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    tail = "".join(random.choice("0123456789abcdefghijklmnopqrstuvwxyz") for _ in range(6))
    return base36(ms) + tail


# 作用域随流式响应和异步开题任务传递，目录标识只能来自已验证的账号
_workspace = ContextVar[str]("workspace", default="")


@contextmanager
def workspace(identifier: str) -> Iterator[None]:
    if identifier != "legacy" and not re.fullmatch(r"[0-9a-f]{32}", identifier):
        raise BusinessException(ErrorCode.FORBIDDEN, "账号目录无效", 403)
    token = _workspace.set(identifier)
    try:
        yield
    finally:
        _workspace.reset(token)


# 数据目录根 不存在就建
def root(create: bool = True) -> str:
    home = data_home()
    identifier = _workspace.get()
    if identifier and identifier != "legacy":
        home = os.path.join(home, "_accounts", identifier)
    if create:
        os.makedirs(home, exist_ok=True)
    return home


# 校验 slug 不合法直接抛 404
def check_slug(root_dir: str, slug: str) -> str:
    if not SLUG_RE.match(slug or "") or not os.path.isfile(
        os.path.join(root_dir, slug, "topic.json")
    ):
        raise BusinessException(ErrorCode.NOT_FOUND, "没有这个学习项目", 404)
    return os.path.join(root_dir, slug)


# 读 JSON 文件 坏文件或不存在返回 None
def read_json(path: str) -> dict[str, Any] | None:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            value = json.load(fh)
        return value if isinstance(value, dict) else None
    except (OSError, ValueError):
        return None


# 原子写 JSON 先写临时文件再改名 断电不半截
def write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(value, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


# 文件修改时间 不存在返回 0 给 rev 对比用
def mtime(path: str) -> float:
    try:
        return os.stat(path).st_mtime * 1000
    except OSError:
        return 0.0


# 所有账号共用根目录 settings.json 的模型配置
def global_settings() -> dict[str, Any]:
    return read_json(os.path.join(data_home(), "settings.json")) or {}


# 学习者是谁 读 profile.json 没写用默认
def learner() -> str:
    profile = read_json(os.path.join(root(), "profile.json")) or {}
    value = profile.get("learner")
    return value.strip() if isinstance(value, str) and value.strip() else DEFAULT_LEARNER


# 回答格式全文 每次现读 改了 answer-spec 立即生效
def answer_spec() -> str:
    with open(os.path.join(prompts_dir(), "answer-spec.md"), "r", encoding="utf-8") as fh:
        return fh.read()


# 开题格式全文 新项目后台起标题写底稿用
def topic_spec() -> str:
    with open(os.path.join(prompts_dir(), "topic-spec.md"), "r", encoding="utf-8") as fh:
        return fh.read()


# 页面版本号 回答格式改了让开着的学习页重新取材料
def page_rev() -> float:
    return max(
        mtime(os.path.join(prompts_dir(), "answer-spec.md")),
        mtime(os.path.join(prompts_dir(), "topic-spec.md")),
    )


# 读一个项目的全部问答 按 at 升序
def read_qas(root_dir: str, slug: str) -> list[dict[str, Any]]:
    qa_dir = os.path.join(root_dir, slug, "data", "qa")
    try:
        names = [n for n in os.listdir(qa_dir) if n.endswith(".json")]
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for name in names:
        qa = read_json(os.path.join(qa_dir, name))
        if qa and text_or(qa.get("q")):
            out.append(qa)
    out.sort(key=lambda item: str(item.get("at", "")))
    return out


# 首页：学过的项目 最近问过的在前
def list_topics(root_dir: str) -> list[dict[str, Any]]:
    try:
        dirs = [
            d
            for d in os.listdir(root_dir)
            if SLUG_RE.match(d) and os.path.isfile(os.path.join(root_dir, d, "topic.json"))
        ]
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for slug in dirs:
        topic = read_json(os.path.join(root_dir, slug, "topic.json")) or {}
        qas = read_qas(root_dir, slug)
        retold = {q.get("thread") for q in qas if q.get("retell") and q.get("thread")}
        asked = [
            q for q in qas if q.get("thread") not in retold and not q.get("lesson")
        ]
        last = asked[-1] if asked else None
        course_raw = topic.get("course")
        course = None
        if isinstance(course_raw, dict) and text_or(course_raw.get("name")):
            course = {
                "id": text_or(course_raw.get("id")) or course_raw.get("name"),
                "name": course_raw.get("name"),
                "no": course_raw.get("no"),
                "total": course_raw.get("total"),
                "teacher": course_raw.get("teacher") or "",
                "duration": course_raw.get("duration") or "",
            }
        out.append(
            {
                "slug": slug,
                "title": text_or(topic.get("title")) or slug,
                "scope": text_or(topic.get("scope")),
                "count": len(asked),
                "last": last.get("q", "") if last else "",
                "at": (qas[-1].get("at") if qas else "") or topic.get("createdAt") or "",
                "preparing": bool(topic.get("preparing")),
                "course": course,
            }
        )
    out.sort(key=lambda item: str(item.get("at", "")), reverse=True)
    return out


# 首页：收进思维模型的图 所有项目的 最近收的在前
def list_models(root_dir: str) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        dirs = [
            d
            for d in os.listdir(root_dir)
            if SLUG_RE.match(d) and os.path.isfile(os.path.join(root_dir, d, "topic.json"))
        ]
    except OSError:
        return out
    for slug in dirs:
        topic = read_json(os.path.join(root_dir, slug, "topic.json")) or {}
        for qa in read_qas(root_dir, slug):
            for index, block in enumerate(as_list(qa.get("blocks"))):
                if not isinstance(block, dict):
                    continue
                if (
                    block.get("t") != "view"
                    or block.get("kind") != "draw"
                    or not text_or(block.get("kept"))
                    or not text_or(block.get("svg"))
                ):
                    continue
                out.append(
                    {
                        "slug": slug,
                        "project": text_or(topic.get("title")) or slug,
                        "qa": qa.get("id"),
                        "thread": qa.get("thread") or "",
                        "i": index,
                        "title": text_or(block.get("title")),
                        "alt": text_or(block.get("alt")),
                        "svg": block.get("svg"),
                        "at": block.get("kept"),
                    }
                )
    out.sort(key=lambda item: str(item.get("at", "")), reverse=True)
    return out


# 首页数据 一次给全
def home_data() -> dict[str, Any]:
    root_dir = root()
    return {
        "topics": list_topics(root_dir),
        "models": list_models(root_dir),
        "page": page_rev(),
    }


# 读项目 topic.json 不存在抛 404
def require_topic(root_dir: str, slug: str) -> dict[str, Any]:
    dir_path = check_slug(root_dir, slug)
    topic = read_json(os.path.join(dir_path, "topic.json"))
    if not topic:
        raise BusinessException(ErrorCode.NOT_FOUND, "读不了项目文件", 404)
    return topic


# 开新项目 马上建目录与 topic 后台开题另起任务
def new_topic(question: str) -> str:
    root_dir = root()
    slug = ""
    while not slug or os.path.exists(os.path.join(root_dir, slug)):
        ms = int(datetime.now(timezone.utc).timestamp() * 1000)
        tail = "".join(random.choice("0123456789abcdefghijklmnopqrstuvwxyz") for _ in range(3))
        slug = base36(ms) + tail
    plain = re.sub(r"\s+", " ", question).strip()
    title = plain if len(plain) <= 24 else plain[:24] + "…"
    topic = {
        "schema": 2,
        "slug": slug,
        "title": title,
        "scope": "",
        "learner": learner(),
        "sources": [],
        "brief": "",
        "starters": [],
        "createdAt": now_iso(),
        "preparing": True,
    }
    dir_path = os.path.join(root_dir, slug)
    write_json(os.path.join(dir_path, "topic.json"), topic)
    os.makedirs(os.path.join(dir_path, "files"), exist_ok=True)
    return slug


# 手工重跑开题用 拿最早的那一问答当原话 没有就退回标题与范围
def restart_prepare(slug: str) -> tuple[str, str]:
    root_dir = root()
    dir_path = check_slug(root_dir, slug)
    path = os.path.join(dir_path, "topic.json")
    topic = read_json(path)
    if not topic:
        raise BusinessException(ErrorCode.NOT_FOUND, "读不了项目文件", 404)
    if topic.get("preparing"):
        raise BusinessException(ErrorCode.CONFLICT, "底稿正在写 等它写完", 409)
    if text_or(topic.get("brief")):
        raise BusinessException(ErrorCode.CONFLICT, "这个项目已经有底稿了", 409)
    first = next(
        (qa for qa in read_qas(root_dir, slug) if not qa.get("retell") and not qa.get("lesson")),
        None,
    )
    question = text_or(first.get("q")) if first else ""
    if not question:
        question = " ".join(item for item in (text_or(topic.get("title")), text_or(topic.get("scope"))) if item)
    topic["preparing"] = True
    topic.pop("prepareError", None)
    write_json(path, topic)
    return dir_path, question


# 删项目 整个目录挪进 _deleted/<时间戳>-<slug> 不是真删 正在跑的任务先停
def delete_topic(slug: str) -> None:
    root_dir = root()
    dir_path = check_slug(root_dir, slug)
    topic = read_json(os.path.join(dir_path, "topic.json")) or {}
    if topic.get("course"):
        raise BusinessException(ErrorCode.CONFLICT, "课程的一集不在这里删", 409)
    active.cancel_all(dir_path)
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    target = os.path.join(root_dir, "_deleted", f"{stamp}-{slug}")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.move(dir_path, target)


# 问答文档路径校验 path 形如 qa/<id> 不合法返回 None
def doc_file(root_dir: str, slug: str, doc_path: str) -> str | None:
    parts = (doc_path or "").split("/")
    if len(parts) != 2:
        return None
    col, doc_id = parts
    if col not in COLS or not DOC_ID_RE.match(doc_id or ""):
        return None
    return os.path.join(root_dir, slug, "data", col, doc_id + ".json")


# 读一份问答文档
def get_doc(slug: str, doc_path: str) -> dict[str, Any]:
    root_dir = root()
    check_slug(root_dir, slug)
    path = doc_file(root_dir, slug, doc_path)
    if not path:
        raise BusinessException(ErrorCode.BAD_REQUEST, "path 不对", 400)
    doc = read_json(path) if os.path.isfile(path) else None
    if doc is None:
        raise BusinessException(ErrorCode.NOT_FOUND, "没有这份问答", 404)
    return doc


# 写一份问答文档 页面流式回答结束后保存
def put_doc(slug: str, doc_path: str, body: dict[str, Any]) -> None:
    root_dir = root()
    check_slug(root_dir, slug)
    path = doc_file(root_dir, slug, doc_path)
    if not path:
        raise BusinessException(ErrorCode.BAD_REQUEST, "path 不对", 400)
    if not isinstance(body, dict):
        raise BusinessException(ErrorCode.BAD_REQUEST, "文档要是 JSON 对象", 400)
    # 原样保留 blocks 里的逐页图和可选的 companion，不改变备注引用的块序号
    write_json(path, body)


# 删一条备注 连同挂着的问答挪进 _deleted/<slug>-备注/ 删错能挪回
def delete_doc(slug: str, doc_path: str) -> None:
    root_dir = root()
    dir_path = check_slug(root_dir, slug)
    path = doc_file(root_dir, slug, doc_path)
    if not path:
        raise BusinessException(ErrorCode.BAD_REQUEST, "path 不对", 400)
    if not os.path.isfile(path):
        return
    rel = os.path.relpath(path, os.path.join(dir_path, "data"))
    target = os.path.join(root_dir, "_deleted", img_safe_name(slug) + "-备注", rel)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.move(path, target)


# 目录名保持原样 不替换字符 只给拼接路径用
def img_safe_name(name: str) -> str:
    return name


# 新加一份问答 服务端生成 id
def add_doc(slug: str, col: str, body: dict[str, Any]) -> str:
    root_dir = root()
    check_slug(root_dir, slug)
    if col not in COLS:
        raise BusinessException(ErrorCode.BAD_REQUEST, "col 不对", 400)
    if not isinstance(body, dict):
        raise BusinessException(ErrorCode.BAD_REQUEST, "文档要是 JSON 对象", 400)
    doc_id = new_id()
    write_json(os.path.join(root_dir, slug, "data", col, doc_id + ".json"), body)
    return doc_id


# 列一个集合的全部文档 可按字段排序
def list_docs(slug: str, col: str, order_by: str) -> list[dict[str, Any]]:
    root_dir = root()
    check_slug(root_dir, slug)
    if col not in COLS:
        raise BusinessException(ErrorCode.BAD_REQUEST, "col 不对", 400)
    folder = os.path.join(root_dir, slug, "data", col)
    try:
        names = [n for n in os.listdir(folder) if n.endswith(".json")]
    except OSError:
        return []
    docs: list[dict[str, Any]] = []
    for name in names:
        data = read_json(os.path.join(folder, name))
        if isinstance(data, dict):
            docs.append({"id": name[:-5], "data": data})
    if order_by:
        docs.sort(key=lambda d: str(d["data"].get(order_by, "")))
    return docs


# 页面每两秒问一次 哪些变了 变了的才重新取
def rev(slug: str) -> dict[str, Any]:
    root_dir = root()
    dir_path = check_slug(root_dir, slug)
    files = list_files(slug)
    docs: dict[str, float] = {}
    for col in COLS:
        folder = os.path.join(dir_path, "data", col)
        try:
            names = [n for n in os.listdir(folder) if n.endswith(".json")]
        except OSError:
            continue
        for name in names:
            docs[f"{col}/{name[:-5]}"] = mtime(os.path.join(folder, name))
    return {
        "page": page_rev(),
        "topic": mtime(os.path.join(dir_path, "topic.json")),
        "files": f"{len(files)}:{(files[0]['mtime'] if files else 0)}",
        "docs": docs,
    }


# 列项目 files/ 下的资料 最近改的在前
def list_files(slug: str) -> list[dict[str, Any]]:
    root_dir = root()
    base = os.path.join(root_dir, slug, "files")
    out: list[dict[str, Any]] = []

    def walk(folder: str, rel: str) -> None:
        try:
            entries = list(os.scandir(folder))
        except OSError:
            return
        for entry in entries:
            if entry.name.startswith(".") or len(out) >= MAX_LIST_FILES:
                continue
            name = f"{rel}/{entry.name}" if rel else entry.name
            if entry.is_dir():
                walk(entry.path, name)
            elif entry.is_file():
                st = entry.stat()
                out.append({"name": name, "size": st.st_size, "mtime": st.st_mtime * 1000})

    walk(base, "")
    out.sort(key=lambda item: item["mtime"], reverse=True)
    return out


# 资料文件绝对路径 name 不许跳出 files/ 目录
def file_abs(slug: str, name: str) -> str:
    root_dir = root()
    base = os.path.abspath(os.path.join(root_dir, slug, "files"))
    target = os.path.abspath(os.path.join(base, name or ""))
    if not name or not (target == base or target.startswith(base + os.sep)):
        raise BusinessException(ErrorCode.BAD_REQUEST, "文件路径不合法", 400)
    return target


# 读一份资料文本 超过 512KB 拒绝 防页面卡死
def read_file_text(slug: str, name: str) -> dict[str, Any]:
    root_dir = root()
    check_slug(root_dir, slug)
    path = file_abs(slug, name)
    if not os.path.isfile(path):
        raise BusinessException(ErrorCode.NOT_FOUND, "没有这个文件", 404)
    st = os.stat(path)
    if st.st_size > MAX_FILE_BYTES:
        raise BusinessException(ErrorCode.TOO_LARGE, "文件太大了", 413)
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    return {"name": name, "text": text, "mtime": st.st_mtime * 1000}


# topic.json 的 sources 里写的、确实存在的文件夹 给 AI 读文件工具用
def source_dirs(dir_path: str) -> list[str]:
    topic = read_json(os.path.join(dir_path, "topic.json")) or {}
    found: list[str] = []
    for item in as_list(topic.get("sources")):
        if not isinstance(item, dict):
            continue
        raw = text_or(item.get("path"))
        if not raw:
            continue
        raw = os.path.expanduser(raw)
        target = raw if os.path.isabs(raw) else os.path.abspath(os.path.join(dir_path, raw))
        try:
            if os.path.isdir(target):
                folder = target
            elif os.path.isfile(target):
                folder = os.path.dirname(target)
            else:
                continue  # 路径不存在就跳过 与旧版 statSync 抛错一致
            if os.path.isdir(folder) and folder not in found:
                found.append(folder)
        except OSError:
            continue
    return found[:8]


# 给工具用的跳过目录判断
def skip_dir(name: str) -> bool:
    return name in _SKIP_DIRS
