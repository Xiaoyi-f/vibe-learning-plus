# 只在首次部署时生成数据库密码和验证码保护密钥，已有文件原样保留
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def initialize() -> None:
    # 创建时使用排他写入，防止覆盖现有配置
    env = ROOT / ".env"
    if not env.exists():
        with env.open("x", encoding="utf-8") as file:
            for name in ("VL_DB_ROOT_PASSWORD", "VL_DB_PASSWORD", "VL_AUTH_KEY"):
                file.write(f"{name}={secrets.token_hex(32)}\n")
        env.chmod(0o600)
    mail = ROOT / "mail.env"
    if not mail.exists():
        with mail.open("x", encoding="utf-8") as file:
            file.write((ROOT / "mail.env.example").read_text(encoding="utf-8"))
        mail.chmod(0o600)


if __name__ == "__main__":
    initialize()
