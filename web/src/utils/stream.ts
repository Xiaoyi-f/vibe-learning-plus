// 解析 AI 的输出 一行一个 JSON 对象 边收边解析

import type { Block, ViewBlock } from "@/types"
import { arr, KINDS, str } from "@/utils/format"
import { prepareDrawing, shapes } from "@/utils/drawing"

// 一次扫描结果 objs 是完整对象 tail 是最后一个没写完的对象起点
export interface ScanResult {
  objs: Record<string, unknown>[]
  tail: number
}

// 扫一段文字 把完整的 JSON 对象取出来
export function scan(text: string): ScanResult {
  const objs: Record<string, unknown>[] = []
  let depth = 0
  let start = -1
  let inStr = false
  let escaped = false
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (inStr) {
      if (escaped) escaped = false
      else if (ch === "\\") escaped = true
      else if (ch === '"') inStr = false
      continue
    }
    if (ch === '"') {
      if (depth > 0) inStr = true
      continue
    }
    if (ch === "{") {
      if (depth === 0) start = i
      depth++
    } else if (ch === "}" && depth > 0) {
      depth--
      if (depth === 0) {
        try {
          objs.push(JSON.parse(text.slice(start, i + 1)) as Record<string, unknown>)
        } catch {
          // 坏的一行跳过
        }
        start = -1
      }
    }
  }
  return { objs, tail: depth > 0 ? start : -1 }
}

// 模型有时把 SVG 属性引号或换行原样写进 JSON，只修复完整 svg 字段
export function parseObjects(text: string): Record<string, unknown>[] {
  const parsed = scan(text).objs
  if (!text.includes("</svg>") || parsed.some((item) =>
    str(item.svg) || arr<{ svg?: string }>(item.steps).some((step) => str(step?.svg)))) {
    return parsed
  }
  const repaired = text.replace(/("svg"\s*:\s*)"(<svg\b[\s\S]*?<\/svg>)"(?=\s*[,}])/gi,
    (_all, prefix: string, svg: string) => prefix + JSON.stringify(svg.replace(/\\"/g, '"').replace(/\\[nrt]/g, " ")))
  return scan(repaired).objs
}

// 新图优先补画一次，补画仍有长标签时使用与旧图相同的编号图例
function drawingReady(block: ViewBlock, allowLegend: boolean): boolean {
  const check = (source: unknown, total = 1): SVGSVGElement | null => {
    if (!str(source) || source.length > 12_000 || !/<\/svg>\s*$/i.test(source)) return null
    const drawing = prepareDrawing(source, total)
    if (!drawing || (!allowLegend && drawing.legend.childElementCount)) return null
    return drawing.svg
  }
  const graphics = (svg: SVGSVGElement | null): Element[] =>
    svg ? Array.from(svg.querySelectorAll(shapes)).filter((node) => !node.closest("defs,marker,mask,clipPath,.legend-marker")) : []
  if (block.kind !== "steps") return graphics(check(block.svg)).length > 0
  const steps = arr<{ say?: string; md?: string; svg?: string }>(block.steps)
  if (steps.length < 3 || steps.length > 6 || !steps.every((step) => step && (str(step.say) || str(step.md)))) return false
  if (steps.every((step) => str(step.svg))) return steps.every((step) => graphics(check(step.svg)).length > 0)
  const svg = check(block.svg, steps.length)
  if (!svg) return false
  const starts = new Set<number>()
  for (const shape of graphics(svg)) {
    let first = 1
    let last = steps.length
    for (let node: Element | null = shape; node && node !== svg; node = node.parentElement) {
      if (!node.hasAttribute("data-step")) continue
      const rule = /^\s*(\d+)(?:\s*-\s*(\d+))?\s*$/.exec(node.getAttribute("data-step") || "")
      if (!rule || Number(rule[1]) < 1 || Number(rule[2] || rule[1]) > steps.length) return false
      first = Math.max(first, Number(rule[1]))
      last = Math.min(last, Number(rule[2] || steps.length))
    }
    if (first <= last) starts.add(first)
  }
  return steps.every((_, index) => starts.has(index + 1))
}

// 终稿只收完整图块。缺图由提问流程补绘，协议和残缺的 SVG 都不当正文展示
export function answerBlocks(text: string, allowLegend = false): Block[] {
  const items = parseObjects(text).flatMap((item) => Array.isArray(item.blocks) ? item.blocks : [item])
  const raw = !items.length && !/^\s*[\[{\x60]|<svg\b|"t"\s*:/.test(text) ? text : ""
  const blocks = toBlocks(items, raw).filter((block) => {
    if (block.t === "view" && (block.kind === "draw" || block.kind === "steps")) {
      return drawingReady(block, allowLegend)
    }
    return true
  })
  return blocks.some((block) => block.t !== "companion") ? blocks : []
}

// 把没写完的对象补全 尽量先把已经到的部分画出来
export function repair(text: string): unknown {
  const stack: string[] = []
  const cuts: [number, string][] = []
  let inStr = false
  let escaped = false
  const closers = (): string =>
    stack
      .slice()
      .reverse()
      .map((ch) => (ch === "{" ? "}" : "]"))
      .join("")
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]
    if (inStr) {
      if (escaped) escaped = false
      else if (ch === "\\") escaped = true
      else if (ch === '"') inStr = false
      continue
    }
    if (ch === '"') inStr = true
    else if (ch === "{" || ch === "[") stack.push(ch)
    else if (ch === "}" || ch === "]") {
      stack.pop()
      cuts.push([i + 1, closers()])
    } else if (ch === ",") cuts.push([i, closers()])
  }
  const tries: string[] = []
  if (inStr) {
    const body = escaped ? text.slice(0, -1) : text
    tries.push(body.replace(/\\u[0-9a-fA-F]{0,3}$/, "") + '"' + closers())
  } else {
    tries.push(text + closers())
  }
  for (let k = cuts.length - 1; k >= 0 && tries.length < 6; k--) {
    tries.push(text.slice(0, cuts[k][0]) + cuts[k][1])
  }
  for (const candidate of tries) {
    try {
      return JSON.parse(candidate)
    } catch {
      // 试下一个补法
    }
  }
  return null
}

// 流式里的半截答案 补成能显示的块
export function partialBlocks(text: string): Block[] {
  const cut = scan(text)
  const blocks = toBlocks(cut.objs, "").filter((block) => block.t !== "companion") as Block[]
  if (cut.tail < 0) return blocks
  const fixed = repair(text.slice(cut.tail))
  if (fixed && typeof fixed === "object" && !Array.isArray(fixed)) {
    const item = fixed as Record<string, unknown>
    if (item.t === "companion") return blocks
    const more = toBlocks([item], "")
    if (more.length) return blocks.concat(more)
    if (item.t === "view" && str(item.kind) && KINDS[String(item.kind)]) blocks.push(item as unknown as Block)
  }
  return blocks
}

// 对象数组转成页面能画的块 空时退回整段文字
export function toBlocks(objs: Record<string, unknown>[], raw: string): Block[] {
  const blocks: Block[] = []
  for (const item of objs) {
    if (!item || typeof item !== "object") continue
    if (item.t === "text" && str(item.md)) blocks.push({ t: "text", md: String(item.md) })
    else if (item.t === "companion" && str(item.md)) blocks.push({ t: "companion", md: String(item.md).slice(0, 240) })
    else if (item.t === "view" && str(item.kind) && KINDS[item.kind]) blocks.push(item as unknown as Block)
    else if (item.t === "saved" && str(item.path)) {
      blocks.push({ t: "saved", path: String(item.path), note: String(item.note ?? "") })
    }
  }
  if (!blocks.length && str(raw)) blocks.push({ t: "text", md: String(raw).trim() })
  return blocks
}

// 一次回答收到的流式内容 累计文字并给出当前能画的块
export class StreamBuffer {
  text = ""
  status = ""

  // 收一段增量
  push(chunk: string): void {
    this.text += chunk
    this.status = ""
  }

  // 收一句状态 换了工具就清掉已到的文字重画
  setStatus(status: string, reset: boolean): void {
    this.status = status
    if (reset) this.text = ""
  }

  // 当前能画的块
  blocks(): Block[] {
    return partialBlocks(this.text)
  }

  // 收尾后的块 以整段文本里扫出的对象为准
  finalBlocks(): Block[] {
    return answerBlocks(this.text)
  }
}
