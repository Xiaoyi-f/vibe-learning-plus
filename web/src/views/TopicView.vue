<script setup lang="ts">
// 学习页：中间看问答与提问 左边目录 右边备注 选中一段可以问可以标记

import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRoute } from "vue-router"

import BlockView from "@/components/BlockView.vue"
import BrandMark from "@/components/BrandMark.vue"
import LearnIcon from "@/components/LearnIcon.vue"
import ColorPop from "@/components/ColorPop.vue"
import FileModal from "@/components/FileModal.vue"
import MapView from "@/components/MapView.vue"
import NoteRail from "@/components/NoteRail.vue"
import QaCard from "@/components/QaCard.vue"
import RetellList from "@/components/RetellList.vue"
import StudyCompanion from "@/components/StudyCompanion.vue"
import ThreadHead from "@/components/ThreadHead.vue"
import TocNav from "@/components/TocNav.vue"
import VideoBox from "@/components/VideoBox.vue"
import { fetchRev } from "@/api"
import { useTopicStore } from "@/stores/topic"
import { useUiStore } from "@/stores/ui"
import type { Anchor, QA } from "@/types"
import { arr, str } from "@/utils/format"
import { courseOf, isLesson, lessonHead, linkTimes, nearLesson, PARTS } from "@/utils/course"
import { colorOf, Draft, pageLabel, pathTo, RT } from "@/utils/pages"

const route = useRoute()
const ui = useUiStore()
const store = useTopicStore()

const mainBox = ref<HTMLElement | null>(null)
const viewport = ref<HTMLElement | null>(null)

// 窄屏的备注排在正文下方，共用外层滚动区
function readingBox(): HTMLElement | null {
  const main = mainBox.value
  return main && getComputedStyle(main).overflowY === "auto" ? main : viewport.value
}
const composer = ref<HTMLTextAreaElement | null>(null)
// 输入内容始终归属当前项目和页面，切换页面时不回写上一页
const answer = computed({
  get: () => store.inputs[store.page] ?? "",
  set: (value: string) => store.setInput(store.page, value)
})
const loadFailed = ref(false)
const drawer = ref<HTMLDialogElement | null>(null)
const drawerOpen = ref(false)
const drawerNav = ref<InstanceType<typeof TocNav> | null>(null)
let version = 0
const loading = ref(true)
const mapOpen = ref(false)
const videoOpen = ref(false)
const videoAt = ref<number | null>(null)
const activePart = ref("")

// 选中一段后浮出的工具条
interface SelState {
  qaId: string
  where: "a" | "q"
  start: number
  end: number
  text: string
  full: string
  mark?: number
  x: number
  y: number
}
const sel = ref<SelState | null>(null)

// 这一页按顺序要画的东西
interface Row {
  kind: "part" | "qa" | "pending"
  key: string
  label?: string
  sub?: string
  qa?: QA
  asked?: boolean
}

// 课程那一集的信息
const lesson = computed(() => (store.page === "" && lessonRows.value ? lessonHead(store.topic) : null))

// 这一集分了几段
const parts = computed<string[]>(() => {
  if (!courseOf(store.topic)) return []
  const keys = new Set<string>()
  for (const qa of store.qas) {
    if (isLesson(qa) && qa.lesson && PARTS[qa.lesson.part]) keys.add(qa.lesson.part)
  }
  return Object.keys(PARTS).filter((key) => keys.has(key))
})

// 开头那一页上有没有课程笔记
const lessonRows = computed<boolean>(() => store.qas.some((qa) => !qa.thread && isLesson(qa)))

// 这一页的问答排成一行一行
const rows = computed<Row[]>(() => {
  const qs = store.pageList
  const pending = store.pendingHere
  const out: Row[] = []
  const lessons = store.page === "" && courseOf(store.topic) ? qs.filter(isLesson) : []
  if (!lessons.length) {
    for (const qa of qs) out.push({ kind: "qa", key: qa.id, qa })
    if (pending) out.push({ kind: "pending", key: "pending" })
    return out
  }
  // 课程：笔记按预习 学 复习三段排 在笔记旁边问的接在那一块后面
  const ids = new Set(lessons.map((qa) => qa.id))
  const after: Record<string, QA[]> = {}
  const loose: QA[] = []
  for (const qa of qs) {
    if (isLesson(qa)) continue
    if (qa.near && ids.has(qa.near)) {
      after[qa.near] = after[qa.near] || []
      after[qa.near].push(qa)
    } else loose.push(qa)
  }
  let part = ""
  for (const item of lessons) {
    const key = item.lesson && PARTS[item.lesson.part] ? item.lesson.part : ""
    if (key && key !== part) {
      part = key
      out.push({ kind: "part", key, label: PARTS[key][0], sub: PARTS[key][1] })
    }
    out.push({ kind: "qa", key: item.id, qa: item })
    for (const follow of after[item.id] || []) out.push({ kind: "qa", key: follow.id, qa: follow, asked: true })
    if (pending && pending.near === item.id) out.push({ kind: "pending", key: "pending", asked: true })
  }
  for (const qa of loose) out.push({ kind: "qa", key: qa.id, qa, asked: true })
  if (pending && !(pending.near && ids.has(pending.near))) out.push({ kind: "pending", key: "pending", asked: true })
  return out
})

// 这一页是怎么来的
const trail = computed(() => {
  const draft = store.draft as Draft | null
  return pathTo(store.qas, draft, store.page).map((t) => {
    const label = pageLabel(store.qas, draft, store.topic, t)
    return { t, label: t === RT ? label : "「" + label + "」", color: colorOf(store.qas, t) }
  })
})

// 开头那一页推荐的几个问题
const starters = computed<string[]>(() => arr(store.topic?.starters).filter(str))

// 这一集有没有视频
const hasVideo = computed<boolean>(() => !!courseOf(store.topic)?.video)

// 有没有复述可看
const showRetells = computed<boolean>(() => store.retells.some((t) => store.page === t || store.qas.some((qa) => qa.thread === t)))

// 地址里 # 后面记着停在哪一页 刷新后还回到那一页
function hashPage(): string {
  try {
    return new URLSearchParams(location.hash.replace(/^#/, "")).get("t") || ""
  } catch {
    return ""
  }
}

// 换页时把页码写进地址
function writeHash(t: string): void {
  const next = t ? "#t=" + encodeURIComponent(t) : location.pathname + location.search
  try {
    history.replaceState(history.state, "", next)
  } catch {
    // 写不了就算了
  }
}

// 拉一次整个项目 先记下这一刻的版本号再取数据 取的过程中有改动轮询会补上
async function boot(slug: string): Promise<void> {
  const id = ++version
  window.clearTimeout(timer)
  const target = hashPage()
  const hash = new URLSearchParams(location.hash.slice(1))
  loading.value = true
  loadFailed.value = false
  mapOpen.value = false
  videoOpen.value = false
  drawer.value?.close()
  for (const key of Object.keys(scrollMemo)) {
    delete scrollMemo[key]
  }
  const rev = await fetchRev(slug).catch(() => null)
  if (id !== version) {
    return
  }
  topicRev = rev?.topic
  docsRev = rev ? JSON.stringify(rev.docs) : ""
  try {
    await store.load(slug)
  } catch {
    if (id === version) {
      loading.value = false
      loadFailed.value = true
    }
    return
  }
  if (id !== version) {
    return
  }
  const qaId = hash.get("qa")
  const qa = store.qas.find((item) => item.id === qaId)
  const hasPage = target === RT || store.draft?.t === target || store.qas.some((item) => item.thread === target)
  store.page = qa ? (qa.thread ?? "") : hasPage ? target : ""
  await nextTick()
  loading.value = false
  await nextTick()
  if (id !== version) {
    return
  }
  syncAnswer()
  readingBox()?.scrollTo(0, 0)
  if (qa) {
    await navigate(store.page, qa.id, Number(hash.get("block") ?? -1))
  } else if (qaId || target !== store.page) {
    writeHash(store.page)
    store.say("没有找到原来的位置，已打开项目。")
  }
  // 先等 boot 记好版本号再开始轮询 免得把期间的改动漏掉
  if (id !== version) {
    return
  }
  timer = window.setTimeout(() => void poll(slug, id), 2000)
  const first = ui.first
  if (first?.slug === slug) {
    ui.first = null
    ui.lastQuestion = ""
    if (!store.qas.length && !store.page) {
      void store.ask(first.question, { t: "" })
    }
  }
}

// 输入框跟着页面走 回填这一页没发出去的字
function syncAnswer(): void {
  void nextTick(autosize)
}

// 打的字记在这一页的草稿里 换页回来还在
// 停掉回答后问题会放回草稿 输入框跟着显示出来
watch(answer, syncAnswer)

// 学习目录和首页的收藏使用相同的定位逻辑
async function navigate(page: string, qaId?: string, block = -1): Promise<void> {
  drawer.value?.close()
  mapOpen.value = false
  store.goPage(page)
  await nextTick()
  if (!qaId) {
    return
  }
  const qa = document.getElementById("qa-" + qaId)
  const el = qa?.querySelectorAll<HTMLElement>(".blk")[block] ?? qa
  if (el) {
    el.scrollIntoView({ block: "center" })
    el.classList.remove("flash")
    void el.offsetWidth
    el.classList.add("flash")
  }
}

// 窄屏使用原生对话框提供焦点管理和退出键
async function openDrawer(): Promise<void> {
  drawerOpen.value = true
  await nextTick()
  drawer.value?.showModal()
  drawerNav.value?.focusSearch()
}

// 输入框跟着内容长高
function autosize(): void {
  const el = composer.value
  if (!el) return
  el.style.height = "auto"
  el.style.height = Math.min(el.scrollHeight, 160) + "px"
}

// 发问题 课程那一集里问的是正在看的哪一块笔记
async function send(): Promise<void> {
  const question = answer.value.trim()
  if (!question) return
  if (store.pending) {
    store.say("上一个问题还在回答，等它答完。")
    return
  }
  const near = store.page === "" && courseOf(store.topic) ? nearLesson(readingBox(), mainBox.value, store.topic) : null
  answer.value = ""
  await store.ask(question, { t: store.page, near: near || undefined })
}

// 回车发送 Shift 回车换行
function onKeydown(event: KeyboardEvent): void {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void send()
  }
}

// 直接问一个推荐问题
async function askStarter(question: string): Promise<void> {
  if (store.pending) return
  await store.ask(question, { t: "" })
}

// 一段文字在容器文字里的位置
function textOffset(root: Node, node: Node, offset: number): number {
  const range = document.createRange()
  range.setStart(root, 0)
  range.setEnd(node, offset)
  return range.toString().length
}

// 选中的范围去掉两头的空白
function trimRange(full: string, start: number, end: number): [number, number] {
  let from = Math.min(start, end)
  let to = Math.max(start, end)
  while (from < to && /\s/.test(full[from])) from++
  while (to > from && /\s/.test(full[to - 1])) to--
  return [from, to]
}

// 选中的是回答或问题里的哪一段
function selectionInfo(): SelState | null {
  const selection = window.getSelection()
  if (!selection || selection.isCollapsed || !selection.rangeCount) return null
  const range = selection.getRangeAt(0)
  const at = (node: Node): HTMLElement | null => {
    const element = node.nodeType === Node.ELEMENT_NODE ? (node as HTMLElement) : node.parentElement
    return element ? element.closest<HTMLElement>("#main .qa[data-qa] .a, #main .qa[data-qa] .q") : null
  }
  const startRoot = at(range.startContainer)
  const endRoot = at(range.endContainer)
  if (!startRoot || startRoot !== endRoot) return null
  const article = startRoot.closest<HTMLElement>(".qa")
  const qaId = article?.dataset.qa || ""
  const text = selection.toString().trim()
  if (!qaId || !text) return null
  const rect = range.getBoundingClientRect()
  return {
    qaId,
    where: startRoot.classList.contains("q") ? "q" : "a",
    start: textOffset(startRoot, range.startContainer, range.startOffset),
    end: textOffset(startRoot, range.endContainer, range.endOffset),
    text,
    full: startRoot.textContent || "",
    x: rect.left + rect.width / 2,
    y: rect.top
  }
}

// 鼠标松开看有没有选中一段
function checkSelection(): void {
  sel.value = selectionInfo()
}

// 关掉工具条 把选中的也去掉
function clearSel(): void {
  sel.value = null
  window.getSelection()?.removeAllRanges()
}

// 就着选中的这段话开一条备注
async function askNote(): Promise<void> {
  const current = sel.value
  if (!current || current.where !== "a") return
  const [from, to] = trimRange(current.full, current.start, current.end)
  if (to <= from) return
  store.startNote(current.qaId, { qa: current.qaId, start: from, end: to, text: current.full.slice(from, to) } as Anchor)
  clearSel()
  await nextTick()
  const key = store.draft ? store.draft.t : ""
  const input = document.querySelector<HTMLTextAreaElement>('.card-input[data-t="' + CSS.escape(key) + '"]')
  input?.scrollIntoView({ block: "nearest" })
  input?.focus({ preventScroll: true })
}

// 把选中的一段标下来
async function markSel(): Promise<void> {
  const current = sel.value
  if (!current) return
  const [from, to] = trimRange(current.full, current.start, current.end)
  if (to <= from) return
  store.addMark(current.qaId, current.where, from, to, current.full)
  clearSel()
}

// 取消标出来的那一段
async function unmarkSel(): Promise<void> {
  const current = sel.value
  if (!current || current.mark == null) return
  store.removeMark(current.qaId, current.where, current.mark)
  clearSel()
}

// 鼠标松开时别把工具条上的点击也当成选区
function onMouseUp(event: MouseEvent): void {
  const target = event.target instanceof Element ? event.target : null
  if (target && target.closest(".selbar")) return
  if (sel.value && target && target.closest("#main .hl") && window.getSelection()?.isCollapsed) return
  window.setTimeout(checkSelection, 0)
}

// 滚到哪一段 顶栏的哪一段亮
function markPart(): void {
  if (!parts.value.length) return
  if (store.page) {
    activePart.value = ""
    return
  }
  const box = readingBox()
  if (!box) return
  const line = box.getBoundingClientRect().top + 140
  let on = ""
  for (const el of Array.from(mainBox.value?.querySelectorAll<HTMLElement>(".part") || [])) {
    if (el.getBoundingClientRect().top <= line) on = el.id.slice(5)
  }
  if (!on && mainBox.value?.querySelector(".part")) on = parts.value[0]
  activePart.value = on
}

// 点在顶栏的某一段
async function goPart(key: string): Promise<void> {
  if (store.page) {
    store.goPage("")
    await nextTick()
  }
  const el = document.getElementById("part-" + key)
  if (el) el.scrollIntoView({ block: "start" })
  activePart.value = key
}

// 点时间点开视频 跳过去
function openVideo(sec: number | null): void {
  if (!hasVideo.value) return
  videoAt.value = sec
  videoOpen.value = true
}

// 顶栏的视频按钮
function toggleVideo(): void {
  if (videoOpen.value) videoOpen.value = false
  else openVideo(null)
}

// 点页面里的东西：资料 大图 时间 颜色 标记 锚点
function onRootClick(event: MouseEvent): void {
  const target = event.target instanceof Element ? (event.target as HTMLElement) : null
  if (!target) return
  if (target.closest(".cpop")) return
  const file = target.closest<HTMLElement>("[data-file]")
  if (file) {
    void store.openFile(file.dataset.file || "")
    return
  }
  const zoom = target.closest<HTMLImageElement>("img[data-zoom]")
  if (zoom) {
    store.zoomSrc = zoom.getAttribute("src") || ""
    return
  }
  const stamp = target.closest<HTMLElement>(".ts")
  if (stamp && (window.getSelection()?.isCollapsed ?? true)) {
    event.preventDefault()
    openVideo(Number(stamp.dataset.ts || 0))
    return
  }
  const pick = target.closest<HTMLElement>("[data-cpick]")
  if (pick) {
    store.cpopT = pick.dataset.cpick || ""
    return
  }
  if (store.cpopT) store.cpopT = ""
  const collapsed = window.getSelection()?.isCollapsed ?? true
  if (!collapsed) return
  const anchor = target.closest<HTMLElement>("#main .cm")
  if (anchor) {
    const note = anchor.dataset.t || ""
    if (store.draft && store.draft.t !== note) store.dropDraft()
    store.activate(note)
    if (readingBox() === viewport.value) {
      store.goPage(note)
    }
    return
  }
  const mark = target.closest<HTMLElement>("#main .hl")
  if (mark) {
    const article = mark.closest<HTMLElement>(".qa")
    const qaId = article?.dataset.qa || ""
    const where: "a" | "q" = mark.dataset.in === "q" ? "q" : "a"
    const index = Number(mark.dataset.m)
    const qa = store.qas.find((item) => item.id === qaId)
    const list = qa ? qa[where === "q" ? "qmarks" : "marks"] : undefined
    const item = list ? list[index] : undefined
    const rootEl = article?.querySelector<HTMLElement>(where === "q" ? ".q" : ".a")
    if (qa && item && rootEl) {
      const rect = mark.getBoundingClientRect()
      sel.value = {
        qaId,
        where,
        start: item.start,
        end: item.end,
        text: item.text,
        full: rootEl.textContent || "",
        mark: index,
        x: rect.left + rect.width / 2,
        y: rect.top
      }
    }
    return
  }
  if (target.closest("#main")) {
    if (!store.dropDraft()) store.activate("")
  }
}

// 滚动时关掉色盘 顶栏的段跟着亮
let partFrame = 0
function onScroll(): void {
  sel.value = null
  if (store.cpopT) store.cpopT = ""
  if (partFrame) return
  partFrame = window.requestAnimationFrame(() => {
    partFrame = 0
    markPart()
  })
}

// 每跳一页记着滚到哪 换页后回到原来的地方
const scrollMemo: Record<string, number> = {}
watch(
  () => store.page,
  async (next, prev) => {
    if (loading.value) {
      return
    }
    sel.value = null
    if (prev != null) scrollMemo[prev] = readingBox()?.scrollTop ?? 0
    writeHash(next)
    syncAnswer()
    await nextTick()
    readingBox()?.scrollTo(0, scrollMemo[next] || 0)
    markPart()
  }
)

// 发送后只滚到问题一次，阅读中不跟着每个字移动
watch(() => store.pendingHere, async (item) => {
  if (item) {
    await nextTick()
    mainBox.value?.querySelector(".live")?.scrollIntoView({ block: "start" })
  }
})

// 问答变了以后把时间点变成能点的链接
watch(
  () => [store.qas, store.page, store.topic],
  async () => {
    await nextTick()
    linkTimes(mainBox.value, store.topic)
    markPart()
  },
  { deep: true }
)

// 思考过程一直变长 跟着滚到最新的一句
watch(
  () => store.pending?.think,
  async () => {
    await nextTick()
    const box = document.querySelector<HTMLElement>(".think")
    if (box && box.scrollHeight > box.clientHeight) box.scrollTop = box.scrollHeight
  }
)

// 每隔两秒问一次服务端 哪些变了
let timer = 0
let topicRev: number | undefined
let docsRev = ""
async function poll(slug: string, id: number): Promise<void> {
  if (id !== version) {
    return
  }
  try {
    const rev = await fetchRev(slug)
    if (id !== version) {
      return
    }
    // 回答期间也取新标题，问答版本等回答结束再合并
    if (rev.topic !== topicRev) {
      await store.reloadTopic()
      if (id !== version) {
        return
      }
      topicRev = rev.topic
    }
    const snapshot = JSON.stringify(rev.docs)
    if (snapshot !== docsRev && !store.pending) {
      await store.reloadQas()
      if (id === version && !store.pending) {
        docsRev = snapshot
      }
    }
  } catch {
    // 服务还没起来 下一轮再试
  }
  if (id === version) {
    timer = window.setTimeout(() => void poll(slug, id), 2000)
  }
}

watch(
  () => route.params.slug,
  (slug) => {
    if (slug) {
      void boot(String(slug))
    }
  },
  { immediate: true }
)

// 退出地图，保留正在编辑的内容
function onEscape(event: KeyboardEvent): void {
  if (event.key === "Escape" && !store.fileView && !store.zoomSrc && !store.cpopT) {
    mapOpen.value = false
    sel.value = null
  }
}

onMounted(() => {
  window.addEventListener("mouseup", onMouseUp)
  window.addEventListener("keydown", onEscape)
})

onBeforeUnmount(() => {
  version++
  window.clearTimeout(timer)
  window.removeEventListener("keydown", onEscape)
  window.removeEventListener("mouseup", onMouseUp)
  if (partFrame) window.cancelAnimationFrame(partFrame)
  store.stop()
})
</script>

<template>
  <div class="app" @click="onRootClick">
    <header class="top">
      <router-link class="home" to="/" title="返回首页" aria-label="返回首页">
        <BrandMark />
      </router-link>
      <button v-if="store.qas.length" type="button" class="btn nav-toggle" aria-label="打开学习目录" @click="openDrawer">
        <LearnIcon name="menu" />
      </button>
      <nav class="crumbs" aria-label="在哪一页">
        <button type="button" class="crumb" title="回到开头那一页" @click="store.goPage('')">
          {{ loadFailed ? "打开失败" : loading ? "正在打开…" : store.topic?.title }}
        </button>
        <template v-if="store.page">
          <span class="crumb-sep" aria-hidden="true">›</span>
          <span class="crumb-up">{{ pageLabel(store.qas, store.draft, store.topic, store.page) }}</span>
        </template>
      </nav>
      <nav v-if="parts.length" class="parts-nav" aria-label="这一集分几段">
        <button
          v-for="key in parts"
          :key="key"
          type="button"
          :class="{ on: activePart === key }"
          @click="goPart(key)"
        >
          {{ PARTS[key][0] }}
        </button>
      </nav>
      <button v-if="hasVideo" type="button" class="btn" :class="{ on: videoOpen }" @click="toggleVideo">视频</button>
      <button
        v-if="store.qas.length && showRetells"
        type="button"
        class="btn"
        :class="{ on: store.page === RT }"
        @click="navigate(RT)"
      >
        复述
      </button>
      <button
        v-if="store.qas.length"
        type="button"
        class="btn map-toggle"
        :class="{ on: mapOpen }"
        :aria-expanded="mapOpen"
        :aria-label="mapOpen ? '返回' : '地图'"
        :title="mapOpen ? '返回学习页' : '所有页和问题画成一张地图'"
        @click="mapOpen = !mapOpen"
      >
        <LearnIcon :name="mapOpen ? 'back' : 'map'" /><span>{{ mapOpen ? "返回" : "地图" }}</span>
      </button>
      <span v-if="store.topic?.preparing" class="status">正在起标题、写底稿</span>
    </header>

    <section class="view" aria-label="问答">
      <div ref="viewport" class="scroll" :inert="mapOpen" @scroll.passive="onScroll">
        <div class="grid">
          <TocNav v-if="store.qas.length && !loading" @navigate="navigate" />

          <main id="main" ref="mainBox" class="main" @scroll.passive="onScroll">
            <nav v-if="store.page" class="trail inline" aria-label="这一页是怎么来的">
              <p class="trail-h">这一页是怎么来的</p>
              <ol>
                <li>
                  <button type="button" class="trail-i" :title="store.topic?.title || ''" @click="store.goPage('')">
                    <span>{{ store.topic?.title }}</span>
                  </button>
                </li>
                <li
                  v-for="item in trail"
                  :key="item.t"
                  :class="{ now: store.page === item.t }"
                  :data-tag="item.color || undefined"
                >
                  <span v-if="store.page === item.t" class="trail-i" :title="item.label">
                    <span>{{ item.label }}</span>
                  </span>
                  <button v-else type="button" class="trail-i" :title="item.label" @click="store.goPage(item.t)">
                    <span>{{ item.label }}</span>
                  </button>
                </li>
              </ol>
            </nav>

            <p v-if="loading" class="status" role="status">正在打开这一页…</p>
            <div v-else-if="loadFailed" class="load-error" role="alert">
              <p>暂时无法打开这个项目</p>
              <button type="button" class="btn primary" @click="boot(String(route.params.slug))">重新加载</button>
              <router-link class="btn" to="/">返回首页</router-link>
            </div>

            <RetellList v-else-if="store.page === RT" />

            <template v-else>
              <header v-if="lesson" class="lesson-head">
                <p v-if="lesson.where" class="lh-course">{{ lesson.where }}</p>
                <h1>{{ lesson.title }}</h1>
                <p v-if="lesson.meta.length" class="lh-meta">
                  <span v-for="(item, index) in lesson.meta" :key="index">{{ item }}</span>
                </p>
              </header>

              <ThreadHead v-if="store.page" />

              <p
                v-if="store.onRetellPage && !store.pageList.length && !store.pendingHere && store.draft"
                class="hint"
              >
                用你自己的话把这个回答讲一遍，AI 会把你脑子里的模型画出来，和正确的比对，把想错的地方改过来。
              </p>

              <section v-if="!store.qas.length && !store.page && !store.pendingHere" class="empty">
                <h1>{{ store.topic?.title }}</h1>
                <p v-if="store.topic?.scope" class="lead">{{ store.topic.scope }}</p>
                <div v-if="starters.length" class="starters">
                  <button v-for="q in starters" :key="q" type="button" class="fq" :disabled="!!store.pending" @click="askStarter(q)">
                    {{ q }}
                  </button>
                </div>
              </section>

              <template v-for="row in rows" :key="row.key">
                <h2 v-if="row.kind === 'part'" :id="'part-' + row.key" class="part">
                  {{ row.label }}<small>{{ row.sub }}</small>
                </h2>
                <QaCard
                  v-else-if="row.kind === 'qa' && row.qa"
                  :qa="row.qa"
                  :in-retell="store.onRetellPage"
                />
                <article
                  v-else-if="row.kind === 'pending' && store.pending"
                  class="qa live"
                  :class="{ asked: row.asked }"
                >
                  <div class="q">{{ store.pending.q }}</div>
                  <div class="a">
                    <div v-if="store.pending.think" class="think">
                      <span class="think-tag">{{ store.pending.text ? "想过" : "在想" }}</span>
                      <span class="think-text">{{ store.pending.think }}</span>
                    </div>
                    <p v-if="store.pending.status" class="status">{{ store.pending.status }}</p>
                    <BlockView
                      v-for="(block, index) in store.pending.blocks"
                      :key="'p' + index"
                      :block="block"
                      qa-id="pending"
                      :index="index"
                      live
                    />
                    <p
                      v-if="!store.pending.blocks.length && !store.pending.status && !store.pending.think"
                      class="status"
                    >
                      正在想
                    </p>
                  </div>
                </article>
              </template>
            </template>
          </main>

          <div v-if="!loading && !loadFailed" class="study-side">
            <StudyCompanion />
            <NoteRail />
          </div>
        </div>
      </div>

      <footer v-if="store.page !== RT && !loading && !loadFailed" class="composer" :inert="mapOpen">
        <div class="grid">
          <div class="composer-in">
            <div class="ask-row">
              <textarea
                id="ask-input"
                :aria-label="store.onRetellPage ? '复述' : '提问'"
                ref="composer"
                v-model="answer"
                rows="1"
                :placeholder="store.onRetellPage ? '用你自己的话讲一遍…' : store.page ? '在这一页接着问' : '想到什么就问'"
                @input="autosize"
                @keydown="onKeydown"
              ></textarea>
              <button v-if="store.pending" type="button" class="send stop" aria-label="停下" @click="store.stop()">
                <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
                  <rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" />
                </svg>
              </button>
              <button
                v-else
                type="button"
                class="send"
                :disabled="!answer.trim()"
                aria-label="问"
                @click="send"
              >
                <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
                  <path
                    d="M12 19V5M5.5 11.5 12 5l6.5 6.5"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.2"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                  />
                </svg>
              </button>
            </div>
          </div>
        </div>
      </footer>

      <MapView :open="mapOpen" @close="mapOpen = false" />
    </section>

    <dialog ref="drawer" class="nav-dialog" aria-label="学习目录" @close="drawerOpen = false" @click.self="drawer?.close()">
      <button type="button" class="btn sm" aria-label="关闭学习目录" @click="drawer?.close()">
        <LearnIcon name="close" />
      </button>
      <TocNav v-if="drawerOpen && store.qas.length" ref="drawerNav" @navigate="navigate" />
    </dialog>

    <div
      v-if="sel"
      class="selbar"
      role="toolbar"
      aria-label="选中的这段"
      :style="{ left: 'clamp(84px, ' + sel.x + 'px, 100vw - 84px)', top: Math.max(54, sel.y - 8) + 'px' }"
      @mousedown.prevent
      @click.stop
    >
      <button v-if="sel.where === 'a' && sel.mark == null" type="button" @click="askNote">追问</button>
      <button v-if="sel.mark == null" type="button" @click="markSel">标记</button>
      <button v-else type="button" @click="unmarkSel">取消标记</button>
    </div>

    <ColorPop />
    <FileModal />
    <VideoBox :open="videoOpen" :at="videoAt" @close="videoOpen = false" />

    <p v-if="store.toast" class="toast" role="status">{{ store.toast }}</p>
  </div>
</template>
