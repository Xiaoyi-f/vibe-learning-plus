// 通用小工具 转义 去空白 生成 id 与时间换算

// HTML 转义 拼字符串画图时用
export function esc(value: unknown): string {
  const text = value == null ? "" : String(value)
  return text.replace(/[&<>"']/g, (char) => {
    const map: Record<string, string> = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }
    return map[char] ?? char
  })
}

// 去掉换行与多余空白 一行显示
export function plain(text: unknown): string {
  return String(text ?? "").replace(/\s+/g, " ").trim()
}

// 截断到 n 个字 超出加省略号
export function short(text: unknown, n: number): string {
  const value = plain(text)
  return value.length > n ? value.slice(0, n) + "…" : value
}

// 当作数组用 不是数组给空
export function arr<T>(value: T[] | unknown): T[] {
  return Array.isArray(value) ? (value as T[]) : []
}

// 是不是能用的非空字符串
export function str(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0
}

// 短 id 毫秒时间戳加一段随机
export function newId(): string {
  return Date.now().toString(36) + Math.random().toString(36).slice(2, 6)
}

// 当前时间 ISO 字符串
export function nowIso(): string {
  return new Date().toISOString()
}

// 等一会儿 重试保存时用
export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

// 秒数转 时:分:秒
export function fmtTime(sec: number): string {
  const total = Math.max(0, Math.floor(sec))
  const hour = Math.floor(total / 3600)
  const minute = Math.floor((total % 3600) / 60)
  const second = total % 60
  return hour + ":" + String(minute).padStart(2, "0") + ":" + String(second).padStart(2, "0")
}

// 深拷贝 存盘前把响应式代理剥掉
export function cloneDeep<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T
}

// 页面颜色的 18 种取值 与样式里的 data-tag 对应
export const TAGS: [string, string][] = [
  ["red", "红"],
  ["pink", "粉"],
  ["coral", "珊瑚"],
  ["orange", "橙"],
  ["brown", "棕"],
  ["sand", "沙"],
  ["lime", "青柠"],
  ["green", "绿"],
  ["mint", "薄荷"],
  ["teal", "青"],
  ["cyan", "湖蓝"],
  ["sky", "天蓝"],
  ["indigo", "靛蓝"],
  ["violet", "紫罗兰"],
  ["purple", "紫"],
  ["magenta", "品红"],
  ["gray", "灰"],
  ["slate", "石板"]
]

// 图种类的中文名 图标题缺失时兜底
export const KINDS: Record<string, string> = {
  draw: "图",
  steps: "一步步的图",
  tree: "组成",
  web: "关系",
  flow: "流程",
  compare: "对比",
  cause: "因果",
  analogy: "类比",
  layers: "分层",
  instance: "实物",
  timeline: "历史",
  scale: "尺度",
  formula: "公式"
}

// 关系图里关系词的中文名
export const REL: Record<string, string> = {
  contains: "包含",
  partOf: "属于",
  isa: "是一种",
  kind: "它的一种",
  needs: "依赖",
  usedBy: "被依赖",
  causes: "导致",
  because: "起因",
  contrast: "对比",
  extends: "延伸",
  example: "例子"
}

// 错误码对应的给学习者看的话
export const ERR: Record<string, string> = {
  no_ai: "没找到可用的 AI：先在 settings.json 的 ai 段配好接口地址、key 和模型名（或设 server/.env 的 VIBE_LEARNING_*），再问一次。",
  service_down: "连不上本机服务，它可能关了。重新双击「启动 Vibe Learning Web(Docker)」，再回来问。",
  rate_limited: "AI 现在太忙，或者你的用量到上限了。过一会儿再试。",
  session_expired: "登录过期了。去 settings.json 换一个新的 key，再问一次。",
  prompt_too_large: "这次带的材料太长了。换个更具体的问题试试。",
  network: "连不上 AI 服务。检查一遍：网址和 key 对不对、要不要开代理、中转站是不是挂了。",
  model_unavailable: "没连上模型：地址、模型名或者 key 不对。打开 settings.json 看看 ai 那段。",
  invalid_answer: "这次没有收到完整的图文，问题已放回输入框，请重试。",
  upstream_error: "连接中断了。再问一次试试。"
}
