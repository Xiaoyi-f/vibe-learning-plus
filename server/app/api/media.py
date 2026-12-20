# 课程媒体的图片与视频 视频要支持 Range 才能拖进度条
import os
from collections.abc import Iterator

from fastapi import APIRouter, Header
from fastapi.responses import FileResponse, Response, StreamingResponse

from app.core.exception import BusinessException, ErrorCode
from app.services import storage

router = APIRouter()
MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
}
CHUNK = 1024 * 256  # 分块发 256KB 一次 拖动进度条不吃内存


# 课程的截图 只认项目 media/ 下的单层文件名
@router.get("/topic/{slug}/media/{name}")
async def media(slug: str, name: str) -> FileResponse:
    root_dir = storage.root()
    dir_path = storage.check_slug(root_dir, slug)
    ext = os.path.splitext(name)[1].lower()
    mime = MEDIA_TYPES.get(ext)
    if not mime or name != os.path.basename(name) or name.startswith("."):
        raise BusinessException(ErrorCode.BAD_REQUEST, "文件名不合法", 400)
    target = os.path.join(dir_path, "media", name)
    if not os.path.isfile(target):
        raise BusinessException(ErrorCode.NOT_FOUND, "截图不存在", 404)
    return FileResponse(target, media_type=mime, headers={"Cache-Control": "max-age=3600"})


# 视频流 按 Range 分段 不给 Range 就整段给
@router.get("/topic/{slug}/video")
async def video(slug: str, range_header: str = Header(default="", alias="range")) -> Response:
    root_dir = storage.root()
    dir_path = storage.check_slug(root_dir, slug)
    topic = storage.read_json(os.path.join(dir_path, "topic.json")) or {}
    course = topic.get("course") if isinstance(topic.get("course"), dict) else {}
    path = course.get("video") if isinstance(course.get("video"), str) else ""
    if not path or not os.path.isfile(path):
        raise BusinessException(ErrorCode.NOT_FOUND, "视频不存在", 404)
    size = os.path.getsize(path)
    mime = "video/webm" if path.lower().endswith(".webm") else "video/mp4"
    raw = range_header
    start = 0
    end = size - 1
    partial = False
    if raw.startswith("bytes=") and "-" in raw:
        left, right = raw[6:].split("-", 1)
        if left.strip():
            start = int(left)
            end = int(right) if right.strip() else size - 1
            partial = True
        elif right.strip():
            start = max(0, size - int(right))
            partial = True
    if start >= size or start > end:
        return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})

    def read_chunk() -> Iterator[bytes]:
        with open(path, "rb") as fh:
            fh.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = fh.read(min(CHUNK, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    headers = {
        "Content-Type": mime,
        "Content-Length": str(end - start + 1),
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
    }
    if partial:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return StreamingResponse(read_chunk(), status_code=206 if partial else 200, headers=headers)
