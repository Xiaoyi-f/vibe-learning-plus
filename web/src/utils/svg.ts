// 把画好的图放进页面后的处理 改 id 防冲突 控制一步步翻

// 画进页面的图加前缀 避免几张图的箭头 id 撞上 顺便限制最宽不超过它自己画的宽度
let idSeq = 0

// 处理一个容器里所有 AI 画的图
export function fixDrawings(root: HTMLElement): void {
  root.querySelectorAll<SVGSVGElement>(".dw svg").forEach((svg) => {
    if (svg.dataset.fixed === "1") return
    svg.dataset.fixed = "1"
    const box = (svg.getAttribute("viewBox") || "").trim().split(/[\s,]+/).map(Number)
    if (box.length === 4 && box[2] > 0) svg.style.maxWidth = box[2] + "px"
    svg.removeAttribute("width")
    svg.removeAttribute("height")
    const prefix = "d" + ++idSeq + "-"
    const map: Record<string, string> = {}
    svg.querySelectorAll<SVGElement>("[id]").forEach((el) => {
      map[el.id] = prefix + el.id
      el.id = prefix + el.id
    })
    if (!Object.keys(map).length) return
    const fix = (value: string): string =>
      value
        .replace(/url\(\s*['"]?#([^'")\s]+)['"]?\s*\)/g, (whole, id: string) => (map[id] ? "url(#" + map[id] + ")" : whole))
        .replace(/^#(.+)$/, (whole, id: string) => (map[id] ? "#" + map[id] : whole))
    svg.querySelectorAll("*").forEach((el) => {
      for (const attr of Array.from(el.attributes)) {
        const next = fix(attr.value)
        if (next !== attr.value) el.setAttribute(attr.name, next)
      }
    })
  })
}

// 一步步的图翻到第 k 页 返回夹紧后的页码
export function setStep(st: HTMLElement, k: number): number {
  const frames = Array.from(st.querySelectorAll<HTMLElement>(".st-frame"))
  const page = Math.max(0, Math.min(frames.length - 1, k))
  frames.forEach((frame, i) => frame.classList.toggle("on", i === page))
  st.querySelectorAll<HTMLElement>(".st-dot").forEach((dot, i) => {
    dot.classList.toggle("on", i === page)
    dot.setAttribute("aria-current", i === page ? "step" : "false")
  })
  const counter = st.querySelector<HTMLElement>(".st-count")
  if (counter) {
    counter.textContent = (page + 1) + " / " + frames.length
  }
  const prev = st.querySelector<HTMLButtonElement>('[data-stmove="-1"]')
  const next = st.querySelector<HTMLButtonElement>('[data-stmove="1"]')
  if (prev) prev.disabled = page === 0
  if (next) next.disabled = page === frames.length - 1
  // 图里标着 data-step 的东西：「2」第 2 页起出来 「2-3」只在第 2 到 3 页
  st.querySelectorAll<SVGElement>(".st-pic [data-step]").forEach((el) => {
    const rule = /^\s*(\d+)\s*(?:-\s*(\d+)\s*)?$/.exec(el.getAttribute("data-step") || "")
    if (!rule) return
    const from = Number(rule[1])
    const to = rule[2] != null ? Number(rule[2]) : null
    el.classList.toggle("st-off", page + 1 < from || (to != null && page + 1 > to))
  })
  // 图里的话标着 data-say 的 到那一页出来 翻过去变淡
  st.querySelectorAll<SVGElement>(".st-pic [data-say]").forEach((el) => {
    const at = parseInt(el.getAttribute("data-say") || "", 10)
    if (!at) return
    if (!el.hasAttribute("data-step") || page + 1 < at) {
      el.classList.toggle("st-off", page + 1 < at)
    }
    el.classList.toggle("st-said", page + 1 > at)
  })
  return page
}

// 现在停在第几页
export function stepOf(st: HTMLElement): number {
  return Array.from(st.querySelectorAll(".st-frame")).findIndex((frame) => frame.classList.contains("on"))
}

// 一个容器里所有一步步的图 恢复上次停的页码
export function applySteps(root: HTMLElement, stepAt: Record<string, number>): void {
  root.querySelectorAll<HTMLElement>(".st").forEach((st) => {
    const key = st.dataset.key || ""
    const saved = key ? stepAt[key] : 0
    setStep(st, saved || 0)
  })
}
