# 提问流式服务 把多轮对话压成一段材料 交给 LangGraph 图 事件转成 SSE 文本
import asyncio
import json
import os
from typing import Any, AsyncIterator

from app.agents.graph import stream_agent
from app.core.log import get_logger
from app.services import active, storage
from app.services.llm_config import ai_config

logger = get_logger(__name__)


# 一行一个 data: JSON 事件 与前端 streamAsk 约定一致
def sse(event: dict[str, Any]) -> str:
    return "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"


# 多轮对话拼成一段材料
def flatten(turns: list[dict[str, str]]) -> str:
    if len(turns) == 1:
        return turns[0]["content"]
    first, last = turns[0], turns[-1]
    history = "\n\n".join(
        ("导师（你）：" if turn.get("role") == "assistant" else "学习者：") + turn.get("content", "")
        for turn in turns[1:-1]
    )
    return (
        first.get("content", "")
        + ("\n\n【之前的对话】\n" + history if history else "")
        + "\n\n【学习者现在说】\n"
        + last.get("content", "")
    )


# 一次提问的事件流 模型没配直接回 no_ai 任务登记进 active 方便删项目时停掉
async def ask_stream(
    dir_path: str, slug: str, turns: list[dict[str, str]], use_tools: bool
) -> AsyncIterator[str]:
    task = asyncio.current_task()
    if task is not None:
        active.register(dir_path, task)
    try:
        cfg = ai_config(storage.global_settings())
        if cfg is None:
            yield sse({"error": "no_ai", "message": "没配 AI 接口", "text": ""})
            return
        if use_tools:
            os.makedirs(os.path.join(dir_path, "files"), exist_ok=True)
        prompt = flatten(turns)
        mode = "learn" if use_tools else "none"
        logger.info("回答开始 %s 工具=%s", slug, use_tools)
        async for event in stream_agent(cfg, dir_path, mode, prompt):
            if "error" in event:
                logger.warning("回答失败 %s %s", slug, event.get("error"))
            yield sse(event)
    finally:
        if task is not None:
            active.unregister(dir_path, task)
