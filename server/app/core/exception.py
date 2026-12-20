# 错误码与业务异常 与前端拦截器同一套口径 成功码只有 0
from typing import Any


class ErrorCode:
    # 成功码 全站唯一 不许出现 200 当成功
    SUCCESS = 0
    # 参数错误 400 段
    BAD_REQUEST = 40000
    MISSING_PARAM = 40001
    PARAM_INVALID = 40002
    # 权限与来源校验 401 / 403 段
    FORBIDDEN = 40101
    # 资源不存在 404 段
    NOT_FOUND = 40400
    # 上传与格式 413 / 415 段
    TOO_LARGE = 41300
    UNSUPPORTED_TYPE = 41500
    CONFLICT = 40900
    # 系统错误 500 段
    INTERNAL_ERROR = 50000


class BusinessException(Exception):
    # 业务异常 携带错误码 文案 以及实际返回的 HTTP 状态码
    def __init__(
        self,
        code: int = ErrorCode.BAD_REQUEST,
        message: str = "请求有误",
        http_status: int = 400,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.data = data
