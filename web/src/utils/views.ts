// 每种图一个画法 输入一个 view 块 输出 HTML 字符串 样式在 style.css

import type { Block, ImgBlock, ImgItem, ViewBlock } from "@/types"
import { arr, esc, KINDS, REL, str } from "@/utils/format"
import { prepareDrawing } from "@/utils/drawing"
import { cleanSvg, md } from "@/utils/md"

// 小注 图下方一行淡字
const note = (n: unknown): string => (n ? "<small>" + esc(n) + "</small>" : "")

// 百分比两位小数
const pct = (x: number): string => x.toFixed(2) + "%"

// 组成树
function treeView(v: ViewBlock): string {
  const node = (n: Record<string, unknown> | undefined, depth: number): string => {
    if (!n || typeof n !== "object" || depth > 4) return ""
    const kids = arr<Record<string, unknown>>(n.children).slice(0, 10)
    const marked = n.mark === true || (n.id && n.id === v.mark)
    return (
      '<li><span class="tn' +
      (marked ? " mark" : "") +
      '"><b>' +
      esc(n.name) +
      "</b>" +
      note(n.note) +
      "</span>" +
      (kids.length ? "<ul>" + kids.map((kid) => node(kid, depth + 1)).join("") + "</ul>" : "") +
      "</li>"
    )
  }
  return '<div class="tv"><ul>' + node(v.root as Record<string, unknown>, 0) + "</ul></div>"
}

// 关系网 中心一样东西 周围几样 连着
function webView(v: ViewBlock): string {
  const center = (v.center ?? {}) as Record<string, unknown>
  const links = arr<Record<string, unknown>>(v.links).slice(0, 10)
  const total = links.length || 1
  const points = links.map((link, i) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / total
    return { link, x: 50 + 38 * Math.cos(angle), y: 50 + 39 * Math.sin(angle) }
  })
  const f = (x: number): string => x.toFixed(2)
  const svg =
    '<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">' +
    points
      .map((p) => '<line x1="50" y1="50" x2="' + f(p.x) + '" y2="' + f(p.y) + '" class="r-' + esc(p.link.rel) + '"/>')
      .join("") +
    "</svg>"
  const labels = points
    .map(
      (p) =>
        '<span class="wl r-' +
        esc(p.link.rel) +
        '" style="left:' +
        f(50 + (p.x - 50) * 0.5) +
        "%;top:" +
        f(50 + (p.y - 50) * 0.5) +
        '%">' +
        esc(REL[String(p.link.rel)] || p.link.rel || "相关") +
        "</span>"
    )
    .join("")
  const nodes = points
    .map(
      (p) =>
        '<div class="wn" style="left:' +
        f(p.x) +
        "%;top:" +
        f(p.y) +
        '%"><b>' +
        esc(p.link.name) +
        "</b>" +
        note(p.link.note) +
        "</div>"
    )
    .join("")
  const centerHtml =
    '<div class="wn wc" style="left:50%;top:50%"><b>' + esc(center.name) + "</b>" + note(center.note) + "</div>"
  const groups: Record<string, Record<string, unknown>[]> = {}
  for (const link of links) {
    const key = String(link.rel ?? "rel")
    groups[key] = groups[key] || []
    groups[key].push(link)
  }
  const list =
    '<div class="wv-list"><div class="wv-c">' +
    esc(center.name) +
    "</div>" +
    Object.keys(groups)
      .map(
        (rel) =>
          '<div><span class="wl r-' +
          esc(rel) +
          '">' +
          esc(REL[rel] || rel) +
          "</span>" +
          groups[rel]
            .map((link) => esc(link.name) + (link.note ? "（" + esc(link.note) + "）" : ""))
            .join("、") +
          "</div>"
      )
      .join("") +
    "</div>"
  return '<div class="wv"><div class="wv-graph">' + svg + labels + nodes + centerHtml + "</div>" + list + "</div>"
}

// 流程 有时序图角色就是泳道式 没角色就是一列步骤
function flowView(v: ViewBlock): string {
  const steps = arr<Record<string, unknown>>(v.steps).slice(0, 10)
  const actors = arr<Record<string, unknown>>(v.actors)
    .filter((a) => a && a.id)
    .slice(0, 5)
  if (!actors.length) {
    return (
      '<ol class="fl">' +
      steps
        .map(
          (s, i) =>
            '<li><span class="fn">' +
            (i + 1) +
            "</span><div><b>" +
            esc(s.title) +
            '</b><div class="md">' +
            md(s.body ?? "") +
            "</div></div></li>"
        )
        .join("") +
      "</ol>"
    )
  }
  const count = actors.length
  const col = (id: unknown): number => actors.findIndex((a) => a.id === id)
  const mid = (i: number): number => ((i + 0.5) / count) * 100
  const lives = actors.map((_, i) => '<span class="sq-life" style="left:' + pct(mid(i)) + '"></span>').join("")
  let html =
    '<div class="sq" style="--n:' +
    count +
    ";--lw:" +
    Math.max(0.8, count * 0.3).toFixed(1) +
    'fr"><div class="sq-lanes sq-head">' +
    actors.map((a) => "<div><span>" + esc(a.name || a.id) + "</span></div>").join("") +
    '</div><div class="sq-gap"></div>'
  steps.forEach((s, k) => {
    const from = col(s.from)
    const to = col(s.to)
    const at = col(s.at != null ? s.at : from >= 0 && to < 0 ? s.from : s.to)
    let arrow = ""
    if (from >= 0 && to >= 0 && from !== to) {
      const left = Math.min(from, to)
      arrow =
        '<span class="sq-arr' +
        (to < from ? " rev" : "") +
        '" style="left:' +
        pct(mid(left)) +
        ";width:" +
        pct((Math.abs(to - from) / count) * 100) +
        '"></span><span class="sq-num" style="left:' +
        pct((mid(from) + mid(to)) / 2) +
        '">' +
        (k + 1) +
        "</span>"
    } else if (at >= 0 || from >= 0) {
      arrow = '<span class="sq-num at" style="left:' + pct(mid(at >= 0 ? at : from)) + '">' + (k + 1) + "</span>"
    }
    html +=
      '<div class="sq-lanes sq-cell">' +
      lives +
      arrow +
      '</div><div class="sq-txt"><b><i>' +
      (k + 1) +
      "</i>" +
      esc(s.title) +
      "</b>" +
      (s.body ? '<div class="md">' + md(s.body) + "</div>" : "") +
      "</div>"
  })
  return html + "</div>"
}

// 对比表 两到四样东西 逐项比
function compareView(v: ViewBlock): string {
  const items = arr<Record<string, unknown>>(v.items).slice(0, 4)
  const rows = arr<Record<string, unknown>>(v.rows).slice(0, 8)
  const val = (row: Record<string, unknown>, j: number): string => esc(arr(row.values)[j] ?? "")
  const grid =
    '<div class="cv-grid" style="grid-template-columns:minmax(84px,.8fr) repeat(' +
    items.length +
    ',minmax(0,1fr))"><div class="cv-h"></div>' +
    items.map((it) => '<div class="cv-h">' + esc(it.name) + "</div>").join("") +
    rows
      .map(
        (row) =>
          '<div class="cv-a">' +
          esc(row.aspect) +
          "</div>" +
          items.map((_, j) => "<div>" + val(row, j) + "</div>").join("")
      )
      .join("") +
    "</div>"
  const cards =
    '<div class="cv-cards">' +
    items
      .map(
        (it, j) =>
          '<div class="cv-card"><b>' +
          esc(it.name) +
          "</b><dl>" +
          rows
            .map((row) => "<div><dt>" + esc(row.aspect) + "</dt><dd>" + val(row, j) + "</dd></div>")
            .join("") +
          "</dl></div>"
      )
      .join("") +
    "</div>"
  return grid + cards + (v.bottom ? '<p class="v-bottom">' + esc(v.bottom) + "</p>" : "")
}

// 因果链 一条往下推
function causeView(v: ViewBlock): string {
  const chain = arr<Record<string, unknown>>(v.chain).slice(0, 8)
  return (
    '<div class="ca">' +
    chain.map((c, i) => (i ? '<div class="ca-arrow">↓ 所以</div>' : "") + '<div class="ca-n">' + esc(c.text) + "</div>").join("") +
    "</div>" +
    (v.flip
      ? '<div class="ca-flip"><span>反过来想</span>' +
        esc(String(v.flip).replace(/^反过来想[：:，,]?\s*/, "")) +
        "</div>"
      : "")
  )
}

// 类比 两列一一对应 再补一句哪里不像
function analogyView(v: ViewBlock): string {
  const pairs = arr<Record<string, unknown>>(v.pairs).slice(0, 8)
  return (
    '<div class="an"><div class="an-h">这里</div><div></div><div class="an-h">' +
    esc(v.source ? "像" + v.source + "里的" : "像") +
    "</div>" +
    pairs
      .map((p) => '<div class="an-r">' + esc(p.real) + '</div><div class="an-x">⟷</div><div class="an-l">' + esc(p.like) + "</div>")
      .join("") +
    "</div>" +
    (v.breaks ? '<div class="an-b"><span>哪里不像</span>' + esc(v.breaks) + "</div>" : "")
  )
}

// 分层 一层包一层 从里往外叠
function layersView(v: ViewBlock): string {
  const layers = arr<Record<string, unknown>>(v.layers).slice(0, 6)
  let html = ""
  for (let i = layers.length - 1; i >= 0; i--) {
    const layer = layers[i] || {}
    html = '<div class="ly"><div class="ly-h"><b>' + esc(layer.name) + "</b>" + note(layer.note) + "</div>" + html + "</div>"
  }
  return (v.label ? '<div class="ly-label">' + esc(v.label) + "</div>" : "") + html
}

// 实物 一段代码带行标注 或几行设置项
function instanceView(v: ViewBlock): string {
  if (str(v.code)) {
    const lines = String(v.code)
      .replace(/\n$/, "")
      .split("\n")
      .slice(0, 40)
    const marks = arr<Record<string, unknown>>(v.marks).filter((m) => Number.isInteger(m.line))
    const at = new Map<number, number>(marks.map((m, i) => [Number(m.line), i + 1]))
    const marksHtml =
      marks.length > 0
        ? '<ol class="in-notes">' +
          marks.map((m) => "<li>第 " + m.line + " 行：" + esc(m.note) + "</li>").join("") +
          "</ol>"
        : ""
    return (
      '<div class="in-code"><pre>' +
      lines
        .map(
          (line, i) =>
            '<span class="in-l' +
            (at.has(i + 1) ? " mk" : "") +
            '"><i>' +
            (i + 1) +
            "</i>" +
            esc(line) +
            (at.has(i + 1) ? "<em>" + at.get(i + 1) + "</em>" : "") +
            "</span>"
        )
        .join("") +
      "</pre></div>" +
      marksHtml
    )
  }
  return (
    '<dl class="in-rows">' +
    arr<Record<string, unknown>>(v.rows)
      .slice(0, 12)
      .map((r) => "<div><dt>" + esc(r.label) + "</dt><dd>" + esc(r.value) + "</dd></div>")
      .join("") +
    "</dl>"
  )
}

// 时间线 一条时间轴挂几件事
function timelineView(v: ViewBlock): string {
  return (
    '<ol class="tl">' +
    arr<Record<string, unknown>>(v.events)
      .slice(0, 12)
      .map(
        (e) =>
          '<li><span class="when">' + esc(e.when) + "</span><div><b>" + esc(e.what) + "</b>" + note(e.note) + "</div></li>"
      )
      .join("") +
    "</ol>"
  )
}

// 尺度 按数值比长短 可以取对数刻度
function scaleView(v: ViewBlock): string {
  const items = arr<Record<string, unknown>>(v.items)
    .slice(0, 10)
    .map((it) => Object.assign({}, it, { value: Number(it.value) || 0 })) as Record<string, unknown>[]
  const trans = v.log ? (x: number): number => Math.log10(Math.max(x, 1e-12)) : (x: number): number => x
  const vals = items.map((it) => trans(Number(it.value)))
  const max = Math.max(...vals, 0)
  const min = v.log ? Math.min(...vals) : 0
  const width = (x: number): number => (max === min ? 100 : 6 + ((x - min) / (max - min)) * 94)
  const fmt = (x: number): string =>
    Math.abs(x) >= 1e5 || (Math.abs(x) < 1e-3 && x !== 0) ? x.toExponential(1) : String(Math.round(x * 1000) / 1000)
  return (
    '<div class="sc">' +
    items
      .map(
        (it, i) =>
          '<div class="sc-r"><span>' +
          esc(it.name) +
          '</span><span class="sc-bar"><i style="width:' +
          width(vals[i]).toFixed(1) +
          '%"></i></span><span class="sc-v">' +
          esc(it.label || fmt(Number(it.value)) + (v.unit ? " " + v.unit : "")) +
          "</span></div>"
      )
      .join("") +
    "</div>" +
    (v.log ? '<p class="hint">对数刻度：每长一截是十倍。</p>' : "")
  )
}

// 一步步翻 图里的东西带 data-step 翻到那一页才出来 带 data-say 的话翻过去就变淡
function stepsView(v: ViewBlock): string {
  const ss = arr<Record<string, unknown>>(v.steps)
    .filter((x) => x && (str(x.md) || str(x.say)))
    .slice(0, 16)
  const hasSvg = str(v.svg)
  const perPage = ss.length > 0 && ss.every((step) => str(step.svg))
  if (!ss.length || (!hasSvg && !perPage)) return drawView(v)
  // 模型只画了图层而没有把讲解写进图时，在图上方显示本步讲解
  const captions = ss.map((step, index) => {
    const svg = perPage ? String(step.svg) : String(v.svg)
    const embedded = new RegExp("data-say\\s*=\\s*['\"]" + (index + 1) + "['\"]").test(svg)
    return step.md || (embedded ? "" : step.say)
  })
  const says = captions.every((caption) => !caption)
  const frames = ss
    .map(
      (step, i) =>
        '<div class="st-frame' +
        (i ? "" : " on") +
        '">' +
        (perPage ? '<div class="st-slide">' + drawView({ ...v, svg: String(step.svg) }) + "</div>" : "") +
        (captions[i] ? '<div class="md st-cap">' + md(captions[i]) + "</div>" : "") +
        "</div>"
    )
    .join("")
  const dots = ss
    .map(
      (_, i) =>
        '<button type="button" class="st-dot' +
        (i ? "" : " on") +
        '" data-stgo="' +
        i +
        '" aria-label="第 ' +
        (i + 1) +
        ' 步"></button>'
    )
    .join("")
  return (
    '<div class="st ' + (perPage ? "has-slides" : "layer") +
    (!perPage && says ? " says" : "") +
    '">' +
    frames +
    (!perPage ? '<div class="st-pic">' + drawView(v, ss.length) + "</div>" : "") +
    '<div class="st-bar"><button type="button" class="btn sm" data-stmove="-1" disabled>上一步</button>' +
    '<span class="st-pages"><span class="st-count" aria-live="polite">1 / ' + ss.length + '</span><span class="st-dots">' +
    dots +
    '</span></span><button type="button" class="btn sm" data-stmove="1"' +
    (ss.length > 1 ? "" : " disabled") +
    ">下一步</button></div></div>"
  )
}

// 新旧图共用同一套排版，图例使用纯文本并保留对应步骤
function drawView(v: ViewBlock, total = 1): string {
  if (!str(v.svg)) return ""
  const drawing = prepareDrawing(v.svg, total)
  const svg = drawing?.svg.outerHTML || cleanSvg(v.svg)
  const legend = drawing?.legend.childElementCount ? drawing.legend.outerHTML : ""
  return svg ? '<div class="dw">' + svg + "</div>" + legend : ""
}

// 公式 显示 LaTeX 原文 下面解释每个符号
function formulaView(v: ViewBlock): string {
  return (
    '<div class="fm"><code>' +
    esc(v.tex) +
    "</code></div>" +
    (arr<Record<string, unknown>>(v.parts).length
      ? '<dl class="fm-parts">' +
        arr<Record<string, unknown>>(v.parts)
          .map((p) => "<div><dt>" + esc(p.sym) + "</dt><dd>" + esc(p.means) + "</dd></div>")
          .join("") +
        "</dl>"
      : "") +
    (v.read ? '<p class="v-bottom">' + esc(v.read) + "</p>" : "")
  )
}

// 画法表 按键名取
const RENDER: Record<string, (v: ViewBlock) => string> = {
  tree: treeView,
  web: webView,
  flow: flowView,
  compare: compareView,
  cause: causeView,
  analogy: analogyView,
  layers: layersView,
  instance: instanceView,
  timeline: timelineView,
  scale: scaleView,
  steps: stepsView,
  draw: drawView,
  formula: formulaView
}

// 一个 view 块整张图 带图题
export function viewHTML(v: ViewBlock, live = false): string {
  const draw = RENDER[v.kind]
  if (!draw) return ""
  let inner = ""
  try {
    inner = draw(v)
  } catch (error) {
    if (live) return ""
    console.warn("图没画出来", error)
    inner = '<p class="hint">这张图没画出来。</p>'
  }
  return (
    '<figure class="view-fig v-' +
    esc(v.kind) +
    '" aria-label="' +
    esc(v.alt || KINDS[v.kind]) +
    '">' +
    (v.title ? '<figcaption class="vt">' + esc(v.title) + "</figcaption>" : "") +
    inner +
    "</figure>"
  )
}

// 给一步步的图带上 key 页面重画后还能翻在原来那一页
export function withKey(html: string, key: string): string {
  return html.replace(/<div class="st(?: [^"]*)?">/, (matched) => matched.slice(0, -1) + ' data-key="' + esc(key) + '">')
}

// 图片地址 只认 media/ 下的文件
export function mediaSrc(src: unknown, slug: string): string {
  const name = String(src || "").replace(/^media\//, "")
  if (!/^media\/[^/]+$/.test(String(src || "")) || !slug) return ""
  return "/api/topic/" + encodeURIComponent(slug) + "/media/" + encodeURIComponent(name)
}

// 截图 一张张排着 点开看大图
export function shotsView(block: ImgBlock, slug: string): string {
  const items = arr<ImgItem>(block.items)
  const inner = items
    .map((item) => {
      const src = mediaSrc(item.src, slug)
      if (!src) return ""
      const caption = str(item.caption) ? "<figcaption>" + esc(item.caption) + "</figcaption>" : ""
      return (
        '<figure class="shot"><img src="' + src + '" alt="' + esc(item.caption || "") + '" loading="lazy" data-zoom>' + caption + "</figure>"
      )
    })
    .join("")
  return inner ? '<div class="shots">' + inner + "</div>" : ""
}

// 一块回答的内容：文字 图 截图 存档提示 折叠块
export function blockHTML(block: Block, key = "", slug = ""): string {
  if (!block) return ""
  if (block.t === "text") return '<div class="md a-text">' + md(block.md) + "</div>"
  if (block.t === "view") {
    if (key.startsWith("pending:") && (block.kind === "steps" || block.kind === "draw")) {
      // 单页 SVG 闭合时，整个步骤数组仍可能继续增长
      return '<div class="drawing-wait" role="status"><span class="status">正在绘图…</span></div>'
    }
    const html = viewHTML(block as ViewBlock)
    return block.kind === "steps" && key ? withKey(html, key) : html
  }
  if (block.t === "img") return shotsView(block as ImgBlock, slug)
  if (block.t === "saved") {
    const name = String(block.path).replace(/^\.?\/?files\//, "")
    const noteHtml = str(block.note) ? "<small>" + esc(block.note) + "</small>" : ""
    return (
      '<button type="button" class="saved" data-file="' +
      esc(name) +
      '">已存到资料：' +
      esc(name) +
      noteHtml +
      "</button>"
    )
  }
  if (block.t === "fold") {
    return (
      '<details class="fold' +
      (block.kind ? " fold-" + esc(block.kind) : "") +
      '" data-fold="' +
      esc(key) +
      '"><summary>' +
      esc(block.title) +
      '</summary><div class="md">' +
      md(block.md) +
      "</div></details>"
    )
  }
  return ""
}
