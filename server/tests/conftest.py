# 单测夹具 每个用例独立的临时数据目录 不碰学习者真实数据
import os
import tempfile

import pytest

# 日志目录放到系统临时目录 导入 log 模块前定死 避免写进仓库
os.environ.setdefault("LOG_DIR", os.path.join(tempfile.gettempdir(), "vl-test-logs"))


# 临时数据目录 用环境变量切过去 storage 每次调用现读
@pytest.fixture()
def home(tmp_path, monkeypatch):
    target = tmp_path / "data"
    monkeypatch.setenv("VIBE_LEARNING_HOME", str(target))
    return str(target)


# FastAPI 测试客户端 来源设为同源避免被来源校验拦
@pytest.fixture()
def client(home):
    from fastapi.testclient import TestClient

    from app.api.account import require_user
    from app.main import app

    # 原有业务用例在临时目录模拟已登录用户，真实鉴权由独立用例验证
    app.dependency_overrides[require_user] = lambda: None
    try:
        yield TestClient(app, base_url="http://127.0.0.1:8000")
    finally:
        app.dependency_overrides.pop(require_user, None)
