// 把回答里的文字渲染成 HTML 并消毒 图也在这里清理

import DOMPurify from "dompurify"
import hljs from "highlight.js/lib/common"
import MarkdownIt from "markdown-it"

// 图里的 id 只许指向自己 外部地址一律去掉
const SVG_NS = "http://www.w3.org/2000/svg"

DOMPurify.addHook("afterSanitizeAttributes", (el) => {
  if (el.tagName === "A") {
    const href = el.getAttribute("href") || ""
    if (/^https?:/i.test(href)) {
      el.setAttribute("target", "_blank")
      el.setAttribute("rel", "noopener")
    }
  }
})

DOMPurify.addHook("uponSanitizeAttribute", (node, data) => {
  if (node.namespaceURI !== SVG_NS) return
  const value = String(data.attrValue || "")
  if ((data.attrName === "href" || data.attrName === "xlink:href") && !value.startsWith("#")) {
    data.keepAttr = false
  } else if (/url\(\s*['"]?(?!#)/i.test(value)) {
    data.keepAttr = false
  }
})

const mdIt = new MarkdownIt({
  html: true,
  breaks: true,
  linkify: true,
  highlight(code, lang) {
    if (lang && hljs.getLanguage(lang)) {
      try {
        return hljs.highlight(code, { language: lang }).value
      } catch {
        // 高亮失败就用原文
      }
    }
    return ""
  }
})

// Markdown 渲染后消毒 样式表在 style.css 里
export function md(src: unknown): string {
  const text = String(src ?? "")
  try {
    return DOMPurify.sanitize(mdIt.render(text))
  } catch {
    return DOMPurify.sanitize(text)
  }
}

// 普通文字消毒 给拼好字符串用
export function safeHtml(html: string): string {
  return DOMPurify.sanitize(html)
}

// AI 画的图清理 只留 SVG 本身 去掉脚本外链与样式标签
export function cleanSvg(src: unknown): string {
  const text = String(src ?? "")
  if (!/^\s*<svg[\s>]/i.test(text)) return ""
  return DOMPurify.sanitize(text, {
    USE_PROFILES: { svg: true, svgFilters: true },
    FORBID_TAGS: ["style", "image", "foreignObject", "a", "script"]
  })
}
