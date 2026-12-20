# 账号回归用例，数据和邮件均与真实环境隔离
import os
import secrets
from collections.abc import Iterator
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.exception import BusinessException
from app.main import app
from app.services import account, mail, storage

BASE = "http://127.0.0.1:8000"
AUTH = "/api/auth"


# 业务路由必须在进入文件和模型服务之前验证登录
def test_anonymous_requests(home: str) -> None:
    browser = TestClient(app, base_url=BASE)
    assert browser.get("/api/health").json()["code"] == 0
    assert browser.get(AUTH + "/session").json()["data"]["id"] == ""
    for path in ("home", "spec", "topic/demo", "topic/demo/docs", "topic/demo/file?name=a",
                 "topic/demo/media/a.jpg", "topic/demo/video", "topic/demo/rev"):
        response = browser.get("/api/" + path)
        assert response.status_code == 401
        assert response.json()["code"] == 40100
    assert browser.post("/api/topic/new", json={"q": "测试"}).status_code == 401
    assert browser.post("/api/topic/demo/ask", json={"turns": []}).status_code == 401
    assert browser.delete("/api/topic/demo").status_code == 401
    assert browser.post(AUTH + "/logout", headers={"Origin": "https://other.example"}).status_code == 403


# 只在专用的临时 MySQL 容器启用，测试环境以固定图形输入和内存信箱代替真实投递
@pytest.fixture()
def browser(home: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    if os.getenv("VL_TEST_MYSQL") != "1" or os.getenv("VL_DB_HOST") != "127.0.0.1":
        pytest.skip("需要临时 MySQL 实例")
    monkeypatch.setattr(account, "digits", lambda length: "3825" if length == 4 else "807315")
    monkeypatch.setenv("VL_MAIL_ADDRESS", "sender@163.com")
    monkeypatch.setenv("VL_MAIL_AUTH_CODE", secrets.token_hex(16))
    monkeypatch.setenv("VL_OWNER_EMAIL", "owner@example.org")
    monkeypatch.setenv("VL_MAIL_CONFIG", "")
    monkeypatch.setattr(mail, "deliver", lambda *args: None)
    with TestClient(app, base_url=BASE) as client:
        yield client


def challenge(client: TestClient) -> dict[str, str]:
    image = client.get(AUTH + "/captcha")
    assert "no-store" in image.headers["cache-control"]
    value = image.json()["data"]
    assert set(value) == {"id", "image"} and value["image"].startswith("data:image/svg+xml")
    return {"captchaId": value["id"], "captcha": "3825"}


def send(client: TestClient, email: str, purpose: str) -> None:
    response = client.post(AUTH + "/code", json={**challenge(client), "email": email, "purpose": purpose})
    assert response.status_code == 200
    assert response.json()["data"] == {"retryAfter": 60}


def register(client: TestClient, email: str, password: str) -> None:
    send(client, email, "register")
    response = client.post(AUTH + "/register", json={"email": email, "code": "807315", "password": password})
    assert response.json()["code"] == 0


def login(client: TestClient, email: str, password: str) -> dict:
    response = client.post(AUTH + "/login", json={**challenge(client), "email": email, "password": password})
    assert response.status_code == 200
    assert "HttpOnly" in response.headers["set-cookie"] and "SameSite=strict" in response.headers["set-cookie"]
    return response.json()["data"]


def test_verify_and_reset(browser: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    email = "learner@example.org"
    password = secrets.token_urlsafe(24)
    sent = []
    monkeypatch.setattr(mail, "deliver", lambda _config, address, purpose, code: sent.append((address, purpose, code)))
    send(browser, email, "register")
    assert sent == [(email, "register", "807315")]
    data = {"email": email, "code": "807315", "password": password}
    assert browser.post(AUTH + "/reset", json=data).status_code == 400
    assert browser.post(AUTH + "/register", json={**data, "code": "888888"}).status_code == 400
    assert browser.post(AUTH + "/register", json=data).status_code == 200
    assert browser.post(AUTH + "/register", json=data).status_code == 400
    assert browser.post(AUTH + "/code", json={**challenge(browser), "email": email, "purpose": "reset"}).status_code == 429
    user = login(browser, email.upper(), password)
    assert user["email"] == email
    assert browser.get(AUTH + "/session").json()["data"] == user
    assert browser.get("/api/home").status_code == 200
    # 只调整测试的冷却时间，重置后必须清除同一账号的全部会话
    original = account.limit

    async def skip_cooldown(db: AsyncEngine, name: str, count: int, seconds: int) -> None:
        if not name.startswith("mail:"):
            await original(db, name, count, seconds)

    monkeypatch.setattr(account, "limit", skip_cooldown)
    send(browser, email, "reset")
    new_password = secrets.token_urlsafe(24)
    assert browser.post(AUTH + "/reset", json={**data, "password": new_password}).status_code == 200
    assert browser.get("/api/home").status_code == 401
    assert browser.post(AUTH + "/login", json={**challenge(browser), "email": email, "password": password}).status_code == 401
    assert login(browser, email, new_password) == user
    assert browser.post(AUTH + "/logout").status_code == 200
    assert browser.get("/api/home").status_code == 401


def test_workspace_selection(browser: TestClient, home: str) -> None:
    storage.write_json(str(Path(home) / "past" / "topic.json"), {"title": "已有项目", "brief": "完整"})
    password = secrets.token_urlsafe(24)
    guest = "other@example.org"
    owner = "owner@example.org"
    register(browser, guest, password)
    user = login(browser, guest, password)
    assert not browser.get("/api/home").json()["data"]["topics"]
    assert browser.get("/api/topic/past").status_code == 404
    storage.write_json(str(Path(home) / "_accounts" / user["id"] / "private" / "topic.json"),
                       {"title": "新项目", "brief": "完整"})
    assert browser.get("/api/topic/private").status_code == 200
    browser.post(AUTH + "/logout")
    register(browser, owner, password)
    login(browser, owner, password)
    assert browser.get("/api/topic/private").status_code == 404
    assert browser.get("/api/home").json()["data"]["topics"][0]["title"] == "已有项目"
    assert browser.get("/api/topic/past").status_code == 200


def test_picture_and_sender(browser: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    body = {**challenge(browser), "email": "new@example.org", "purpose": "register"}
    assert browser.post(AUTH + "/code", json={**body, "captcha": "1234"}).status_code == 400
    assert browser.post(AUTH + "/code", json=body).status_code == 400
    monkeypatch.delenv("VL_MAIL_AUTH_CODE")
    assert not browser.get(AUTH + "/session").json()["data"]["mailReady"]
    assert browser.post(AUTH + "/code", json={**body, **challenge(browser)}).status_code == 503


# 直接检查 163 的连接、登录及邮件正文，全程不发出真实邮件
def test_smtp_settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    secret = secrets.token_hex(12)
    path = tmp_path / "mail.env"
    for key in ("VL_MAIL_ADDRESS", "VL_MAIL_AUTH_CODE", "VL_OWNER_EMAIL"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("VL_MAIL_CONFIG", str(path))
    path.write_text("VL_MAIL_ADDRESS=example@163.com\n", encoding="utf-8")
    assert not mail.settings().ready
    path.write_text(
        f"VL_MAIL_ADDRESS=Example@163.com\nVL_MAIL_AUTH_CODE={secret}\nVL_OWNER_EMAIL=Owner@Example.org\n",
        encoding="utf-8",
    )
    config = mail.settings()
    assert config.ready and config.owner == "owner@example.org" and secret not in repr(config)
    with patch.object(mail.smtplib, "SMTP_SSL") as transport:
        smtp = transport.return_value.__enter__.return_value
        mail.deliver(config, "test@example.org", "register", "312857")
        assert transport.call_args.args == ("smtp.163.com", 465)
        assert transport.call_args.kwargs["context"].check_hostname
        smtp.login.assert_called_once_with("example@163.com", secret)
        message = smtp.send_message.call_args.args[0]
        assert message["From"] == config.address and message["To"] == "test@example.org"
        assert "注册" in message["Subject"] and "312857" in message.get_content()
        assert secret not in str(message)
        smtp.login.side_effect = mail.smtplib.SMTPException(secret)
        with pytest.raises(BusinessException) as exc:
            mail.deliver(config, "test@example.org", "reset", "785621")
        assert exc.value.http_status == 503 and secret not in exc.value.message


# 校验失败时返回可读中文，不回显输入
def test_auth_validation(home: str) -> None:
    browser = TestClient(app, base_url=BASE)
    result = browser.post(AUTH + "/register", json={"email": "wrong", "password": "short", "code": "1"})
    assert result.status_code == 400
    assert result.json()["message"] == "请填写有效的邮箱地址"
