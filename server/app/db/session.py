# 账号数据库只保存身份、会话与短时验证状态，问答文件沿用原格式
import os

from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

# 账号用随机 ID，旧项目目录只允许一个已验证的所有者绑定
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS accounts (
        id CHAR(32) PRIMARY KEY,
        email VARCHAR(254) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        workspace VARCHAR(32) NOT NULL UNIQUE,
        created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin""",
    """CREATE TABLE IF NOT EXISTS sessions (
        id CHAR(64) PRIMARY KEY,
        account_id CHAR(32) NOT NULL,
        expires_at BIGINT NOT NULL,
        INDEX (expires_at),
        FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE CASCADE
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin""",
    """CREATE TABLE IF NOT EXISTS challenges (
        id CHAR(64) PRIMARY KEY,
        proof CHAR(64) NOT NULL,
        attempts INT NOT NULL,
        expires_at BIGINT NOT NULL,
        INDEX (expires_at)
    ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS auth_limits (
        id CHAR(64) PRIMARY KEY,
        hits INT NOT NULL,
        expires_at BIGINT NOT NULL,
        INDEX (expires_at)
    ) ENGINE=InnoDB""",
)


# 每个 FastAPI 实例持有一个有界异步连接池
async def open_database() -> AsyncEngine:
    if len(os.environ.get("VL_AUTH_KEY", "")) < 32:
        raise RuntimeError("请先初始化账号服务配置")
    url = URL.create(
        "mysql+aiomysql", username="vibe_app", password=os.environ["VL_DB_PASSWORD"],
        host=os.environ.get("VL_DB_HOST", "mysql"), database="vibe_learning",
        query={"charset": "utf8mb4"},
    )
    engine = create_async_engine(
        url, pool_size=5, max_overflow=5, pool_timeout=5, pool_recycle=1800,
        pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 5},
    )
    async with engine.begin() as connection:
        for statement in SCHEMA:
            await connection.execute(text(statement))
    return engine
