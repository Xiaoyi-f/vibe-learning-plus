// 用实际字体量图里的字，共用画布按图层显示范围检查，独立画布只检查当前页
import { cleanSvg } from "@/utils/md"

interface Span {
  first: number
  last: number
}

interface Area extends Span {
  box: DOMRect
}

export const shapes = "path,rect,circle,line,ellipse,polyline,polygon"

// 没有终点的 data-step 会一直保留到最后，内层还要受外层限制
function spanOf(item: Element, total: number): Span {
  let first = 1
  let last = total
  for (let node: Element | null = item; node && node.tagName !== "svg"; node = node.parentElement) {
    const rule = /^\s*(\d+)\s*(?:-\s*(\d+))?\s*$/.exec(node.getAttribute("data-step") ?? "")
    first = Math.max(first, Number(rule?.[1] || 1), parseInt(node.getAttribute("data-say") || "", 10) || 1)
    if (rule?.[2]) last = Math.min(last, Number(rule[2]))
  }
  return { first, last }
}

function together(a: Span, b: Span): boolean {
  return a.first <= b.last && b.first <= a.last
}

function overlaps(a: Area, b: Area): boolean {
  return together(a, b) && Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left) > 2 &&
    Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top) > 2
}

// 斜线和曲线的包围框很大，按实际轨迹取点，避免误判框内的空白
function connectorCheck(svg: SVGSVGElement, area: (node: SVGGraphicsElement) => Area): (label: Area) => boolean {
  const links = svg.querySelectorAll<SVGGeometryElement>("line,polyline,path[marker-start],path[marker-end]")
  const paths = Array.from(links).flatMap((link) => {
    if (link.closest("defs,marker,clipPath,mask")) return []
    const matrix = link.getScreenCTM()
    if (!matrix) return []
    const length = link.getTotalLength()
    const pixels = length * Math.max(Math.hypot(matrix.a, matrix.b), Math.hypot(matrix.c, matrix.d))
    if (pixels < 20 || !Number.isFinite(pixels)) return []
    const count = Math.min(256, Math.ceil(pixels / 4))
    const points = Array.from({ length: count + 1 }, (_, i) =>
      link.getPointAtLength(i * length / count).matrixTransform(matrix))
    return [{ ...area(link), points }]
  })
  return (label) => {
    const { left, top, right, bottom } = label.box
    return paths.some((path) => together(label, path) && path.box.right >= left && path.box.left <= right &&
      path.box.bottom >= top && path.box.top <= bottom &&
      path.points.some(({ x, y }) => x >= left && x <= right && y >= top && y <= bottom))
  }
}

// 先集中读取尺寸，再改节点，避免每个字都让浏览器重新排版
function layout(svg: SVGSVGElement, total: number): HTMLElement {
  const canvas = svg.getBoundingClientRect()
  const area = (node: SVGGraphicsElement): Area => ({
    box: node.getBoundingClientRect(),
    ...(total > 1 ? spanOf(node, total) : { first: 1, last: 1 })
  })
  const touchesLine = connectorCheck(svg, area)
  const cards = Array.from(svg.querySelectorAll("rect"), area)
    .filter(({ box }) => box.width > 36 && box.height > 22)
    .sort((a, b) => a.box.width * a.box.height - b.box.width * b.box.height)
  const labels = Array.from(svg.querySelectorAll("text"))
    .filter((node) => node.textContent?.trim() && !node.closest("defs,marker,clipPath,mask"))
    .map((node) => ({ node, ...area(node) }))
  const kept: Area[] = []
  const moved: typeof labels = []
  for (const label of labels) {
    const { box } = label
    if (!box.width || !box.height) continue
    const x = box.left + box.width / 2
    const y = box.top + box.height / 2
    const card = cards.find((item) => together(item, label) && x >= item.box.left && x <= item.box.right &&
      y >= item.box.top && y <= item.box.bottom)
    const frame = card?.box ?? canvas
    if (box.left < frame.left + 2 || box.right > frame.right - 2 || box.top < frame.top ||
      box.bottom > frame.bottom || touchesLine(label) || kept.some((item) => overlaps(label, item))) {
      moved.push(label)
    } else {
      kept.push(label)
    }
  }

  // 对旧图和补画后仍放不下的标签，在原位附近留编号，原句移至可自动换行的图例
  const legend = document.createElement("div")
  legend.className = "st-legend"
  const view = svg.viewBox.baseVal
  const scale = view.width / canvas.width
  for (const [i, label] of moved.entries()) {
    const { box, first, last, node } = label
    const key = first + "-" + last
    const line = document.createElement("span")
    const number = document.createElement("b")
    number.textContent = String(i + 1)
    line.append(number, node.textContent || "")
    if (total > 1) line.dataset.step = key
    legend.append(line)
    node.remove()
    const x = Math.max(canvas.left + 12, Math.min(canvas.right - 12, box.left + box.width / 2))
    const y = Math.max(canvas.top + 12, Math.min(canvas.bottom - 12, box.top + box.height / 2))
    for (const dy of [0, -22, 22, -44, 44]) {
      const spot = { first, last, box: new DOMRect(x - 10, y + dy - 10, 20, 20) }
      if (spot.box.top < canvas.top || spot.box.bottom > canvas.bottom || touchesLine(spot) ||
        kept.some((item) => overlaps(spot, item))) continue
      const marker = document.createElementNS("http://www.w3.org/2000/svg", "g")
      marker.classList.add("legend-marker")
      marker.setAttribute("transform", "translate(" + (view.x + (x - canvas.left) * scale) + " " +
        (view.y + (y + dy - canvas.top) * scale) + ") scale(" + scale + ")")
      if (total > 1) marker.dataset.step = key
      const disc = document.createElementNS(marker.namespaceURI, "circle")
      disc.setAttribute("r", "10")
      disc.setAttribute("fill", "var(--marker)")
      const index = document.createElementNS(marker.namespaceURI, "text")
      index.setAttribute("text-anchor", "middle")
      index.setAttribute("y", "4")
      index.setAttribute("font-size", "12")
      index.setAttribute("fill", "var(--marker-ink)")
      index.textContent = String(i + 1)
      marker.append(disc, index)
      svg.append(marker)
      kept.push(spot)
      break
    }
  }
  return legend
}

// 在与正文相同的样式下量图，不改原始问答和用户文件
export function prepareDrawing(source: string, total = 1): { svg: SVGSVGElement; legend: HTMLElement } | null {
  const template = document.createElement("template")
  template.innerHTML = cleanSvg(source)
  const svg = template.content.querySelector("svg")
  if (!svg) return null
  const view = svg.viewBox.baseVal
  if (!view.width || !view.height || view.width <= 0 || view.height <= 0) return null
  const mount = document.createElement("div")
  mount.className = "dw"
  mount.style.cssText = "position:fixed;left:-10000px;top:0;width:600px;max-width:none;visibility:hidden;pointer-events:none;contain:strict"
  svg.removeAttribute("width")
  svg.removeAttribute("height")
  svg.style.removeProperty("width")
  svg.style.removeProperty("height")
  mount.append(svg)
  document.body.append(mount)
  try {
    return { svg, legend: layout(svg, total) }
  } finally {
    mount.remove()
  }
}
