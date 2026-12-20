# 日志工厂 控制台加文件双写 单文件 10MB 轮转保留 5 份
import logging
import os
from logging.handlers import RotatingFileHandler

_FORMAT = "%(asctime)s - %(levelname)s - [%(name)s] - %(message)s"  # 时间 级别 模块名 正文
LOG_DIR = os.environ.get("LOG_DIR", "logs")  # 容器里挂到外部卷便于采集


# 取 logger 同一 name 只初始化一次 重复调用直接复用
def get_logger(name: str) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger  # 已有 handler 直接返回 否则日志会重复打印
    os.makedirs(LOG_DIR, exist_ok=True)  # 目录不存在先建 否则 FileHandler 直接抛异常
    logger.setLevel(logging.INFO)  # 生产 INFO 排查时临时改 DEBUG
    formatter = logging.Formatter(_FORMAT)
    stream = logging.StreamHandler()  # 控制台输出 容器日志靠它
    stream.setFormatter(formatter)
    file_handler = RotatingFileHandler(
        os.path.join(LOG_DIR, "app.log"),
        maxBytes=10 * 1024 * 1024,  # 单文件 10MB 超了切分 太大不利于检索
        backupCount=5,  # 保留 5 份 总占用约 60MB
        encoding="utf-8",  # 不写中文乱码
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(stream)
    logger.addHandler(file_handler)
    return logger
