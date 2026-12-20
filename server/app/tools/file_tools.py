# 文件类工具 读文件 列目录 正则搜索 写资料 全部过 guard 的权限边界
import os
import re

from app.core.config import settings
from app.services import storage
from app.tools.guard import ToolContext, clip, resolve_read, resolve_write


# 读一个文本文件 目录就转成列目录 超长只给前面 200KB
def read_file(ctx: ToolContext, raw_path: str | None) -> str:
    target = resolve_read(ctx, raw_path)
    if not target:
        return f"（读不到 {raw_path}：只能读这个学习项目的文件夹和它指定的资料路径）"
    if not os.path.exists(target):
        return f"（没有这个文件：{raw_path}）"
    if os.path.isdir(target):
        return list_files(ctx, raw_path)
    size = os.path.getsize(target)
    with open(target, "r", encoding="utf-8", errors="replace") as fh:
        if size > settings.max_read:
            head = fh.read(settings.max_read)
            return head + f"\n…（这个文件有 {size} 字节，只给了前面 {settings.max_read}）"
        return fh.read() or "（空文件）"


# 列出文件夹里有什么 最多 300 项 隐藏项不列
def list_files(ctx: ToolContext, raw_path: str | None) -> str:
    target = resolve_read(ctx, raw_path or ".")
    if not target:
        return f"（看不到 {raw_path}：只能看这个学习项目的文件夹和它指定的资料路径）"
    if not os.path.isdir(target):
        return f"（这不是文件夹：{raw_path}）"
    try:
        entries = sorted(os.scandir(target), key=lambda e: e.name)[:300]
    except OSError as exc:
        return f"（读不了目录：{exc}）"
    if not entries:
        return "（空的）"
    return "\n".join(e.name + ("/" if e.is_dir() else "") for e in entries)


# 在文件夹里按正则搜文本 返回命中的行 最多 80 条
def grep(ctx: ToolContext, pattern: str | None, raw_path: str | None = None) -> str:
    target = resolve_read(ctx, raw_path or ".")
    if not target:
        return f"（搜不到 {raw_path}：只能搜这个学习项目的文件夹和它指定的资料路径）"
    try:
        regex = re.compile(str(pattern or ""), re.IGNORECASE)
    except re.error:
        return "（正则写得不对）"
    hits: list[str] = []

    def walk(folder: str, depth: int) -> None:
        if hits and len(hits) >= 80 or depth > 8:
            return
        try:
            entries = list(os.scandir(folder))
        except OSError:
            return
        for entry in entries:
            if len(hits) >= 80:
                return
            if entry.is_symlink():
                continue
            if entry.is_dir():
                if not storage.skip_dir(entry.name):
                    walk(entry.path, depth + 1)
                continue
            try:
                if entry.stat().st_size > 2_000_000:  # 2MB 以上的文件不搜 防卡死
                    continue
                with open(entry.path, "r", encoding="utf-8", errors="ignore") as fh:
                    content = fh.read()
            except OSError:
                continue
            for index, line in enumerate(content.split("\n")):
                if regex.search(line):
                    rel = os.path.relpath(entry.path, ctx.cwd).replace(os.sep, "/")
                    hits.append(f"{rel}:{index + 1}: {line.strip()[:240]}")
                    if len(hits) >= 80:
                        return

    if os.path.isfile(target):
        with open(target, "r", encoding="utf-8", errors="ignore") as fh:
            content = fh.read()
        for index, line in enumerate(content.split("\n")):
            if regex.search(line):
                hits.append(f"{os.path.basename(target)}:{index + 1}: {line.strip()[:240]}")
                if len(hits) >= 80:
                    break
    else:
        walk(target, 0)
    return "\n".join(hits) if hits else "（没搜到）"


# 把一段文字存进项目 files/ 路径相对 files/ 超 512KB 拒绝
def write_file(ctx: ToolContext, raw_path: str | None, content: object) -> str:
    # 模型有时会把 files/ 前缀也写进路径 去掉 别落成 files/files/
    rel = re.sub(r"^[/\\]+", "", str(raw_path or ""))
    rel = re.sub(r"^files[/\\]+", "", rel, flags=re.IGNORECASE)
    if not rel:
        return "（要写哪个文件？）"
    target = resolve_write(ctx, rel)
    if not target:
        return "（只能存在这个学习项目的 files/ 里）"
    text = str(content if content is not None else "")
    if len(text) > settings.max_write:
        return f"（太长了，一次最多 {settings.max_write} 个字符）"
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as fh:
        fh.write(text)
    shown = os.path.relpath(target, os.path.join(ctx.cwd, "files")).replace(os.sep, "/")
    return f"存好了：files/{shown}（{len(text)} 个字符）"
