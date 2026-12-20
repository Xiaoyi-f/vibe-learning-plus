# 工具权限边界 读只限项目文件夹与 sources 路径 readAnywhere 打开才整机可读 写只限 files/
import os


# 工具执行上下文 一次提问内固定不变
class ToolContext:
    # cwd 是项目目录 sources 是 topic.json 指定的资料文件夹
    def __init__(self, cwd: str, sources: list[str], read_anywhere: bool) -> None:
        self.cwd = os.path.abspath(cwd)
        self.sources = [os.path.abspath(s) for s in sources]
        self.read_anywhere = bool(read_anywhere)


# 判断 target 是否落在 base 里面 相等也算
def is_inside(base: str, target: str) -> bool:
    base_n = os.path.normcase(os.path.realpath(base))
    target_n = os.path.normcase(os.path.realpath(target))
    if target_n == base_n:
        return True
    return target_n.startswith(base_n.rstrip(os.sep) + os.sep)


# 读权限解析 p 可以是相对项目目录的路径或绝对路径 越界返回 None
def resolve_read(ctx: ToolContext, raw_path: str | None) -> str | None:
    raw = str(raw_path or ".")
    raw = os.path.expanduser(raw)
    target = raw if os.path.isabs(raw) else os.path.abspath(os.path.join(ctx.cwd, raw))
    if is_inside(ctx.cwd, target):
        return target
    for folder in ctx.sources:
        if is_inside(folder, target):
            return target
    if ctx.read_anywhere:
        return target
    return None


# 写权限解析 p 相对 files/ 只许落在 reports 的 files 目录里 越界返回 None
def resolve_write(ctx: ToolContext, raw_path: str | None) -> str | None:
    raw = str(raw_path or "").lstrip("/\\")
    base = os.path.join(ctx.cwd, "files")
    target = os.path.abspath(os.path.join(base, raw))
    return target if is_inside(ctx.cwd, base) and is_inside(base, target) else None


# 截断工具结果 太长会撑爆上下文
def clip(value: object, limit: int) -> str:
    text = str(value if value is not None else "")
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n…（太长，截了，后面还有 {len(text) - limit} 个字）"
