// 页的关系：开头那一页 加上每条备注各是一页 复述页挂在复述合集下面

import type { Anchor, QA, Retell, Topic } from "@/types"
import { plain, short, TAGS } from "@/utils/format"

// 复述合集的线程 id
export const RT = "~r"

// 没问出去的备注草稿
export interface Draft {
  t: string
  anchor?: Anchor
  retell?: Retell
}

// 问答在哪一页 没有 thread 就是开头那一页
export const pageOf = (qa: QA): string => qa.thread || ""

// 按 id 找问答
export const qaById = (qas: QA[], id: string): QA | null => qas.find((qa) => qa.id === id) ?? null

// 一页上挂的问答
export const pageQAs = (qas: QA[], t: string): QA[] => qas.filter((qa) => pageOf(qa) === t)

// 这一页的锚点：草稿优先 否则取这页第一个带 anchor 的问答
export function anchorOf(qas: QA[], draft: Draft | null, t: string): Anchor | null {
  if (!t) return null
  if (draft && draft.t === t && draft.anchor) return draft.anchor
  const head = qas.find((qa) => qa.thread === t && qa.anchor)
  return head?.anchor ?? null
}

// 复述页复述的是哪个回答
export function retellOf(qas: QA[], draft: Draft | null, t: string): Retell | null {
  if (!t || t === RT) return null
  const head = qas.find((qa) => qa.thread === t && qa.retell)
  if (head?.retell) return head.retell
  if (draft && draft.t === t && draft.retell) return draft.retell
  return null
}

// 这一页挂在哪一页下面
export function parentOf(qas: QA[], draft: Draft | null, t: string): string {
  if (t === RT) return ""
  if (retellOf(qas, draft, t)) return RT
  const anchor = anchorOf(qas, draft, t)
  const source = anchor ? qaById(qas, anchor.qa) : null
  return source ? pageOf(source) : ""
}

// 从开头页走到这一页的路径
export function pathTo(qas: QA[], draft: Draft | null, t: string): string[] {
  const out: string[] = []
  let current = t
  for (let n = 0; current && n < 50; n++) {
    out.unshift(current)
    current = parentOf(qas, draft, current)
  }
  return out
}

// 这一页的第一个问答 带锚点或复述的那个 颜色也记在它身上
export function headOf(qas: QA[], t: string): QA | null {
  if (!t) return null
  return qas.find((qa) => qa.thread === t && (qa.anchor || qa.retell)) ?? null
}

// 这一页颜色记在它的第一个问答上
export function colorOf(qas: QA[], t: string): string {
  if (!t) return ""
  const head = qas.find((qa) => qa.thread === t && (qa.anchor || qa.retell))
  if (!head || !head.color) return ""
  return TAGS.some(([key]) => key === head.color) ? head.color : ""
}

// 所有复述页 最近说过话的在前
export function retellPages(qas: QA[], draft: Draft | null, page: string): string[] {
  const last: Record<string, string> = {}
  for (const qa of qas) {
    if (!qa.thread) continue
    if (last[qa.thread] == null || String(qa.at) > last[qa.thread]) last[qa.thread] = String(qa.at)
  }
  const threads = Array.from(new Set(qas.filter((qa) => qa.retell && qa.thread).map((qa) => qa.thread as string))).sort(
    (a, b) => String(last[b]).localeCompare(String(last[a]))
  )
  if (draft && draft.retell && draft.t === page && !threads.includes(draft.t)) threads.unshift(draft.t)
  return threads
}

// 复述过某个回答的页 最近的在前
export function retellsOf(qas: QA[], draft: Draft | null, page: string, qaId: string): string[] {
  return retellPages(qas, draft, page).filter((t) => {
    const retell = retellOf(qas, draft, t)
    return !!retell && retell.qa === qaId && pageQAs(qas, t).length > 0
  })
}

// 这一页显示什么名字
export function pageLabel(qas: QA[], draft: Draft | null, topic: Topic | null, t: string): string {
  if (!t) return topic?.title ?? ""
  if (t === RT) return "复述"
  const retell = retellOf(qas, draft, t)
  if (retell) {
    const source = qaById(qas, retell.qa)
    return source ? plain(source.q) : "原回答找不到了"
  }
  const anchor = anchorOf(qas, draft, t)
  return short(anchor ? anchor.text : "", 40)
}

// 回答的纯文字：文字块加一步步图的每页说明
export function answerText(qa: QA): string {
  return qa.blocks
    .map((block) => {
      if (block.t === "text") return block.md
      if (block.t === "view" && block.kind === "steps") {
        const steps = Array.isArray(block.steps) ? (block.steps as { md?: string; say?: string }[]) : []
        return steps
          .map((step) => (step && (step.md || step.say)) || "")
          .filter(Boolean)
          .join(" ")
      }
      return ""
    })
    .filter(Boolean)
    .join(" ")
}

// 从一个问答的回答里长出来的备注 按在回答里的先后
export function notesOfQa(qas: QA[], draft: Draft | null, qaId: string): { t: string; anchor: Anchor }[] {
  const seen = new Set<string>()
  const out: { t: string; anchor: Anchor }[] = []
  for (const qa of qas) {
    if (qa.anchor && qa.anchor.qa === qaId && qa.thread && !seen.has(qa.thread)) {
      seen.add(qa.thread)
      out.push({ t: qa.thread, anchor: qa.anchor })
    }
  }
  if (draft && draft.anchor && draft.anchor.qa === qaId && !seen.has(draft.t)) {
    out.push({ t: draft.t, anchor: draft.anchor })
  }
  return out.sort((a, b) => a.anchor.start - b.anchor.start)
}

// 一页的问答里长出的备注页 有线下的内容才算
export function childPages(qas: QA[], draft: Draft | null, t: string): string[] {
  const out: string[] = []
  for (const qa of pageQAs(qas, t)) {
    for (const note of notesOfQa(qas, draft, qa.id)) {
      if (out.includes(note.t)) continue
      if (pageQAs(qas, note.t).length === 0) continue
      out.push(note.t)
    }
  }
  return out
}

// 目录树上的一页 子页挂在它下面
export interface TocNode {
  t: string
  label: string
  color: string
  children: TocNode[]
}

// 由某一页往下长成一棵目录树
export function tocNode(qas: QA[], draft: Draft | null, topic: Topic | null, t: string, depth = 0): TocNode {
  const node: TocNode = { t, label: pageLabel(qas, draft, topic, t), color: colorOf(qas, t), children: [] }
  if (depth > 12) return node
  for (const child of childPages(qas, draft, t)) {
    node.children.push(tocNode(qas, draft, topic, child, depth + 1))
  }
  return node
}

// 复述合集那一组：复述页都挂在它下面
export function retellGroup(qas: QA[], draft: Draft | null, topic: Topic | null, page: string): TocNode {
  const children = retellPages(qas, draft, page)
    .filter((t) => pageQAs(qas, t).length > 0)
    .map((t): TocNode => ({ t, label: pageLabel(qas, draft, topic, t), color: colorOf(qas, t), children: [] }))
  return { t: RT, label: "复述", color: "", children }
}

// 多久以前
export function ago(iso: string): string {
  const at = Date.parse(iso)
  if (!at) return ""
  const sec = (Date.now() - at) / 1000
  if (sec < 60) return "刚刚"
  if (sec < 3600) return Math.floor(sec / 60) + " 分钟前"
  if (sec < 86400) return Math.floor(sec / 3600) + " 小时前"
  if (sec < 2 * 86400) return "昨天"
  const date = new Date(at)
  const year = date.getFullYear() === new Date().getFullYear() ? "" : date.getFullYear() + " 年 "
  return year + (date.getMonth() + 1) + " 月 " + date.getDate() + " 日"
}
