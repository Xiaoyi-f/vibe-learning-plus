<script setup lang="ts">
// 课程的视频：浮在右下角 点文字里的时间就打开跳到那里 关掉再打开从上次看到的地方接着

import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"

import { useTopicStore } from "@/stores/topic"
import { courseOf } from "@/utils/course"

const props = defineProps<{ open: boolean; at: number | null }>()
const emit = defineEmits<{ (event: "close"): void }>()

const store = useTopicStore()
const box = ref<HTMLElement | null>(null)
const head = ref<HTMLElement | null>(null)
const video = ref<HTMLVideoElement | null>(null)
const big = ref(false)
const pos = ref<{ left: number; top: number } | null>(null)

// 上次看到哪 按项目分开存
const key = (): string => "vl:" + store.slug + ":vt"

// 读上次看到的地方
function savedAt(): number {
  try {
    return Number(localStorage.getItem(key()) || 0) || 0
  } catch {
    return 0
  }
}

// 记下看到哪
function remember(at: number): void {
  try {
    localStorage.setItem(key(), String(at))
  } catch {
    // 存不了就算了
  }
}

// 视频地址
const src = (): string => "/api/topic/" + encodeURIComponent(store.slug) + "/video"

// 有没有视频
const hasVideo = (): boolean => !!courseOf(store.topic)?.video

// 打开时跳到指定位置 没指定就从上次的地方接着
let lastSaved = 0
function seek(): void {
  const el = video.value
  if (!el) return
  const want = props.at != null ? props.at : savedAt()
  const go = (): void => {
    try {
      el.currentTime = want
    } catch {
      // 还不能跳
    }
    if (props.at != null) void el.play().catch(() => undefined)
  }
  if (el.readyState >= 1) go()
  else el.addEventListener("loadedmetadata", go, { once: true })
}

// 拖到哪了
let drag: { dx: number; dy: number } | null = null
function onDown(event: PointerEvent): void {
  const el = box.value
  if (!el || event.button !== 0) return
  if ((event.target as HTMLElement | null)?.closest("button")) return
  const rect = el.getBoundingClientRect()
  drag = { dx: event.clientX - rect.left, dy: event.clientY - rect.top }
  pos.value = { left: rect.left, top: rect.top }
  try {
    head.value?.setPointerCapture(event.pointerId)
  } catch {
    // 拿不到也能拖
  }
}

// 拖的时候跟着走
function onMove(event: PointerEvent): void {
  const el = box.value
  if (!drag || !el) return
  pos.value = { left: event.clientX - drag.dx, top: event.clientY - drag.dy }
  keepIn()
}

// 松手
function onUp(): void {
  drag = null
}

// 别跑出窗口
function keepIn(): void {
  const el = box.value
  const now = pos.value
  if (!el || !now) return
  const rect = el.getBoundingClientRect()
  pos.value = {
    left: Math.max(8, Math.min(window.innerWidth - rect.width - 8, now.left)),
    top: Math.max(8, Math.min(window.innerHeight - rect.height - 8, now.top))
  }
}

// 关掉视频
function close(): void {
  video.value?.pause()
  emit("close")
}

// 放大 缩小
function toggleSize(): void {
  big.value = !big.value
  nextTick(keepIn)
}

// 播放推进时记下看到哪 三秒记一次就够
function onTime(event: Event): void {
  const at = (event.target as HTMLVideoElement).currentTime
  if (Date.now() - lastSaved > 3000) {
    lastSaved = Date.now()
    remember(at)
  }
}

// 暂停时也记一下
function onPause(event: Event): void {
  remember((event.target as HTMLVideoElement).currentTime)
}

watch(
  () => [props.open, props.at],
  async ([open]) => {
    if (!open) {
      video.value?.pause()
      return
    }
    await nextTick()
    seek()
  }
)

onMounted(() => window.addEventListener("resize", keepIn))
onBeforeUnmount(() => {
  window.removeEventListener("resize", keepIn)
  video.value?.pause()
})
</script>

<template>
  <div
    v-if="open && hasVideo()"
    ref="box"
    class="vid"
    :class="{ big }"
    :style="pos ? { left: pos.left + 'px', top: pos.top + 'px', right: 'auto', bottom: 'auto' } : undefined"
  >
    <div ref="head" class="vid-head" @pointerdown="onDown" @pointermove="onMove" @pointerup="onUp" @pointercancel="onUp">
      <b>{{ store.topic?.title || "视频" }}</b>
      <button type="button" class="btn sm" @click="toggleSize">{{ big ? "缩小" : "放大" }}</button>
      <button type="button" class="btn sm" @click="close">关闭</button>
    </div>
    <video
      ref="video"
      :src="src()"
      controls
      preload="none"
      playsinline
      @timeupdate="onTime"
      @pause="onPause"
    ></video>
  </div>
</template>
