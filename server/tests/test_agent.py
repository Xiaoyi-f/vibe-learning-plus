# Agent 侧单测 建图 工具注册 思考过滤 错误解析 开题 JSON 提取
from app.agents.graph import build_graph, status_line
from app.agents.think import ThinkFilter
from app.services.ask_service import flatten, sse
from app.services.llm_config import AiConfig, ai_config, openai_base_url
from app.services.topic_prep import parse_object


# 配了 baseUrl 与 model 才返回配置 环境变量优先
def test_ai_config(monkeypatch):
    monkeypatch.delenv("VIBE_LEARNING_BASE_URL", raising=False)
    monkeypatch.delenv("VIBE_LEARNING_API_KEY", raising=False)
    monkeypatch.delenv("VIBE_LEARNING_MODEL", raising=False)
    assert ai_config({}) is None
    cfg = ai_config(
        {"ai": {"base_url": "https://x.test", "modelName": "m1", "temperature": 0.2}, "readAnywhere": True}
    )
    assert cfg is not None and cfg.model == "m1" and cfg.read_anywhere is True
    assert cfg.temperature == 0.2 and cfg.tools is True and cfg.strip_think is True
    assert cfg.thinking is False  # 默认不让模型长篇推理
    monkeypatch.setenv("VIBE_LEARNING_MODEL", "env-model")
    assert ai_config({"ai": {"baseUrl": "https://x.test", "model": "m1"}}).model == "env-model"
    # settings 里写 thinking 才放开 环境变量优先
    monkeypatch.delenv("VIBE_LEARNING_THINKING", raising=False)
    assert ai_config({"ai": {"baseUrl": "https://x.test", "model": "m1", "thinking": True}}).thinking is True
    assert ai_config({"ai": {"baseUrl": "https://x.test", "model": "m1", "thinking": "off"}}).thinking is False
    monkeypatch.setenv("VIBE_LEARNING_THINKING", "0")
    assert ai_config({"ai": {"baseUrl": "https://x.test", "model": "m1", "thinking": True}}).thinking is False


# 接口地址归一 没有版本号补 /v1 有就不重复加
def test_openai_base_url():
    assert openai_base_url("https://api.x.test") == "https://api.x.test/v1"
    assert openai_base_url("https://api.x.test/v1/") == "https://api.x.test/v1"
    assert openai_base_url("https://api.x.test/v1/chat/completions") == "https://api.x.test/v1"


# 思考过程过滤 正文与思考分开给 没闭开的整段算思考 关掉过滤器原样返回
def test_think_filter():
    opened = ThinkFilter(True)
    # 标签被流切断时半截标签留缓冲 前半句正常吐出
    assert opened.push("先想<thi") == ("先想", "")
    # 进了思考 标签后面的字当思考流出来
    assert opened.push("nk>内心戏") == ("", "内心戏")
    # 结束标签之后又是正文 前面的思考接着给
    assert opened.push("后面</think>答案是 42") == ("答案是 42", "后面")
    assert opened.end() == ("", "")
    # 结束标签一直没出现 尾巴长于 KEEP_TAIL 时先给大部分 收尾再给剩下的
    never = ThinkFilter(True)
    words = "很长的内心独白" * 5
    answer, thought = never.push("开头<think" + words)
    assert answer == "开头"
    rest_answer, rest_thought = never.end()
    assert rest_answer == "" and thought + rest_thought == words
    # 正文里没标签时原样输出 关掉过滤器也原样输出
    plain = ThinkFilter(True)
    assert plain.push("直接回答") == ("直接回答", "")
    assert ThinkFilter(False).push("原始") == ("原始", "")


# 流式增量里的思考字段不丢 转成带 thought 的消息块
def test_raw_thought_kept():
    from langchain_core.messages import AIMessageChunk

    from app.agents.graph import ThinkChatOpenAI, thought_of

    model = ThinkChatOpenAI(model="demo", api_key="EMPTY", base_url="http://127.0.0.1:9/v1")
    chunk = {"choices": [{"delta": {"reasoning_content": "先想一步", "content": None}}]}
    gen = model._convert_chunk_to_generation_chunk(chunk, AIMessageChunk, None)
    assert gen is not None and thought_of(gen.message) == "先想一步"
    # 正文与思考分得开 正文照常留在 content 里
    edge = {"choices": [{"delta": {"reasoning_content": "想", "content": "答"}}]}
    gen = model._convert_chunk_to_generation_chunk(edge, AIMessageChunk, None)
    assert thought_of(gen.message) == "想" and gen.message.content == "答"
    # 没有思考字段的增量不受影响
    plain = model._convert_chunk_to_generation_chunk(
        {"choices": [{"delta": {"content": "字"}}]}, AIMessageChunk, None
    )
    assert thought_of(plain.message) == "" and plain.message.content == "字"


# 状态行 按工具名给页面一句在干什么
def test_status_line():
    assert status_line("read_file", {"path": "/a/b/app.py"}) == "在读 app.py"
    assert status_line("web_search", {"query": "复利"}) == "在网上搜「复利」"
    assert status_line("web_fetch", {"url": "https://example.com/a"}) == "在看网页 example.com"
    assert status_line("unknown", {}) == "在查资料"


# 多轮对话拼材料 单条原样 多条带之前对话
def test_flatten_and_sse():
    assert flatten([{"role": "user", "content": "一句话"}]) == "一句话"
    joined = flatten(
        [
            {"role": "user", "content": "开头"},
            {"role": "assistant", "content": "上一答"},
            {"role": "user", "content": "现在"},
        ]
    )
    assert "【之前的对话】" in joined and "导师（你）：上一答" in joined
    assert joined.endswith("【学习者现在说】\n现在")
    assert sse({"delta": "字"}).startswith("data: ") and sse({"delta": "字"}).endswith("\n\n")


# 从混杂文字里取第一个完整 JSON 对象
def test_parse_object():
    assert parse_object('前言 {"title": "标题", "starters": ["a"]} 后话')["title"] == "标题"
    assert parse_object("没有对象") is None
    assert parse_object('{"bad": }') is None


# 图能编译 learn 模式绑定六个工具 tools 关掉就不绑
def test_build_graph_compiles():
    cfg = AiConfig(
        base_url="http://127.0.0.1:9/v1",
        api_key="",
        model="demo",
        tools=True,
        timeout_ms=10000,
        temperature=None,
        max_tokens=0,
        strip_think=True,
        read_anywhere=False,
    )

    async def emit(_event):
        return None

    graph, used = build_graph(cfg, ".", "learn", emit)
    assert used is True and hasattr(graph, "ainvoke")
    cfg_off = AiConfig(**{**cfg.__dict__, "tools": False})
    _, used_off = build_graph(cfg_off, ".", "learn", emit)
    assert used_off is False


# 建模型默认带关思考的请求体 thinking 打开就不带
def test_build_llm_think_off():
    from app.agents.graph import THINK_OFF_VARIANTS, build_llm, think_off_body, think_off_next

    cfg = AiConfig(
        base_url="http://127.0.0.1:9/v1",
        api_key="",
        model="think-off-case",
        tools=False,
        timeout_ms=10000,
        temperature=0.3,
        max_tokens=0,
        strip_think=True,
        read_anywhere=False,
    )
    model = build_llm(cfg)
    assert model.extra_body == THINK_OFF_VARIANTS[0]
    # 设置里 thinking 为真 请求体里不带任何关思考的字段
    assert build_llm(AiConfig(**{**cfg.__dict__, "thinking": True})).extra_body is None
    # 上游连拒 写法按顺序往下退 退完就不带
    assert think_off_body(cfg) == THINK_OFF_VARIANTS[0]
    assert think_off_next(cfg) is True and think_off_body(cfg) == THINK_OFF_VARIANTS[1]
    assert think_off_next(cfg) is True and think_off_body(cfg) == THINK_OFF_VARIANTS[2]
    assert think_off_next(cfg) is False and think_off_body(cfg) == {}


# 上游不认关思考字段回 400 换一种写法重来 页面收到完整回答
def test_agent_retry_without_think(monkeypatch):
    import asyncio

    import httpx
    from langchain_core.messages import AIMessageChunk
    from openai import BadRequestError

    from app.agents import graph as graph_mod

    def bad_request() -> BadRequestError:
        request = httpx.Request("POST", "http://127.0.0.1:9/v1/chat/completions")
        return BadRequestError("unknown field thinking", response=httpx.Response(400, request=request), body=None)

    calls = {"n": 0}

    class FakeLLM:
        def __init__(self, fail: bool):
            self.fail = fail

        def bind_tools(self, _tools):
            return self

        async def astream(self, _messages):
            if self.fail:
                raise bad_request()
            yield AIMessageChunk(content='{"t":"text","md":"好"}')

    def fake_build(_cfg, think_off=None):
        calls["n"] += 1
        return FakeLLM(fail=calls["n"] == 1)

    monkeypatch.setattr(graph_mod, "build_llm", fake_build)
    cfg = AiConfig(
        base_url="http://127.0.0.1:9/v1",
        api_key="",
        model="retry-case",
        tools=False,
        timeout_ms=10000,
        temperature=None,
        max_tokens=0,
        strip_think=True,
        read_anywhere=False,
    )

    async def collect():
        events = []

        async def emit(event):
            events.append(event)

        graph, _ = build_graph(cfg, ".", "none", emit)
        result = await graph.ainvoke(graph_mod.initial_state("问一句"))
        return result, events

    result, events = asyncio.run(collect())
    assert calls["n"] == 2, "第一次 400 后应换写法重来一次"
    assert result["answer"] == '{"t":"text","md":"好"}'
    assert any(e.get("delta") == '{"t":"text","md":"好"}' for e in events)
    graph_mod._think_variant.pop(graph_mod._think_key(cfg), None)


# 开题分两路并行：标题那路先写进 topic.json，底稿那路第一次失败自己重来，错误一个都不写
def test_prepare_two_parts_parallel(home, monkeypatch):
    import asyncio
    import json
    import os

    from app.services import storage, topic_prep

    monkeypatch.setattr(topic_prep, "RETRY_MIN", 0.01)
    monkeypatch.setattr(topic_prep, "RETRY_MAX", 0.02)
    storage.write_json(
        os.path.join(home, "settings.json"),
        {"ai": {"baseUrl": "http://127.0.0.1:9/v1", "model": "m-test"}},
    )
    slug = storage.new_topic("为什么天空是蓝的")
    dir_path = os.path.join(home, slug)
    topic_path = os.path.join(dir_path, "topic.json")
    seen = {"meta": 0, "brief": 0, "title_first": False}

    async def fake(cfg, cwd, mode, prompt):
        if "【这一次只写底稿】" in prompt:
            seen["brief"] += 1
            for _ in range(200):
                topic = storage.read_json(topic_path) or {}
                if topic.get("title") == "天空为什么是蓝的":
                    seen["title_first"] = True
                    break
                await asyncio.sleep(0.01)
            if seen["brief"] == 1:
                return {"error": "network", "message": "timed out", "text": ""}
            return {"text": json.dumps({"brief": "瑞利散射：短波蓝光被大气分子散得更多。"}, ensure_ascii=False)}
        seen["meta"] += 1
        return {
            "text": json.dumps(
                {
                    "title": "天空为什么是蓝的",
                    "scope": "弄懂瑞利散射",
                    "sources": [{"url": "https://en.wikipedia.org/wiki/Rayleigh_scattering", "note": "散射"}],
                    "starters": ["为什么不是紫色", "日落为什么红"],
                },
                ensure_ascii=False,
            )
        }

    monkeypatch.setattr(topic_prep, "run_agent", fake)
    asyncio.run(topic_prep.prepare_topic(dir_path, slug, "为什么天空是蓝的"))
    topic = storage.read_json(topic_path)
    assert seen["title_first"] is True, "标题该在底稿写完前就落盘"
    assert seen["meta"] == 1 and seen["brief"] == 2, "底稿第一次失败要自己重来 标题那路不重复问"
    assert topic["title"] == "天空为什么是蓝的" and topic["starters"] == ["为什么不是紫色", "日落为什么红"]
    assert topic["brief"].startswith("瑞利散射") and len(topic["sources"]) == 1
    assert "preparing" not in topic and "prepareError" not in topic


# 重启或首页取数据时补跑：没写完的开题接着跑 老错误清掉 课程里那种不碰
def test_resume_all_heals(home, monkeypatch):
    import asyncio
    import json
    import os

    from app.services import storage, topic_prep

    monkeypatch.setattr(topic_prep, "RETRY_MIN", 0.01)
    monkeypatch.setattr(topic_prep, "RETRY_MAX", 0.02)
    storage.write_json(
        os.path.join(home, "settings.json"),
        {"ai": {"baseUrl": "http://127.0.0.1:9/v1", "model": "m-test"}},
    )
    stuck = storage.new_topic("停在一半的项目")
    broke = storage.new_topic("上次没写成的项目")
    course = storage.new_topic("课程里的一集")

    def patch_topic(slug: str, **fields: object) -> None:
        path = os.path.join(home, slug, "topic.json")
        topic = storage.read_json(path)
        topic.update(fields)
        storage.write_json(path, topic)

    patch_topic(broke, preparing=None, prepareError="upstream_error timeout")
    patch_topic(course, preparing=None, course={"name": "某一集", "no": 1, "total": 3})

    async def fake(cfg, cwd, mode, prompt):
        if "【这一次只写底稿】" in prompt:
            return {"text": json.dumps({"brief": "这是底稿。"}, ensure_ascii=False)}
        return {"text": json.dumps({"title": "补跑好的标题"}, ensure_ascii=False)}

    monkeypatch.setattr(topic_prep, "run_agent", fake)

    async def run():
        started = topic_prep.resume_all()
        assert topic_prep.resume_all() == 0, "已经在跑的不能再起一遍"
        await asyncio.sleep(0.15)
        return started

    assert asyncio.run(run()) == 2
    for slug in (stuck, broke):
        topic = storage.read_json(os.path.join(home, slug, "topic.json"))
        assert topic["brief"] == "这是底稿。" and "preparing" not in topic and "prepareError" not in topic
    kept = storage.read_json(os.path.join(home, course, "topic.json"))
    assert not kept.get("brief") and not kept.get("preparing")
