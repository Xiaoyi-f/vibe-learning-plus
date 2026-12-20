# 模型接口配置 把 settings.json 的 ai 段与环境变量归一成一份 字段写得宽容
import os
import re
from dataclasses import dataclass


# 归一后的模型配置
@dataclass
class AiConfig:
    # 接口地址 可带或不带 /v1
    base_url: str
    # 密钥 空串表示不带鉴权头
    api_key: str
    # 模型名
    model: str
    # 是否允许工具调用
    tools: bool
    # 一次请求最长多久 毫秒 默认 10 分钟
    timeout_ms: int
    # 不写就不传
    temperature: float | None
    # 不写就不传
    max_tokens: int
    # 过滤混在正文里的思考过程 qwen3 之类
    strip_think: bool
    # 能否读整台电脑 默认只读项目与 sources
    read_anywhere: bool
    # 是否让模型自己推理 think 默认关 关了首字从几十秒降到一秒多
    thinking: bool = False


# 从多个候选里取第一个非空字符串
def _pick(*values: object) -> str:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


# 开关值归一 认布尔与常见字符串 没写返回 None
def _flag(value: object) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        text = value.strip().lower()
        if text in ("1", "true", "on", "yes", "enabled", "enable"):
            return True
        if text in ("0", "false", "off", "no", "disabled", "disable", "none"):
            return False
    return None


# 读 settings.json 的 ai 段 环境变量优先 缺 baseUrl 或 model 返回 None
def ai_config(settings: dict) -> AiConfig | None:
    raw = settings.get("ai") if isinstance(settings, dict) else None
    section = raw if isinstance(raw, dict) else {}
    env = os.environ
    base_url = _pick(
        env.get("VIBE_LEARNING_BASE_URL"),
        section.get("baseUrl"),
        section.get("base_url"),
        section.get("baseURL"),
        section.get("url"),
        section.get("endpoint"),
    )
    api_key = _pick(
        env.get("VIBE_LEARNING_API_KEY"),
        section.get("apiKey"),
        section.get("api_key"),
        section.get("key"),
        section.get("token"),
    )
    model = _pick(
        env.get("VIBE_LEARNING_MODEL"),
        section.get("model"),
        section.get("modelName"),
    )
    if not base_url or not model:
        return None
    timeout_ms = section.get("timeoutMs")
    max_tokens = section.get("maxTokens")
    temperature = section.get("temperature")
    # 思考开关 环境变量优先 默认关 想开在 settings.json 的 ai 段写 "thinking": true
    thinking = _flag(env.get("VIBE_LEARNING_THINKING"))
    if thinking is None:
        thinking = _flag(section.get("thinking"))
    return AiConfig(
        base_url=base_url,
        api_key=api_key,
        model=model,
        tools=section.get("tools") is not False,
        timeout_ms=int(timeout_ms) if isinstance(timeout_ms, (int, float)) and timeout_ms > 0 else 600000,
        temperature=float(temperature) if isinstance(temperature, (int, float)) else None,
        max_tokens=int(max_tokens) if isinstance(max_tokens, (int, float)) and max_tokens > 0 else 0,
        strip_think=section.get("stripThink") is not False,
        read_anywhere=(settings.get("readAnywhere") is True) if isinstance(settings, dict) else False,
        thinking=bool(thinking),
    )


# 拼 OpenAI 兼容接口的 base_url ChatOpenAI 自己接 /chat/completions
def openai_base_url(base_url: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    base = re.sub(r"/chat/completions$", "", base)
    if re.search(r"/v\d+[a-z0-9]*$", base, re.IGNORECASE):
        return base
    return base + "/v1"
