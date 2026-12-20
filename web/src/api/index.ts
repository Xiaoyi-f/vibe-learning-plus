// 接口清单 与后端 app/api 下的路由一一对应

import type { DocItem, FileItem, HomeData, QA, RevData, SpecData, Topic, Turn } from "@/types"
import { del, get, post, put } from "@/api/http"

// 健康检查
export const fetchHealth = (): Promise<{ status: string }> => get("/health")

// 首页数据 项目列表与收进来的思维模型
export const fetchHome = (): Promise<HomeData> => get("/home")

// 回答格式全文与页面版本号
export const fetchSpec = (): Promise<SpecData> => get("/spec")

// 开新项目 后台起标题写底稿
export const createTopic = (q: string): Promise<{ slug: string }> => post("/topic/new", { q })

// 删项目 挪进 _deleted
export const removeTopic = (slug: string): Promise<{ ok: boolean }> => del("/topic/" + slug)

// 取项目本身
export const fetchTopic = (slug: string): Promise<{ topic: Topic }> => get("/topic/" + slug)

// 轮询版本号 哪些变了
export const fetchRev = (slug: string): Promise<RevData> => get("/topic/" + slug + "/rev")

// 取一个集合的全部文档
export const fetchDocs = (slug: string, col = "qa", orderBy = ""): Promise<{ docs: DocItem[] }> =>
  get("/topic/" + slug + "/docs", { col, orderBy })

// 写一份问答
export const putDoc = (slug: string, path: string, body: unknown): Promise<{ ok: boolean }> =>
  put("/topic/" + slug + "/doc", body, { path })

// 删一份问答
export const deleteDoc = (slug: string, path: string): Promise<{ ok: boolean }> => del("/topic/" + slug + "/doc", { path })

// 资料列表
export const fetchFiles = (slug: string): Promise<{ files: FileItem[] }> => get("/topic/" + slug + "/files")

// 读一份资料文本
export const fetchFile = (slug: string, name: string): Promise<{ name: string; text: string }> =>
  get("/topic/" + slug + "/file", { name })

// 提问时收到的事件
export interface AskEvent {
  delta?: string
  think?: string
  status?: string
  reset?: boolean
  done?: boolean
  text?: string
  model?: string
  error?: string
  message?: string
}

// 提问的回调
export interface AskHandlers {
  onEvent: (event: AskEvent) => void
  signal?: AbortSignal
  tools?: boolean
}

// 提问 走 SSE 边收边回调 结束时返回完整文字
export async function askStream(slug: string, turns: Turn[], handlers: AskHandlers): Promise<string> {
  const response = await fetch("/api/topic/" + slug + "/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ turns, tools: handlers.tools ?? true }),
    signal: handlers.signal
  })
  if (response.status === 401) {
    window.location.replace("/")
    throw new Error("请重新登录")
  }
  if (!response.ok || !response.body) {
    const message = "提问失败 状态码 " + response.status
    handlers.onEvent({ error: "upstream_error", message })
    throw new Error(message)
  }
  const reader = response.body.getReader()
  const decoder = new TextDecoder("utf-8")
  let buffer = ""
  let full = ""
  let finished = false
  let failure = ""
  // 逐个解析 data: 开头的 SSE 事件
  const flush = (chunk: string): void => {
    buffer = (buffer + chunk).replace(/\r\n/g, "\n")
    let index = buffer.indexOf("\n\n")
    while (index >= 0) {
      const frame = buffer.slice(0, index)
      buffer = buffer.slice(index + 2)
      const line = frame
        .split("\n")
        .filter((row) => row.startsWith("data:"))
        .map((row) => row.slice(5).trimStart())
        .join("")
      if (line) {
        try {
          const event = JSON.parse(line) as AskEvent
          if (event.reset) {
            full = ""
          }
          if (typeof event.delta === "string") {
            full += event.delta
          }
          if (event.error) {
            failure = event.error
          }
          if (event.done) {
            finished = true
            full = event.text ?? full
          }
          handlers.onEvent(event)
        } catch {
          // 坏的一帧跳过
        }
      }
      index = buffer.indexOf("\n\n")
    }
  }
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    flush(decoder.decode(value, { stream: true }))
  }
  flush(decoder.decode() + "\n\n")
  // 连接关闭也可能是断流，只有收到完成事件才算成功
  if (failure || !finished || !full.trim()) {
    throw new Error(failure || "未收到完整回答")
  }
  return full
}

// 问答文档转成问答对象 过滤掉不像问答的
export function toQas(docs: DocItem[]): QA[] {
  return docs
    .map((doc) => doc.data)
    .filter((qa): qa is QA => !!qa && typeof qa.q === "string" && Array.isArray(qa.blocks))
    .sort((a, b) => String(a.at).localeCompare(String(b.at)))
}
