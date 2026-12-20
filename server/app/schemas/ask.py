# 提问接口入参 多轮对话按原顺序传
from pydantic import BaseModel, Field


class Turn(BaseModel):
    # 角色 user 或 assistant 与 OpenAI 口径一致
    role: str = Field(default="user", description="角色 user 或 assistant")
    content: str = Field(min_length=1, description="这一轮的文字")


class AskRequest(BaseModel):
    # 页面把材料拼成一条 user 消息 这里仍按 turn 列表收 兼容追问
    turns: list[Turn] = Field(min_length=1, description="对话轮次")
    # 是否允许模型用工具 默认允许 关掉就是纯对话
    tools: bool = Field(default=True, description="是否允许工具调用")
