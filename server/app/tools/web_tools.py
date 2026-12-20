# 联网工具 网页取正文与搜索 用 requests + 正则解析 只对幂等 GET 重试
import html as html_lib
import re

import requests

UA_HTML = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124 Safari/537.36"
)
UA_FETCH = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) VibeLearning"
FETCH_TIMEOUT = 20  # 单个网页最长等 20 秒
SEARCH_TIMEOUT = 15  # 搜索接口最长等 15 秒
MAX_PAGE_TEXT = 20000  # 网页正文最多给模型 2 万字


# 去标签取纯文本 保留段落换行
def strip_tags(value: str) -> str:
    text = re.sub(r"<script[\s\S]*?</script>", " ", str(value or ""), flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    return re.sub(r"<[^>]+>", " ", text)


# 解码 HTML 实体
def decode_ent(value: str) -> str:
    return html_lib.unescape(str(value or "")).replace("\xa0", " ")


# 网页转可读正文
def html_to_text(raw_html: str) -> str:
    text = str(raw_html or "")
    text = re.sub(r"<script[\s\S]*?</script>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</(p|div|li|h[1-6]|tr|br)>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = decode_ent(text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


# 解析搜索结果页 DDG 优先 Bing 兜底
def parse_search(raw_html: str) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []

    def add(url: str, title: str, snippet: str) -> None:
        clean_title = re.sub(r"\s+", " ", decode_ent(strip_tags(title))).strip()
        if not clean_title or not url:
            return
        if re.search(r"^https?://(www\.)?(bing|duckduckgo|r\.bing)\.", url, re.IGNORECASE):
            return
        out.append(
            {
                "url": decode_ent(url),
                "title": clean_title[:160],
                "snippet": re.sub(r"\s+", " ", decode_ent(strip_tags(snippet))).strip()[:300],
            }
        )

    re_ddg = re.compile(
        r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>([\s\S]*?)</a>',
        re.IGNORECASE,
    )
    found = []
    for match in re_ddg.finditer(raw_html):
        url = decode_ent(match.group(1))
        uddg = re.search(r"[?&]uddg=([^&]+)", url)
        if uddg:
            url = requests.utils.unquote(uddg.group(1))
        found.append({"url": url, "title": match.group(2), "at": match.start()})
    if found:
        for item in found[:12]:
            seg = raw_html[item["at"] : item["at"] + 1800]
            sm = re.search(
                r'class="[^"]*result__snippet[^"]*"[^>]*>([\s\S]*?)</(?:a|div)>',
                seg,
                re.IGNORECASE,
            )
            add(item["url"], item["title"], sm.group(1) if sm else "")
        return out
    re_bing = re.compile(
        r'<li class="b_algo"[\s\S]*?<h2[^>]*>\s*<a[^>]*href="([^"]+)"[^>]*>([\s\S]*?)</a>'
        r'[\s\S]*?(?:<p[^>]*>([\s\S]*?)</p>)?',
        re.IGNORECASE,
    )
    for match in re_bing.finditer(raw_html):
        if len(out) >= 12:
            break
        add(decode_ent(match.group(1)), match.group(2), match.group(3) or "")
    return out


# 调搜索页 DuckDuckGo 先 不行换 Bing 返回八条结果
def web_search(query: str | None) -> str:
    keyword = str(query or "").strip()
    if not keyword:
        return "（搜什么？）"
    encoded = requests.utils.quote(keyword)
    urls = [
        f"https://html.duckduckgo.com/html/?q={encoded}",
        f"https://www.bing.com/search?q={encoded}&setlang=zh-CN",
    ]
    last = ""
    for url in urls:
        try:
            resp = requests.get(url, headers={"User-Agent": UA_HTML}, timeout=SEARCH_TIMEOUT)
            if not resp.ok:
                last = f"HTTP {resp.status_code}"
                continue
            rows = parse_search(resp.text)
            if rows:
                return "\n".join(
                    f"{i + 1}. {row['title']}\n   {row['url']}\n   {row['snippet']}"
                    for i, row in enumerate(rows[:8])
                )
            last = "没有结果"
        except requests.RequestException as exc:
            last = str(exc)
    return f"（这次没搜成：{last}。可以换个问法，或者直接用 web_fetch 打开你记得的网址）"


# 打开一个网页 取纯文本 只支持 http 与 https
def web_fetch(url: str | None) -> str:
    target = str(url or "").strip()
    if not re.match(r"^https?://", target, re.IGNORECASE):
        return "（网址不对：只支持 http 和 https）"
    try:
        resp = requests.get(target, headers={"User-Agent": UA_FETCH}, timeout=FETCH_TIMEOUT)
        resp.encoding = resp.apparent_encoding or resp.encoding
        return html_to_text(resp.text)[:MAX_PAGE_TEXT] or "（这个页面没有可读的文字）"
    except requests.RequestException as exc:
        return f"（网页打不开：{str(exc)[:200]}）"
