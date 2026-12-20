# 正在跑的 AI 任务登记 删项目时一起停掉 防止删了还在写 files
import asyncio

_TASKS: dict[str, set[asyncio.Task]] = {}


# 登记一个属于某个目录的异步任务
def register(key: str, task: asyncio.Task) -> None:
    _TASKS.setdefault(key, set()).add(task)


# 任务结束时注销 空集合顺手删掉
def unregister(key: str, task: asyncio.Task) -> None:
    bucket = _TASKS.get(key)
    if not bucket:
        return
    bucket.discard(task)
    if not bucket:
        _TASKS.pop(key, None)


# 这个目录下有没有还在跑的任务 补跑开题前先看这个 免得同一个项目起两遍
def running(key: str) -> bool:
    return any(not task.done() for task in _TASKS.get(key, set()))


# 停掉某个目录下所有正在跑的任务
def cancel_all(key: str) -> None:
    for task in list(_TASKS.get(key, set())):
        task.cancel()
    _TASKS.pop(key, None)
