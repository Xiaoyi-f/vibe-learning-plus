<script setup lang="ts">
// 地图：一页一块 从左往右长 从回答里另开的备注从那一行往右分出去 接到下一列

import { computed, nextTick, ref } from "vue"

import { useTopicStore } from "@/stores/topic"
import type { MarkItem } from "@/types"
import { arr, esc, plain, short } from "@/utils/format"
import { anchorOf, colorOf, Draft, headOf, notesOfQa, pageQAs, RT } from "@/utils/pages"

const props = defineProps<{ open: boolean }>()
const emit = defineEmits<{ (event: "close"): void }>()

const store = useTopicStore()
const scroll = ref<HTMLElement | null>(null)

// 块宽 列间空 块顶一行高 一个问题一行高 标记宽高 上下块间空 连线拐角
const BW = 240
const GX = 48
const HH = 40
const RH = 46
const MW = 170
const MH = 30
const GY = 14
const R = 8

// 第 d 列的左边界
const colX = (d: number): number => d * (BW + GX)

// 颜色属性
const tagAttr = (t: string): string => {
  const color = colorOf(store.qas, t)
  return color ? ' data-tag="' + color + '"' : ""
}

// 画一整张地图
interface MapGraph {
  html: string
  paths: string
  width: number
  height: number
}

function build(): MapGraph {
  const draft = store.draft as Draft | null
  let html = ""
  let paths = ""
  let width = BW
  const block = (t: string, d: number, top: number): number => {
    const qs = pageQAs(store.qas, t)
    const x = colX(d)
    const an = t ? anchorOf(store.qas, draft, t) : null
    width = Math.max(width, x + BW)
    html +=
      '<div class="mblock' +
      (t ? "" : " mb-root") +
      (t === store.page ? " cur" : "") +
      '" data-t="' +
      esc(t) +
      '"' +
      tagAttr(t) +
      ' style="left:' +
      x +
      "px;top:" +
      top +
      "px;width:" +
      BW +
      'px">' +
      '<button type="button" class="mb-h" data-go="' +
      esc(t) +
      '" title="' +
      esc(t ? (an ? an.text : "") : store.topic?.title || "") +
      '" style="height:' +
      HH +
      'px"><span>' +
      esc(t ? "「" + plain(an ? an.text : "") + "」" : store.topic?.title || "") +
      "</span></button>" +
      qs
        .map(
          (q) =>
            '<button type="button" class="mb-q" data-go="' +
            esc(t) +
            '" data-qa="' +
            esc(q.id) +
            '" title="' +
            esc(q.q) +
            '" style="height:' +
            RH +
            'px"><span>' +
            esc(q.q) +
            "</span></button>"
        )
        .join("") +
      "</div>"
    if (t && headOf(store.qas, t)) {
      const color = colorOf(store.qas, t)
      html +=
        '<button type="button" class="mcpick" data-cpick="' +
        esc(t) +
        '"' +
        (color ? ' data-tag="' + color + '"' : "") +
        ' title="给这一页标颜色" aria-label="给这一页标颜色" style="left:' +
        (x + BW - 26) +
        "px;top:" +
        (top + (HH - 18) / 2) +
        'px"></button>'
    }
    let cursor = top
    qs.forEach((q, i) => {
      interface Kid {
        at?: number
        mark?: MarkItem
        i?: number
        w?: string
        t?: string
      }
      const rest: Kid[] = arr<MarkItem>(q.marks)
        .map((mark, j): Kid => ({ at: mark.start, mark, i: j, w: "a" }))
        .concat(
          notesOfQa(store.qas, draft, q.id)
            .filter((note) => pageQAs(store.qas, note.t).length > 0)
            .map((note): Kid => ({ at: note.anchor.start, t: note.t }))
        )
        .sort((a, b) => Number(a.at) - Number(b.at))
      const kids: Kid[] = arr<MarkItem>(q.qmarks)
        .map((mark, j): Kid => ({ mark, i: j, w: "q" }))
        .concat(rest)
      if (!kids.length) return
      const mid = top + HH + i * RH + RH / 2
      const kx = colX(d + 1)
      const tx = x + BW + GX / 2
      const ys: { y: number; kid: Kid }[] = []
      for (const kid of kids) {
        const offset = kid.mark ? MH / 2 : HH / 2
        const kt = Math.max(cursor, mid - offset)
        let bottom: number
        if (kid.mark) {
          html +=
            '<button type="button" class="mn mmark" data-go="' +
            esc(t) +
            '" data-qa="' +
            esc(q.id) +
            '" data-mark="' +
            kid.i +
            '" data-in="' +
            esc(kid.w) +
            '" title="' +
            esc(kid.mark.text) +
            '" style="left:' +
            kx +
            "px;top:" +
            kt +
            "px;width:" +
            MW +
            "px;height:" +
            MH +
            'px"><span>' +
            esc(short(kid.mark.text, 40)) +
            "</span></button>"
          width = Math.max(width, kx + MW)
          bottom = kt + MH
        } else {
          bottom = block(String(kid.t), d + 1, kt)
        }
        ys.push({ y: kt + offset, kid })
        cursor = bottom + GY
      }
      const last = ys[ys.length - 1].y
      paths +=
        '<path d="M' +
        (x + BW) +
        " " +
        mid +
        " H" +
        tx +
        (last > mid ? " V" + (last - R) : "") +
        '"/>'
      for (const item of ys) {
        const kid = item.kid
        const to = kid.mark ? "m:" + q.id + ":" + kid.w + ":" + kid.i : "t:" + kid.t
        paths +=
          "<path" +
          (kid.mark ? ' class="pm"' : "") +
          ' data-from="' +
          esc(q.id) +
          '" data-to="' +
          esc(to) +
          '" d="' +
          (item.y > mid
            ? "M" + tx + " " + (item.y - R) + " Q" + tx + " " + item.y + "," + (tx + R) + " " + item.y
            : "M" + tx + " " + item.y) +
          " H" +
          kx +
          '"/>'
      }
    })
    return cursor
  }
  const height = block("", 0, 0)
  return { html, paths, width, height }
}

// 打开或问答变了就重画
const graph = computed<MapGraph | null>(() => (props.open ? build() : null))

// 点地图里的东西：色盘 或者跳到那一页那个问题
async function onClick(event: MouseEvent): Promise<void> {
  const target = event.target as HTMLElement | null
  if (!target) return
  const pick = target.closest<HTMLElement>("[data-cpick]")
  if (pick) {
    store.cpopT = pick.dataset.cpick || ""
    return
  }
  const go = target.closest<HTMLElement>("[data-go]")
  if (!go) return
  const t = go.dataset.go || ""
  emit("close")
  await nextTick()
  store.goPage(t)
  const qa = go.dataset.qa
  if (qa) {
    await nextTick()
    const el = document.getElementById("qa-" + qa)
    if (el) {
      el.scrollIntoView({ block: "start" })
      el.classList.remove("flash")
      void el.offsetWidth
      el.classList.add("flash")
    }
  }
}

// 按住右键拖动地图
let pan: { x: number; y: number; left: number; top: number } | null = null
function onDown(event: PointerEvent): void {
  if (event.button !== 2) return
  const box = scroll.value
  if (!box) return
  event.preventDefault()
  pan = { x: event.clientX, y: event.clientY, left: box.scrollLeft, top: box.scrollTop }
  box.classList.add("panning")
  try {
    box.setPointerCapture(event.pointerId)
  } catch {
    // 拿不到也能拖
  }
}

// 拖动中
function onMove(event: PointerEvent): void {
  const box = scroll.value
  if (!pan || !box) return
  if (!(event.buttons & 2)) {
    stopPan()
    return
  }
  box.scrollLeft = pan.left - (event.clientX - pan.x)
  box.scrollTop = pan.top - (event.clientY - pan.y)
}

// 松开
function stopPan(): void {
  pan = null
  scroll.value?.classList.remove("panning")
}
</script>

<template>
  <div v-if="open" class="mapview">
    <div class="map-head">
      <b>地图</b>
    </div>
    <div
      ref="scroll"
      class="map-scroll"
      @click="onClick"
      @scroll="store.cpopT = ''"
      @contextmenu.prevent
      @pointerdown="onDown"
      @pointermove="onMove"
      @pointerup="stopPan"
      @pointercancel="stopPan"
    >
      <div v-if="graph" class="mm" :style="{ width: graph.width + 'px', height: graph.height + 'px' }">
        <svg :width="graph.width" :height="graph.height" aria-hidden="true" v-html="graph.paths"></svg>
        <div v-html="graph.html"></div>
      </div>
      <p v-else class="hint">还没有问题。</p>
    </div>
  </div>
</template>
