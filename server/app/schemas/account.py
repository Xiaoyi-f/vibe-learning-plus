# 账号请求只允许对应流程需要的字段，服务端统一规范化邮箱
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr, field_validator


class Address(BaseModel):
    # 不从客户端接受账号 ID 和目录
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=254)

    @field_validator("email")
    @classmethod
    def normalize(cls, value: str) -> str:
        if not value.isascii():
            raise ValueError("请使用英文邮箱地址")
        return value.lower()


class Picture(Address):
    # 一张验证码图片对应一个随机标识
    captchaId: str = Field(pattern=r"^[0-9a-f]{32}$")
    captcha: str = Field(pattern=r"^[0-9]{4}$")


class CodeRequest(Picture):
    # 注册和重置密码的验证码不可混用
    purpose: Literal["register", "reset"]


class Login(Picture):
    # 明文只参与本次校验，不参与日志输出
    password: SecretStr = Field(min_length=10, max_length=128)


class Verification(Address):
    # 注册和重置密码都需要验证邮箱所有权
    code: str = Field(pattern=r"^[0-9]{6}$")
    password: SecretStr = Field(min_length=10, max_length=128)
