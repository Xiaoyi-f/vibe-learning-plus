# 接口单测 统一返回体 成功码 0 参数错误 404 来源校验 提问缺模型的事件
import asyncio


# 统一返回体 code 0 与首页结构
def test_health_and_home(client):
    body = client.get("/api/health").json()
    assert body["code"] == 0 and body["data"]["status"] == "ok"
    home = client.get("/api/home").json()
    assert home["code"] == 0
    assert set(home["data"].keys()) == {"topics", "models", "page"}


# 开项目 写问答 取版本 资料列表 一条链路
def test_topic_flow(client, home, monkeypatch):
    async def fake_prepare(dir_path, slug, question):
        return None

    monkeypatch.setattr("app.api.home.topic_prep.prepare_topic", fake_prepare)
    created = client.post("/api/topic/new", json={"q": "复利是什么"}).json()
    assert created["code"] == 0
    slug = created["data"]["slug"]

    topic = client.get(f"/api/topic/{slug}").json()["data"]["topic"]
    assert topic["slug"] == slug

    qa = {"id": "q1", "at": "2026-12-18T00:00:00.000Z", "q": "复利是什么", "blocks": [{"t": "text", "md": "利滚利"}]}
    assert client.put(f"/api/topic/{slug}/doc?path=qa/q1", json=qa).json()["code"] == 0
    got = client.get(f"/api/topic/{slug}/doc?path=qa/q1").json()["data"]["data"]
    assert got["q"] == "复利是什么"
    docs = client.get(f"/api/topic/{slug}/docs?col=qa").json()["data"]["docs"]
    assert len(docs) == 1
    rev = client.get(f"/api/topic/{slug}/rev").json()["data"]
    assert "qa/q1" in rev["docs"] and rev["topic"] > 0

    files = client.get(f"/api/topic/{slug}/files").json()
    assert files["code"] == 0 and files["data"]["files"] == []


# 参数错误 400 与 40002 统一返回体
def test_validation_envelope(client):
    resp = client.post("/api/topic/new", json={"q": ""})
    assert resp.status_code == 400
    body = resp.json()
    assert body["code"] == 40002 and body["data"] is None


# 不存在的项目 404 与 40400
def test_topic_not_found(client):
    resp = client.get("/api/topic/nope")
    assert resp.status_code == 404
    assert resp.json()["code"] == 40400


# 别的站点的写请求被来源校验挡下
def test_origin_guard(client):
    resp = client.post("/api/topic/new", json={"q": "x"}, headers={"Origin": "https://evil.example"})
    assert resp.status_code == 403
    assert resp.json()["code"] == 40101


# 没配模型时提问回 no_ai 事件 流媒体照常结束
def test_ask_without_model(client, home, monkeypatch):
    from app.services import storage

    slug = storage.new_topic("问题")
    body = {"turns": [{"role": "user", "content": "只回四个字"}], "tools": True}
    with client.stream("POST", f"/api/topic/{slug}/ask", json=body) as resp:
        assert resp.status_code == 200
        assert resp.headers["content-type"].startswith("text/event-stream")
        text = "".join(resp.iter_text())
    assert '"error": "no_ai"' in text


# 回答格式接口 带答案格式与页面版本
def test_spec(client):
    body = client.get("/api/spec").json()
    assert body["code"] == 0 and "回答格式" in body["data"]["spec"]


# 前端构建产物存在时 根路径发 index.html 前端路由的深链接也回同一份
def test_spa_fallback(client):
    import os

    from app.main import DIST

    if not os.path.isfile(os.path.join(DIST, "index.html")):
        return
    root = client.get("/")
    assert root.status_code == 200 and "<div id=\"app\">" in root.text
    deep = client.get("/t/demo")
    assert deep.status_code == 200 and "<div id=\"app\">" in deep.text


# 没有的接口路径回 404 与 40400 不当成前端路由
def test_unknown_api(client):
    resp = client.get("/api/nope")
    assert resp.status_code == 404


# 底稿没写好能重来 重来后回到正在准备 正在写或已有底稿就挡住
def test_prepare_again(client, home, monkeypatch):
    import os

    from app.services import storage

    async def fake_prepare(dir_path, slug, question):
        return None

    monkeypatch.setattr("app.api.topic.topic_prep.prepare_topic", fake_prepare)
    slug = storage.new_topic("复利是什么")
    storage.put_doc(
        slug,
        "qa/q1",
        {"id": "q1", "at": "2026-12-09T14:40:22.787Z", "q": "复利到底是什么", "blocks": []},
    )
    path = os.path.join(home, slug, "topic.json")
    topic = storage.read_json(path)
    topic.pop("preparing", None)
    topic["prepareError"] = "upstream_error timeout"
    storage.write_json(path, topic)

    body = client.post(f"/api/topic/{slug}/prepare").json()
    assert body["code"] == 0 and body["data"]["preparing"] is True
    again = storage.read_json(path)
    assert again["preparing"] is True and "prepareError" not in again
    again_resp = client.post(f"/api/topic/{slug}/prepare")
    assert again_resp.status_code == 409 and again_resp.json()["code"] == 40900
    nope = client.post("/api/topic/nope/prepare")
    assert nope.status_code == 404 and nope.json()["code"] == 40400

