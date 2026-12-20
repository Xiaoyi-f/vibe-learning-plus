// 标记与备注锚点：按文字里的位置把一段包成高亮 位置对不上就按原文找

import type { Anchor, MarkItem } from "@/types"
import { plain } from "@/utils/format"

// 图里的文字用 SVG 的 tspan 包
export const SVG_NS = "http://www.w3.org/2000/svg"

// 备注页在回答里的一段
export interface AnchorMark {
  t: string
  anchor: Anchor
  color?: string
  active?: boolean
}

// 在全文里定位一条标记 位置对不上就按原文找 找不到就 null
export function locate(full: string, mark: MarkItem): [number, number] | null {
  let start = Number(mark.start) || 0
  let end = Number(mark.end) || 0
  const slice = full.slice(start, end)
  if (plain(slice) !== plain(mark.text)) {
    start = full.indexOf(mark.text)
    if (start < 0) return null
    end = start + mark.text.length
  }
  return [start, end]
}

// 把 [start, end) 的文本包进新元素 跨多个文本节点也能包
function wrapRange(root: HTMLElement, start: number, end: number, make: (svg: boolean) => Element): void {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT)
  const nodes: Text[] = []
  for (let node = walker.nextNode(); node; node = walker.nextNode()) nodes.push(node as Text)
  let pos = 0
  for (const node of nodes) {
    const len = node.data.length
    const from = Math.max(start, pos) - pos
    const to = Math.min(end, pos + len) - pos
    pos += len
    if (to <= from || !node.data.slice(from, to).trim()) continue
    let target: Text = node
    if (from > 0) target = target.splitText(from)
    if (to - from < target.data.length) target.splitText(to - from)
    const parent = target.parentNode
    if (!parent) continue
    const isSvg = (parent as Element).namespaceURI === SVG_NS
    const element = make(isSvg)
    parent.insertBefore(element, target)
    element.appendChild(target)
  }
}

// 一条标记的节点 图里的文字用 tspan
function markNode(index: number, where: string): (svg: boolean) => Element {
  return (svg: boolean): Element => {
    const element = svg ? document.createElementNS(SVG_NS, "tspan") : document.createElement("mark")
    element.setAttribute("class", "hl")
    const holder = element as HTMLElement
    holder.dataset.m = String(index)
    holder.dataset.in = where
    return element
  }
}

// 标出回答里的 marks 和问题里的 qmarks
export function applyMarks(root: HTMLElement, marks: MarkItem[] | undefined, where: "a" | "q" = "a"): void {
  if (!marks || !marks.length) return
  const full = root.textContent || ""
  marks.forEach((mark, index) => {
    const range = locate(full, mark)
    if (range) wrapRange(root, range[0], range[1], markNode(index, where))
  })
}

// 把这一页的备注在回答里对应的那段话标出来 点它能打开那张卡片
export function applyAnchors(root: HTMLElement, list: AnchorMark[]): void {
  const full = root.textContent || ""
  for (const item of list) {
    const range = locate(full, item.anchor)
    if (!range) continue
    wrapRange(root, range[0], range[1], (svg: boolean): Element => {
      const element = svg ? document.createElementNS(SVG_NS, "tspan") : document.createElement("span")
      element.setAttribute("class", "cm" + (item.active ? " on" : ""))
      const holder = element as HTMLElement
      holder.dataset.t = item.t
      if (item.color) element.setAttribute("data-tag", item.color)
      return element
    })
  }
}

// 在全文里把一段标记从标记数组里去掉 点高亮时用
export function removeMark(marks: MarkItem[], index: number): MarkItem[] {
  return marks.filter((_, i) => i !== index)
}

// 把画上去的标记与锚点拆掉 还原成原来的文字 重画前先做这一步
export function clearDecor(root: HTMLElement): void {
  const list = Array.from(root.querySelectorAll(".hl, .cm"))
  if (!list.length) return
  for (const element of list) {
    const parent = element.parentNode
    if (!parent) continue
    while (element.firstChild) parent.insertBefore(element.firstChild, element)
    parent.removeChild(element)
  }
  root.normalize()
}
