# LangGraph 图 模型节点与工具节点来回 流式把文字与查资料状态交给调用方
import asyncio
import json
import os
import re
from typing import Any, AsyncIterator, Awaitable, Callable

from langchain_core.messages import AIMessage, AIMessageChunk, AnyMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    NotFoundError,
    PermissionDeniedError,
    RateLimitError,
)

from app.agents.state import AgentState
from app.agents.think import ThinkFilter
from app.core.config import settings
from app.core.log import get_logger
from app.services.llm_config import AiConfig, openai_base_url
from app.tools.guard import ToolContext, clip
from app.tools.registry import TOOL_MODES, build_tools

logger = get_logger(__name__)
Emit = Callable[[dict[str, Any]], Awaitable[None]]
MAX_RECURSION = 60  # 12 轮工具来回最多 24 步 留余量给条件边
MODEL_TIMEOUT_MAX = 600  # 单次模型请求最长 600 秒 与 timeoutMs 默认值一致


# 思考内容可能放在这些字段或分块类型里 各家实现叫法不同
THOUGHT_KEYS = ("reasoning_content", "reasoning", "thinking")
THOUGHT_TYPES = ("reasoning", "reasoning_content", "thinking")


# 消息内容转纯文字 content 可能是字符串或分段数组 思考块不算正文
def text_of(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and item.get("type") not in THOUGHT_TYPES and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "".join(parts)
    return ""


# 从原始增量里取思考字段 流式 chunk 原文
def raw_thought(chunk: dict[str, Any]) -> str:
    choices = chunk.get("choices") or (chunk.get("chunk") or {}).get("choices") or []
    if not choices:
        return ""
    delta = choices[0].get("delta") or {}
    for key in THOUGHT_KEYS:
        value = delta.get(key)
        if isinstance(value, str) and value:
            return value
    return ""


# 模型客户端 流式默认会把思考字段丢掉 这里挂回附加字段交给上游显示
class ThinkChatOpenAI(ChatOpenAI):
    def _convert_chunk_to_generation_chunk(
        self,
        chunk: dict[str, Any],
        default_chunk_class: type,
        base_generation_info: dict[str, Any] | None,
    ) -> Any:
        gen = super()._convert_chunk_to_generation_chunk(chunk, default_chunk_class, base_generation_info)
        if gen is None:
            return gen
        thought = raw_thought(chunk)
        if thought:
            msg = gen.message
            msg.additional_kwargs["thought"] = str(msg.additional_kwargs.get("thought") or "") + thought
        return gen


# 一块里带来的思考字 有的走附加字段 有的混在内容数组里
def thought_of(chunk: AIMessageChunk) -> str:
    extra = chunk.additional_kwargs or {}
    if isinstance(extra.get("thought"), str) and extra["thought"]:
        return extra["thought"]
    for key in THOUGHT_KEYS:
        value = extra.get(key)
        if isinstance(value, str) and value:
            return value
    content = chunk.content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and item.get("type") in THOUGHT_TYPES:
                for key in ("reasoning", "thinking", "text"):
                    value = item.get(key)
                    if isinstance(value, str):
                        parts.append(value)
                        break
        return "".join(parts)
    return ""


# 工具调用归一 name args id 参数串解析成对象
def normalize_calls(raw: object) -> list[dict[str, Any]]:
    calls: list[dict[str, Any]] = []
    if not isinstance(raw, list):
        return calls
    for index, item in enumerate(raw):
        if not isinstance(item, dict):
            continue
        name = item.get("name") or (item.get("function") or {}).get("name")
        if not name:
            continue
        args = item.get("args")
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except ValueError:
                args = {}
        if not isinstance(args, dict):
            args = {}
        calls.append({"id": item.get("id") or f"call_{index}", "name": str(name), "args": args})
    return calls


# 路径取最后一段 给状态行显示用
def _base(value: object) -> str:
    parts = [p for p in re.split(r"[\\/]", str(value or "")) if p]
    return parts[-1] if parts else ""


# 搜索词或路径太长截一下
def _cut(value: object) -> str:
    text = str(value if value is not None else "")
    return text[:40] + "…" if len(text) > 40 else text


# 工具在页面状态行里怎么念
def status_line(name: str, args: dict[str, Any]) -> str:
    if name == "read_file":
        return "在读 " + _base(args.get("path"))
    if name == "list_files":
        return "在看文件夹 " + _base(args.get("path") or "")
    if name == "grep":
        return "在搜「" + _cut(args.get("pattern")) + "」"
    if name == "web_search":
        return "在网上搜「" + _cut(args.get("query")) + "」"
    if name == "web_fetch":
        match = re.match(r"^https?://([^/:]+)", str(args.get("url") or ""), re.IGNORECASE)
        return "在看网页 " + match.group(1) if match else "在看网页"
    if name == "write_file":
        return "在存 " + _base(args.get("path"))
    return "在查资料"


# 建模型 走 OpenAI 兼容接口 key 为空时给占位串让客户端不发鉴权 思考字段留给页面
def build_llm(cfg: AiConfig, think_off: bool | None = None) -> ThinkChatOpenAI:
    kwargs: dict[str, Any] = {
        "model": cfg.model,
        "base_url": openai_base_url(cfg.base_url),
        "api_key": cfg.api_key or "EMPTY",
        "timeout": min(MODEL_TIMEOUT_MAX, max(10.0, cfg.timeout_ms / 1000)),
        "max_retries": 3,  # 网络抖动重试三次 与规范一致
    }
    if cfg.temperature is not None:
        kwargs["temperature"] = cfg.temperature
    if cfg.max_tokens > 0:
        kwargs["max_tokens"] = cfg.max_tokens
    # 默认不让模型长篇推理 设置里 ai.thinking 写成 true 才放开
    off = (not cfg.thinking) if think_off is None else think_off
    if off:
        body = think_off_body(cfg)
        if body:
            kwargs["extra_body"] = body
    return ThinkChatOpenAI(**kwargs)


# 关思考的请求体 各家叫法不同 一次带全 上游不认就按顺序退到下一个写法
# 实测 Deepseek-V4.1-Flash 带 thinking disabled 后首字 66 秒变 1.3 秒 整条 69 秒变 6 秒
THINK_OFF_VARIANTS: tuple[dict[str, Any], ...] = (
    {"thinking": {"type": "disabled"}, "enable_thinking": False},
    {"thinking": {"type": "disabled"}},
    {"enable_thinking": False},
)
# 每个 接口地址+模型 记下试到第几个写法 不认的写法下次跳过 只在内存里记 重启重试
_think_variant: dict[str, int] = {}


# 配置的键 换模型或换中转站就要重新试
def _think_key(cfg: AiConfig) -> str:
    return openai_base_url(cfg.base_url) + "|" + cfg.model


# 这次请求该带哪个关思考的字段 空表示不带
def think_off_body(cfg: AiConfig) -> dict[str, Any]:
    index = _think_variant.get(_think_key(cfg), 0)
    return dict(THINK_OFF_VARIANTS[index]) if index < len(THINK_OFF_VARIANTS) else {}


# 上游拒了这个写法 换下一个 返回还有没有下一个
def think_off_next(cfg: AiConfig) -> bool:
    key = _think_key(cfg)
    _think_variant[key] = _think_variant.get(key, 0) + 1
    return _think_variant[key] < len(THINK_OFF_VARIANTS)


# 建图 模型节点流式出字 有 tool_calls 转工具节点 工具节点跑完回模型节点
def build_graph(cfg: AiConfig, cwd: str, mode: str, emit: Emit):
    names = TOOL_MODES.get(mode, []) if cfg.tools and mode != "none" else []
    # 多账号场景仅可读写当前项目允许的目录，旧的整机读取配置不再启用
    ctx = ToolContext(cwd=cwd, sources=[], read_anywhere=False)
    tools = build_tools(ctx, names)
    tool_map = {tool.name: tool for tool in tools}
    use_tools = bool(tools)

    # 建带工具的模型 关思考的写法被拒时要能换一个重建
    def make_bound(think_off: bool) -> Any:
        client = build_llm(cfg, think_off)
        return client.bind_tools(tools) if tools else client

    # 模型节点 收一段过滤思考后发给页面 聚合出 tool_calls 决定要不要去查资料
    async def agent_node(state: AgentState) -> dict[str, Any]:
        rounds = int(state.get("rounds") or 0) + 1
        if rounds > settings.max_rounds:
            return {
                "answer": "",
                "rounds": rounds,
                "stopped": True,
                "messages": [AIMessage(content="")],
            }
        target = make_bound(True)
        while True:
            filt = ThinkFilter(cfg.strip_think)
            agg = None
            text = ""
            sent = False

            # 给页面发过字就不能重来了 重来会把已经画的字弄乱
            async def send(event: dict[str, Any]) -> None:
                nonlocal sent
                sent = True
                await emit(event)

            try:
                async for chunk in target.astream(state["messages"]):
                    agg = chunk if agg is None else agg + chunk
                    # 思考过程先流给页面 别让人对着空白等
                    thought = thought_of(chunk)
                    if thought:
                        await send({"think": thought})
                    piece = text_of(chunk.content)
                    if not piece:
                        continue
                    clean, mixed = filt.push(piece)
                    if mixed:
                        await send({"think": mixed})
                    if clean:
                        text += clean
                        await send({"delta": clean})
                break
            except BadRequestError as exc:
                # 还没给页面发过字 多半是上游不认关思考的字段 换一种写法重来
                if sent or cfg.thinking or not think_off_next(cfg):
                    raise
                logger.info("上游不认关思考的字段 换一种写法重试 %s %s", cfg.model, str(exc)[:120])
                target = make_bound(True)
        tail, tail_thought = filt.end()
        if tail_thought:
            await emit({"think": tail_thought})
        if tail:
            text += tail
            await emit({"delta": tail})
        calls = normalize_calls(getattr(agg, "tool_calls", None)) if agg is not None else []
        content = text_of(agg.content) if agg is not None else ""
        message = AIMessage(
            content=content,
            tool_calls=[
                {"name": c["name"], "args": c["args"], "id": c["id"], "type": "tool_call"}
                for c in calls
            ],
        )
        if calls:
            return {"answer": "", "rounds": rounds, "messages": [message]}
        return {"answer": text, "rounds": rounds, "messages": [message]}

    # 工具节点 先发重置状态让页面丢掉这轮作废的字 再逐个执行 结果截断后回模型
    async def tools_node(state: AgentState) -> dict[str, Any]:
        last = state["messages"][-1]
        calls = normalize_calls(getattr(last, "tool_calls", None))
        if calls:
            await emit({"status": status_line(calls[0]["name"], calls[0]["args"]), "reset": True})
        results: list[AnyMessage] = []
        for call in calls:
            tool = tool_map.get(call["name"])
            if tool is None:
                out = f"（没有这个工具：{call['name']}）"
            else:
                try:
                    out = str(await tool.ainvoke(call["args"]))
                except Exception as exc:  # 工具内部失败只把原因回给模型 不终止整次回答
                    out = f"（工具出错了：{clip(str(exc), 200)}）"
            results.append(
                ToolMessage(
                    content=clip(out, settings.max_tool_text),
                    tool_call_id=call["id"],
                    name=call["name"],
                )
            )
        return {"messages": results}

    # 条件边 轮数到顶或没有工具调用就结束 否则去工具节点
    def after_agent(state: AgentState) -> str:
        if state.get("stopped") or int(state.get("rounds") or 0) >= settings.max_rounds:
            return END
        last = state["messages"][-1]
        calls = normalize_calls(getattr(last, "tool_calls", None))
        return "tools" if calls else END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tools_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", after_agent, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile(), use_tools


# 异常转错误码 与前端 ERR 表同一套代号
def map_error(exc: Exception) -> tuple[str, str]:
    message = str(exc)[:400]
    if isinstance(exc, (AuthenticationError, PermissionDeniedError, NotFoundError)):
        return "model_unavailable", message
    if isinstance(exc, RateLimitError):
        return "rate_limited", message
    if isinstance(exc, (APITimeoutError, APIConnectionError, TimeoutError, asyncio.TimeoutError)):
        return "network", message
    if isinstance(exc, BadRequestError):
        lowered = message.lower()
        if any(word in lowered for word in ("context length", "too long", "maximum context")):
            return "prompt_too_large", message
        return "upstream_error", message
    if isinstance(exc, APIStatusError):
        if exc.status_code in (401, 403, 404):
            return "model_unavailable", message
        if exc.status_code == 429:
            return "rate_limited", message
        return "upstream_error", message
    lowered = message.lower()
    if any(word in lowered for word in ("invalid api key", "invalid token", "no such model", "model_not_found")):
        return "model_unavailable", message
    if any(word in lowered for word in ("connection", "timed out", "timeout")):
        return "network", message
    return "upstream_error", message


# 初始状态 模型名写经过加工的 user 材料
def initial_state(prompt: str) -> AgentState:
    return {
        "messages": [HumanMessage(content=prompt)],
        "answer": "",
        "rounds": 0,
        "stopped": False,
    }


# 一次非流式调用 开题用 返回 {text, model} 或 {error, message, text}
async def run_agent(cfg: AiConfig, cwd: str, mode: str, prompt: str) -> dict[str, Any]:
    async def emit(_event: dict[str, Any]) -> None:
        return None

    graph, _ = build_graph(cfg, cwd, mode, emit)
    try:
        result = await graph.ainvoke(initial_state(prompt), config={"recursion_limit": MAX_RECURSION})
    except Exception as exc:  # 网络与鉴权失败都转成错误码给上层展示
        code, message = map_error(exc)
        logger.warning("agent 调用失败 %s %s", code, message)
        return {"error": code, "message": message, "text": ""}
    if result.get("stopped") or int(result.get("rounds") or 0) >= settings.max_rounds:
        return {"error": "upstream_error", "message": "工具调用轮数太多，停下来了", "text": ""}
    answer = str(result.get("answer") or "")
    if not answer.strip():
        return {"error": "upstream_error", "message": "对方一个字都没回", "text": ""}
    return {"text": answer, "model": cfg.model}


# 流式调用 产出事件 think / delta / status(reset) / done / error
async def stream_agent(cfg: AiConfig, cwd: str, mode: str, prompt: str) -> AsyncIterator[dict[str, Any]]:
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    async def emit(event: dict[str, Any]) -> None:
        await queue.put(event)

    graph, _ = build_graph(cfg, cwd, mode, emit)

    # 后台跑图 结束往队列放收尾事件与哨兵
    async def runner() -> None:
        try:
            result = await graph.ainvoke(
                initial_state(prompt), config={"recursion_limit": MAX_RECURSION}
            )
            if result.get("stopped") or int(result.get("rounds") or 0) >= settings.max_rounds:
                await queue.put({"error": "upstream_error", "message": "工具调用轮数太多，停下来了", "text": ""})
            elif not str(result.get("answer") or "").strip():
                await queue.put({"error": "upstream_error", "message": "对方一个字都没回", "text": ""})
            else:
                await queue.put({"done": True, "text": result.get("answer"), "model": cfg.model})
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # 流式失败把错误码交给页面提示
            code, message = map_error(exc)
            logger.warning("流式回答失败 %s %s", code, message)
            await queue.put({"error": code, "message": message, "text": ""})
        finally:
            await queue.put(None)

    task = asyncio.create_task(runner())
    try:
        while True:
            event = await queue.get()
            if event is None:
                break
            yield event
    finally:
        if not task.done():
            task.cancel()
