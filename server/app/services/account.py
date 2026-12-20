# MySQL 账号服务，短时验证码和会话仅保存摘要
import asyncio
import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass

from pwdlib import PasswordHash
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.core.exception import BusinessException, ErrorCode
from app.schemas.account import CodeRequest, Login, Picture, Verification
from app.services import captcha, mail

SESSION_SECONDS = 7 * 86400  # 登录最长保留七天
MAIL_TTL = 600  # 邮箱验证码十分钟内有效
SEND_INTERVAL = 60  # 同一邮箱一分钟内仅发送一次
PASSWORD = PasswordHash.recommended()
MAX_HASH_JOBS = 2  # 限制同时进行的密码计算数量


@dataclass(frozen=True)
class Identity:
    # workspace 来自数据库，不接收前端指定
    id: str
    email: str
    workspace: str


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


# 服务端密钥独立于数据库，摘要绑定用途和接收方
def proof(key: str, answer: str) -> str:
    secret = os.environ["VL_AUTH_KEY"].encode()
    return hmac.new(secret, f"{key}:{answer}".encode(), hashlib.sha256).hexdigest()


def digits(length: int) -> str:
    return "".join(secrets.choice("0123456789") for _ in range(length))


# 固定窗口由数据库串行更新，计数不随请求失败回滚
async def limit(db: AsyncEngine, name: str, count: int, seconds: int) -> None:
    now = int(time.time())
    params = {"key": digest(name), "now": now, "end": now + seconds}
    async with db.begin() as conn:
        await conn.execute(text("""
            INSERT INTO auth_limits (id, hits, expires_at) VALUES (:key, 1, :end)
            ON DUPLICATE KEY UPDATE hits = IF(expires_at <= :now, 1, hits + 1),
                expires_at = IF(expires_at <= :now, :end, expires_at)
        """), params)
        hits = await conn.scalar(text("SELECT hits FROM auth_limits WHERE id=:key"), params)
    if hits > count:
        raise BusinessException(42900, "操作太频繁，请稍后再试", 429)


# 清理过期状态，无需新增定时服务
async def cleanup(db: AsyncEngine) -> None:
    async with db.begin() as conn:
        for table in ("challenges", "sessions", "auth_limits"):
            await conn.execute(
                text(f"DELETE FROM {table} WHERE expires_at <= :now LIMIT 500"),
                {"now": int(time.time())},
            )


async def issue(db: AsyncEngine, key: str, answer: str, ttl: int, tries: int) -> None:
    async with db.begin() as conn:
        await conn.execute(text("""
            INSERT INTO challenges (id, proof, attempts, expires_at)
            VALUES (:key, :proof, :tries, :end)
            ON DUPLICATE KEY UPDATE proof=:proof, attempts=:tries, expires_at=:end
        """), {"key": key, "proof": proof(key, answer), "tries": tries, "end": int(time.time()) + ttl})


# 锁住验证记录，失败计次，正确或用完次数后一次性失效
async def consume(conn: AsyncConnection, key: str, answer: str) -> bool:
    params = {"key": key}
    result = await conn.execute(
        text("SELECT proof, attempts, expires_at FROM challenges WHERE id=:key FOR UPDATE"), params
    )
    item = result.first()
    if not item:
        return False
    valid = item.expires_at > time.time() and hmac.compare_digest(item.proof, proof(key, answer))
    if valid or item.attempts <= 1 or item.expires_at <= time.time():
        await conn.execute(text("DELETE FROM challenges WHERE id=:key"), params)
    else:
        await conn.execute(text("UPDATE challenges SET attempts=attempts-1 WHERE id=:key"), params)
    return valid


async def picture(db: AsyncEngine, ip: str) -> dict[str, str]:
    await limit(db, "picture:" + ip, 40, 60)
    await cleanup(db)
    identifier = secrets.token_hex(16)
    answer = digits(4)
    await issue(db, digest("picture:" + identifier), answer, 180, 1)
    return {"id": identifier, "image": captcha.draw(answer)}


async def verify_picture(db: AsyncEngine, body: Picture) -> None:
    async with db.begin() as conn:
        valid = await consume(conn, digest("picture:" + body.captchaId), body.captcha)
    if not valid:
        raise BusinessException(40010, "图片验证码不正确或已过期，请重新填写")


# 只给验证过图片的请求发信，邮件中不透露该邮箱是否已注册
async def send_code(db: AsyncEngine, body: CodeRequest, ip: str) -> None:
    await verify_picture(db, body)
    config = mail.settings()
    if not config.ready:
        raise BusinessException(50301, "163 邮箱发信服务尚未配置", 503)
    await limit(db, "mail-ip:" + ip, 15, 3600)
    await limit(db, "mail:" + body.email, 1, SEND_INTERVAL)
    await limit(db, "daily:" + body.email, 10, 86400)
    key = digest(body.purpose + ":" + body.email)
    code = digits(6)
    await asyncio.to_thread(mail.deliver, config, body.email, body.purpose, code)
    await issue(db, key, code, MAIL_TTL, 5)


# 登录和重置密码都以服务端会话为准，不向前端返回可读的令牌
async def lookup(db: AsyncEngine, token: str) -> Identity | None:
    if not token:
        return None
    async with db.connect() as conn:
        result = await conn.execute(text("""
            SELECT a.id, a.email, a.workspace FROM sessions s JOIN accounts a ON a.id=s.account_id
            WHERE s.id=:sid AND s.expires_at > :now
        """), {"sid": digest(token), "now": int(time.time())})
        row = result.first()
        return Identity(*row) if row else None


async def revoke(db: AsyncEngine, token: str) -> None:
    if token:
        async with db.begin() as conn:
            await conn.execute(text("DELETE FROM sessions WHERE id=:sid"), {"sid": digest(token)})


class AccountService:
    # 耗时的哈希工作在有界线程任务中执行，不阻塞提问流
    def __init__(self, db: AsyncEngine) -> None:
        self.db = db
        self.slots = asyncio.Semaphore(MAX_HASH_JOBS)
        self.dummy = PASSWORD.hash(secrets.token_urlsafe(32))

    async def login(self, body: Login, ip: str, previous: str) -> tuple[Identity, str]:
        await verify_picture(self.db, body)
        await limit(self.db, "login-ip:" + ip, 40, 600)
        await limit(self.db, "login:" + body.email, 10, 600)
        async with self.db.connect() as conn:
            result = await conn.execute(text("""
                SELECT id, email, workspace, password_hash FROM accounts WHERE email=:email
            """), {"email": body.email})
            row = result.first()
        async with self.slots:
            valid = await asyncio.to_thread(
                PASSWORD.verify, body.password.get_secret_value(), row.password_hash if row else self.dummy
            )
        if not valid or not row:
            raise BusinessException(40102, "邮箱或密码不正确", 401)
        token = secrets.token_urlsafe(32)
        async with self.db.begin() as conn:
            # 计算期间密码若被重置，不允许用旧密码创建新会话
            current = await conn.scalar(
                text("SELECT password_hash FROM accounts WHERE id=:id FOR UPDATE"), {"id": row.id}
            )
            if current != row.password_hash:
                raise BusinessException(40102, "请使用新密码登录", 401)
            if previous:
                await conn.execute(text("DELETE FROM sessions WHERE id=:sid"), {"sid": digest(previous)})
            await conn.execute(text("""
                INSERT INTO sessions (id, account_id, expires_at) VALUES (:sid, :uid, :expires)
            """), {"sid": digest(token), "uid": row.id, "expires": int(time.time()) + SESSION_SECONDS})
        return Identity(row.id, row.email, row.workspace), token

    async def verify(self, body: Verification, purpose: str, ip: str) -> None:
        await limit(self.db, "verify:" + ip, 40, 600)
        key = digest(purpose + ":" + body.email)
        # 先提交失败次数，成功时同一张验证码不会被并发使用
        async with self.db.begin() as conn:
            valid = await consume(conn, key, body.code)
        if not valid:
            raise BusinessException(40011, "邮箱验证码不正确或已过期")
        async with self.slots:
            encoded = await asyncio.to_thread(PASSWORD.hash, body.password.get_secret_value())
        if purpose == "register":
            await self.register(body.email, encoded)
        else:
            await self.reset(body.email, encoded)

    async def register(self, email: str, encoded: str) -> None:
        identifier = secrets.token_hex(16)
        workspace = "legacy" if email == mail.settings().owner else identifier
        try:
            async with self.db.begin() as conn:
                await conn.execute(text("""
                    INSERT INTO accounts (id, email, password_hash, workspace)
                    VALUES (:id, :email, :encoded, :workspace)
                """), {"id": identifier, "email": email, "encoded": encoded, "workspace": workspace})
        except IntegrityError:
            raise BusinessException(ErrorCode.CONFLICT, "邮箱或原项目已绑定，请登录或找回密码", 409) from None

    async def reset(self, email: str, encoded: str) -> None:
        # 修改密码和撤销该账号全部登录同时提交
        async with self.db.begin() as conn:
            identifier = await conn.scalar(
                text("SELECT id FROM accounts WHERE email=:email FOR UPDATE"), {"email": email}
            )
            if not identifier:
                raise BusinessException(ErrorCode.NOT_FOUND, "该邮箱尚未注册", 404)
            await conn.execute(
                text("UPDATE accounts SET password_hash=:encoded WHERE id=:id"), {"encoded": encoded, "id": identifier}
            )
            await conn.execute(text("DELETE FROM sessions WHERE account_id=:id"), {"id": identifier})
