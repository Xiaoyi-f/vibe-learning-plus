# 工具注册表 把权限上下文包成 LangChain StructuredTool 供模型调用
import asyncio

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.tools import file_tools, web_tools
from app.tools.guard import ToolContext

# 回答用的工具集合 learn 能写文件 开题不带工具走 none
TOOL_MODES: dict[str, list[str]] = {
    "learn": ["read_file", "list_files", "grep", "web_search", "web_fetch", "write_file"],
}


class ReadFileArgs(BaseModel):
    # 读文件入参 路径可相对项目目录也可绝对
    path: str = Field(description="文件路径")


class ListFilesArgs(BaseModel):
    # 列目录入参 可省略表示项目根
    path: str = Field(default="", description="文件夹路径，可省略")


class GrepArgs(BaseModel):
    # 正则搜索入参
    pattern: str = Field(description="正则表达式")
    path: str = Field(default="", description="在哪个文件夹里搜，省略就是项目文件夹")


class WebSearchArgs(BaseModel):
    # 搜索入参
    query: str = Field(description="搜索词")


class WebFetchArgs(BaseModel):
    # 取网页入参
    url: str = Field(description="网页地址，http 或 https")


class WriteFileArgs(BaseModel):
    # 写资料入参 只能写 files/
    path: str = Field(description="相对 files/ 的路径，例如 笔记/索引.md")
    content: str = Field(description="文件内容")


# 建工具列表 闭包绑住 ctx 工具函数内部只走 guard 的权限判断
def build_tools(ctx: ToolContext, names: list[str]) -> list[StructuredTool]:
    builders: dict[str, StructuredTool] = {
        "read_file": StructuredTool.from_function(
            coroutine=_async(file_tools.read_file, ctx),
            name="read_file",
            description="读一个文本文件。路径可以是相对于这个学习项目文件夹的，也可以是绝对路径。",
            args_schema=ReadFileArgs,
        ),
        "list_files": StructuredTool.from_function(
            coroutine=_async(file_tools.list_files, ctx),
            name="list_files",
            description="列出一个文件夹里有什么。路径相对于学习项目文件夹，省略就是项目本身。",
            args_schema=ListFilesArgs,
        ),
        "grep": StructuredTool.from_function(
            coroutine=_async_grep(ctx),
            name="grep",
            description="在文件夹里按正则搜文本，返回命中的行。",
            args_schema=GrepArgs,
        ),
        "web_search": StructuredTool.from_function(
            coroutine=_async_web(web_tools.web_search),
            name="web_search",
            description="在网上搜，返回几条结果的标题、链接和摘要。",
            args_schema=WebSearchArgs,
        ),
        "web_fetch": StructuredTool.from_function(
            coroutine=_async_web(web_tools.web_fetch),
            name="web_fetch",
            description="打开一个网页，把它变成纯文字读回来。",
            args_schema=WebFetchArgs,
        ),
        "write_file": StructuredTool.from_function(
            coroutine=_async_write(ctx),
            name="write_file",
            description="把一段文字存成文件。只能存在这个学习项目的 files/ 里；路径写相对 files/ 的。",
            args_schema=WriteFileArgs,
        ),
    }
    return [builders[name] for name in names if name in builders]


# 包一层线程池 同步文件与网络操作不堵事件循环
def _async(func, ctx: ToolContext):
    async def run(path: str = "") -> str:
        return await asyncio.to_thread(func, ctx, path)

    return run


# grep 两个参数 单独包一层适配 StructuredTool 的位置参数调用
def _async_grep(ctx: ToolContext):
    async def run(pattern: str, path: str = "") -> str:
        return await asyncio.to_thread(file_tools.grep, ctx, pattern, path or None)

    return run


# 网络工具不需要 ctx 同样丢线程池
def _async_web(func):
    async def run(**kwargs) -> str:
        value = kwargs.get("query") if "query" in kwargs else kwargs.get("url")
        return await asyncio.to_thread(func, value)

    return run


# 写文件两个参数
def _async_write(ctx: ToolContext):
    async def run(path: str, content: str) -> str:
        return await asyncio.to_thread(file_tools.write_file, ctx, path, content)

    return run
