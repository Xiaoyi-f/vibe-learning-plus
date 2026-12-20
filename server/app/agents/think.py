# 思考过程过滤器 流里把 <think 开 到结束标记之间的字分出来 正文与思考各走各的路
THINK_OPEN = "<think"
THINK_END = ["<｜end▁of▁thinking｜>", "</think>"]
KEEP_TAIL = 24  # 结束标记最长 24 字符 先留着尾巴拼完整再判断


# 尾部有多长正好是 tag 的前缀 留住半个标签别切碎
def partial_prefix(text: str, tag: str) -> int:
    limit = min(len(text), len(tag) - 1)
    for n in range(limit, 0, -1):
        if tag.startswith(text[-n:]):
            return n
    return 0


# 找最早的结束标记 返回位置与长度
def find_end(text: str) -> tuple[int, int] | None:
    best: tuple[int, int] | None = None
    for tag in THINK_END:
        index = text.find(tag)
        if index >= 0 and (best is None or index < best[0]):
            best = (index, len(tag))
    return best


# 开始标签可能带属性 找到第一个 > 为止 超长或碰换行就不当属性
def skip_open_tag(text: str) -> int:
    end = text.find(">")
    if 0 <= end <= 40 and "\n" not in text[:end]:
        return end + 1
    return 0


class ThinkFilter:
    # 状态机 正文原样吐出 进了思考就攒着当思考交给页面
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled
        self.in_think = False
        self.buf = ""

    # 收一段增量 返回 (正文, 思考)
    def push(self, chunk: str) -> tuple[str, str]:
        if not self.enabled:
            return chunk, ""
        self.buf += chunk
        answer = ""
        thought = ""
        while True:
            if not self.in_think:
                index = self.buf.find(THINK_OPEN)
                if index < 0:
                    keep = min(partial_prefix(self.buf, THINK_OPEN), len(self.buf))
                    answer += self.buf[: len(self.buf) - keep]
                    self.buf = self.buf[len(self.buf) - keep :]
                    break
                answer += self.buf[:index]
                self.buf = self.buf[index + len(THINK_OPEN) :]
                self.in_think = True
            else:
                if self.buf.startswith(">") and not thought:
                    self.buf = self.buf[skip_open_tag(self.buf) :]
                end = find_end(self.buf)
                if not end:
                    keep = min(max(partial_prefix(self.buf, tag) for tag in THINK_END), len(self.buf))
                    thought += self.buf[: len(self.buf) - keep]
                    self.buf = self.buf[len(self.buf) - keep :]
                    break
                thought += self.buf[: end[0]]
                self.buf = self.buf[end[0] + end[1] :]
                self.in_think = False
        return answer, thought

    # 收尾 还在思考里的算思考 正文尾巴留着
    def end(self) -> tuple[str, str]:
        rest = self.buf
        self.buf = ""
        if self.in_think:
            self.in_think = False
            return "", rest
        return rest, ""
