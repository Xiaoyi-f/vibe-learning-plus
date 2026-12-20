# LangGraph 状态定义 消息追加式合并 回答文字记最后一轮的
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    # 对话消息 模型与工具消息都追加进来
    messages: Annotated[list[AnyMessage], add_messages]
    # 最后一轮模型输出（工具调用那轮为空串）
    answer: str
    # 已经调了几轮模型 超过上限就停
    rounds: int
    # 因轮数超限停下的标记
    stopped: bool
