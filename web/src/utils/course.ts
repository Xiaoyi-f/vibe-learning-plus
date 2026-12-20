// 课程项目：一集视频配的笔记 分预习 学 复习三段 文字里的时间点能跳到视频

import type { CourseInfo, QA, Topic } from "@/types"
import { str } from "@/utils/format"

// 三段 只有这两段是新做的课有的
export const PARTS: Record<string, [string, string]> = {
  pre: ["预习", "看视频前"],
  learn: ["学", "看完视频以后"],
  review: ["复习", "看完以后"]
}

// 课程信息 没有就是普通项目
export function courseOf(topic: Topic | null): CourseInfo | null {
  const course = topic && topic.course
  return course && typeof course === "object" ? course : null
}

// 这一条问答是不是课前写好的笔记
export function isLesson(qa: QA | null | undefined): boolean {
  return !!(qa && qa.lesson && typeof qa.lesson === "object")
}

// 这一集抬头要显示的三行字
export function lessonHead(topic: Topic | null): { where: string; title: string; meta: string[] } {
  const course = courseOf(topic)
  const parts: string[] = []
  if (course && str(course.name)) parts.push(course.name)
  if (course && course.no) parts.push("第 " + course.no + " 集" + (course.total ? "（共 " + course.total + " 集）" : ""))
  const meta: string[] = []
  if (course && str(course.teacher)) meta.push(course.teacher)
  if (course && str(course.duration)) meta.push("视频 " + course.duration)
  return { where: parts.join(" · "), title: topic ? topic.title : "", meta }
}

// 文字里的时间 0:41 或 0:41:12 一段时间是一个链接 跳到开头
const TS_RE = /(?<![\d:])([0-2]):([0-5]\d)(?::([0-5]\d))?(?:\s?[–—~-]\s?[0-2]:[0-5]\d(?::[0-5]\d)?)?(?![\d:])/g

// 有视频的课程 回答里的时间点变成能点的链接
export function linkTimes(root: HTMLElement | null, topic: Topic | null): void {
  const course = courseOf(topic)
  if (!course || !course.video || !root) return
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode: (node) => {
      const parent = node.parentElement
      if (!/\d:\d\d/.test((node as Text).data)) return NodeFilter.FILTER_REJECT
      if (!parent || parent.closest("svg, code, pre, .ts, textarea, .lesson-head")) return NodeFilter.FILTER_REJECT
      return NodeFilter.FILTER_ACCEPT
    }
  })
  const nodes: Text[] = []
  for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node as Text)
  for (const node of nodes) {
    const text = node.data
    const frag = document.createDocumentFragment()
    let last = 0
    for (const match of text.matchAll(TS_RE)) {
      const index = match.index ?? 0
      if (index > last) frag.appendChild(document.createTextNode(text.slice(last, index)))
      const span = document.createElement("span")
      span.className = "ts"
      span.dataset.ts = String(Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3] || 0))
      span.title = "在视频里看这里"
      span.textContent = match[0]
      frag.appendChild(span)
      last = index + match[0].length
    }
    if (!last) continue
    if (last < text.length) frag.appendChild(document.createTextNode(text.slice(last)))
    node.parentNode?.replaceChild(frag, node)
  }
}

// 在开头那一页的输入框里问：正在看笔记的哪一块 视野上方最后一个露出来的
export function nearLesson(scroll: HTMLElement | null, main: HTMLElement | null, topic: Topic | null): string | null {
  if (!courseOf(topic) || !scroll || !main) return null
  const box = scroll.getBoundingClientRect()
  const line = box.top + scroll.clientHeight * 0.4
  const list = Array.from(main.querySelectorAll<HTMLElement>(".qa.lesson"))
  let id: string | null = list.length ? list[0].dataset.qa ?? null : null
  for (const item of list) {
    if (item.getBoundingClientRect().top <= line) id = item.dataset.qa ?? id
    else break
  }
  return id
}
