<script setup lang="ts">
// 右侧的备注栏：这一页的问答里长出来的备注 一张卡一张卡 对齐到它引用的那段文字

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"

import NoteCard from "@/components/NoteCard.vue"
import { useTopicStore } from "@/stores/topic"
import type { Anchor } from "@/types"
import { Draft, notesOfQa } from "@/utils/pages"

const store = useTopicStore()
const rail = ref<HTMLElement | null>(null)

// 这一页上的备注 按在原文里的先后
const notes = computed<{ t: string; anchor: Anchor }[]>(() => {
  const draft = store.draft as Draft | null
  const seen = new Set<string>()
  const out: { t: string; anchor: Anchor }[] = []
  for (const qa of store.pageList) {
    for (const note of notesOfQa(store.qas, draft, qa.id)) {
      if (seen.has(note.t)) continue
      seen.add(note.t)
      out.push(note)
    }
  }
  return out
})

// 卡片和卡片之间留的空
const GAP = 10

// 卡片对齐到引用的那段 挤在一起就往下让
function layout(): void {
  const box = rail.value
  const main = document.getElementById("main")
  if (!box || !main) return
  const cards = Array.from(box.querySelectorAll<HTMLElement>(".card"))
  for (const card of cards) {
    const body = card.querySelector<HTMLElement>(".card-body")
    if (body) body.classList.toggle("clip", body.scrollHeight > body.clientHeight + 2)
  }
  if (!cards.length || getComputedStyle(cards[0]).position !== "absolute") {
    for (const card of cards) card.style.top = ""
    return
  }
  // 视口坐标包含宽屏缩放，卡片的定位值使用缩放前的布局单位
  const zoom = box.offsetWidth ? box.getBoundingClientRect().width / box.offsetWidth : 1
  const base = box.getBoundingClientRect().top
  const items = cards
    .map((card) => {
      const t = card.dataset.t || ""
      const qa = card.dataset.qa || ""
      const anchorAt = main.querySelector<HTMLElement>('.cm[data-t="' + CSS.escape(t) + '"]')
      const sourceAt = main.querySelector<HTMLElement>('.qa[data-qa="' + CSS.escape(qa) + '"]')
      const target = anchorAt || sourceAt
      const top = target ? (target.getBoundingClientRect().top - base) / zoom - 8 : 0
      return { card, want: Math.min(top, box.clientHeight - card.offsetHeight), h: card.offsetHeight }
    })
    .sort((a, b) => a.want - b.want)
  const pos = items.map((item) => item.want)
  const current = items.findIndex((item) => item.card.dataset.t === store.active)
  if (current >= 0) {
    for (let i = current - 1; i >= 0; i--) pos[i] = Math.min(pos[i], pos[i + 1] - items[i].h - GAP)
  }
  for (let i = 0; i < items.length; i++) pos[i] = Math.max(pos[i], i ? pos[i - 1] + items[i - 1].h + GAP : 0)
  items.forEach((item, i) => {
    item.card.style.top = Math.round(pos[i]) + "px"
  })
  // 备注超过侧栏高度时只滚动备注区，确保当前输入框可以操作
  if (current >= 0 && !box.contains(document.activeElement)) {
    const top = pos[current]
    if (top < box.scrollTop || top + items[current].h > box.scrollTop + box.clientHeight) box.scrollTop = top
  }
}

// 一帧里只排一次
let frame = 0
function schedule(): void {
  if (frame) return
  frame = window.requestAnimationFrame(() => {
    frame = 0
    layout()
  })
}

// 尺寸变了要重排 卡片多了少了也要
let observer: ResizeObserver | null = null
let main: HTMLElement | null = null
onMounted(() => {
  observer = new ResizeObserver(schedule)
  const host = rail.value?.parentElement
  if (host) observer.observe(host)
  if (rail.value) observer.observe(rail.value)
  main = document.getElementById("main")
  main?.addEventListener("scroll", schedule, { passive: true })
  window.addEventListener("resize", schedule)
  schedule()
})

onBeforeUnmount(() => {
  observer?.disconnect()
  main?.removeEventListener("scroll", schedule)
  window.removeEventListener("resize", schedule)
  if (frame) window.cancelAnimationFrame(frame)
})

watch(
  () => [store.qas, store.page, store.active, store.pending, store.draft],
  async () => {
    await nextTick()
    schedule()
  },
  { deep: true }
)
</script>

<template>
  <aside id="rail" ref="rail" class="rail" aria-label="备注">
    <NoteCard v-for="note in notes" :key="note.t" :note="note" />
  </aside>
</template>
