# 应用配置 只从环境变量读 不写默认密钥
import os

from dotenv import load_dotenv

# 加载 .env 已存在的环境变量优先 不会被覆盖
load_dotenv()


class Settings:
    # 服务监听 默认只绑本机 127.0.0.1 避免局域网可访问
    host: str = os.environ.get("VIBE_LEARNING_HOST", "127.0.0.1")
    port: int = int(os.environ.get("VIBE_LEARNING_PORT", "8000"))
    # 跨域白名单 带凭证跨域不许写 *
    cors_origins: list[str] = [
        o.strip()
        for o in os.environ.get(
            "CORS_ORIGINS", "http://127.0.0.1:5173,http://localhost:5173"
        ).split(",")
        if o.strip()
    ]
    # 前端构建产物目录 存在时由 FastAPI 直接发页面
    web_dist: str = os.environ.get("WEB_DIST", "../web/dist")
    # 一次提问最多来回几轮工具调用
    max_rounds: int = 12
    # 连续这么久没收到任何字就判定断线 180 秒
    idle_seconds: int = 180
    # 一份工具结果最多给模型多少字
    max_tool_text: int = 60000
    # 一个文件最多读多少字节
    max_read: int = 200000
    # 写文件单次上限 512KB 与旧版一致
    max_write: int = 512 * 1024
    # 一次请求上传请求体上限 1MB 防超大 JSON
    max_body: int = 1 << 20


settings = Settings()


# 数据目录 每次读环境变量 方便测试时换临时目录
def data_home() -> str:
    raw = os.environ.get("VIBE_LEARNING_HOME") or os.path.join(
        os.path.expanduser("~"), ".vibe-learning"
    )
    return os.path.expanduser(raw)


# 提示词目录 answer-spec.md 与 topic-spec.md 所在位置
def prompts_dir() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "prompts")
