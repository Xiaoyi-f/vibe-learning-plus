# 统一返回体 成功码只认 0 前端拦截器按 code 剥壳
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class BaseResponse(BaseModel, Generic[T]):
    # 业务码 0 是成功 其余全是失败 见 core/exception.py 的 ErrorCode
    code: int = Field(default=0, description="业务码 0 成功")
    message: str = Field(default="ok", description="提示文案")
    data: T | None = Field(default=None, description="业务数据")


# 构造成功返回体 所有接口只走这个函数 不手拼 dict
def ok(data: Any = None) -> dict[str, Any]:
    return {"code": 0, "message": "ok", "data": data}
