<script setup lang="ts">
// 一块回答 文字或图 图交给 views.ts 输出 这里只管挂上去后处理

import { computed, nextTick, onMounted, ref, watch } from "vue"

import { useTopicStore } from "@/stores/topic"
import type { Block } from "@/types"
import { applySteps, fixDrawings, setStep, stepOf } from "@/utils/svg"
import { blockHTML } from "@/utils/views"

const props = defineProps<{
  block: Block
  qaId: string
  index: number
  live?: boolean
}>()

const store = useTopicStore()
const root = ref<HTMLElement | null>(null)

// 一步步的图用这个 key 记住翻到哪一页
const key = computed<string>(() => props.qaId + ":" + props.index)

// 拼好的 HTML 文字块已经消毒 图也清理过
const html = computed<string>(() => blockHTML(props.block, props.live ? "pending:" + props.index : key.value, store.slug))

// 图挂到页面后改 id 恢复翻页进度
function decorate(): void {
  const el = root.value
  if (!el) return
  fixDrawings(el)
  applySteps(el, store.stepAt)
}

// 点「上一步」「下一步」或小圆点 换一页
function onClick(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (!target) return
  const dot = target.closest("[data-stgo]") as HTMLElement | null
  const move = target.closest("[data-stmove]") as HTMLElement | null
  const holder = (dot ?? move)?.closest(".st") as HTMLElement | null
  if (!holder) return
  const stateKey = holder.dataset.key || key.value
  const next = dot ? Number(dot.dataset.stgo) : stepOf(holder) + Number(move?.dataset.stmove || 0)
  const page = setStep(holder, next)
  store.setStepAt(stateKey, page)
}

onMounted(decorate)

watch(
  () => props.block,
  async () => {
    await nextTick()
    decorate()
  },
  { deep: true }
)
</script>

<template>
  <div v-if="block.t !== 'companion'" ref="root" class="block" v-html="html" @click="onClick"></div>
</template>
