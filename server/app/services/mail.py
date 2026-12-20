# 163 SMTP 配置与发信，从只读挂载的本地文件加载，不把授权码发给前端
import os
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage

from dotenv import dotenv_values

from app.core.exception import BusinessException


@dataclass(frozen=True)
class MailSettings:
    # 所有者邮箱必须显式指定，与发件邮箱相互独立
    address: str
    secret: str = field(repr=False)
    owner: str

    @property
    def ready(self) -> bool:
        return bool(self.address.endswith("@163.com") and self.secret and self.secret != "CHANGE_ME")


def settings() -> MailSettings:
    path = os.environ.get("VL_MAIL_CONFIG", "")
    values = dotenv_values(path, interpolate=False) if path else {}

    def read(name: str) -> str:
        return (os.environ.get(name) or values.get(name) or "").strip()

    return MailSettings(read("VL_MAIL_ADDRESS").lower(), read("VL_MAIL_AUTH_CODE"), read("VL_OWNER_EMAIL").lower())


# 由线程池执行阻塞式 SMTP 操作，错误不携带收件地址或上游回复
def deliver(config: MailSettings, email: str, purpose: str, code: str) -> None:
    if not config.ready:
        raise BusinessException(50301, "163 邮箱发信服务尚未配置", 503)
    action = "注册账号" if purpose == "register" else "重置密码"
    message = EmailMessage()
    message["From"] = config.address
    message["To"] = email
    message["Subject"] = f"Vibe Learning · {action}验证码"
    message.set_content(
        f"你正在 Vibe Learning {action}。\n\n验证码为 {code}，10 分钟内有效。\n"
        "请勿将验证码告诉他人。如果这不是你的操作，请忽略这封邮件。"
    )
    try:
        with smtplib.SMTP_SSL("smtp.163.com", 465, timeout=8, context=ssl.create_default_context()) as smtp:
            smtp.login(config.address, config.secret)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException, ValueError, UnicodeError):
        raise BusinessException(50302, "验证码发送失败，请检查 163 邮箱配置或稍后重试", 503) from None
