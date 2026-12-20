<script setup lang="ts">
// 一条问答：问题 回答的各块 复述图标 收进思维模型的图标 标记高亮与备注锚点

import { nextTick, onMounted, ref, watch } from "vue"

import BlockView from "@/components/BlockView.vue"
import { useTopicStore } from "@/stores/topic"
import type { Anchor, QA, ViewBlock } from "@/types"
import { arr, str } from "@/utils/format"
import { linkTimes } from "@/utils/course"
import { AnchorMark, applyAnchors, applyMarks, clearDecor } from "@/utils/marks"
import { colorOf } from "@/utils/pages"

const props = defineProps<{ qa: QA; inRetell?: boolean }>()
const store = useTopicStore()
const root = ref<HTMLElement | null>(null)

// 回答里要画的块 旧数据里 extra 里的图接在后面
const blocks = (): { block: QA["blocks"][number]; index: number }[] => {
  const extras = arr<{ blocks?: QA["blocks"] }>(props.qa.extra)
  const extraBlocks = extras.flatMap((item) => arr<QA["blocks"][number]>(item?.blocks))
  return props.qa.blocks.concat(extraBlocks).flatMap((block, index) =>
    block.t === "companion" ? [] : [{ block, index }]
  )
}

// 点复述图标 在这个回答上开一页复述 已经复述过就回到那一页
function onRetell(): void {
  store.openRetell(props.qa.id)
}

// 复述页里画好的图 点一下收进思维模型
function onKeep(index: number): void {
  store.toggleKeep(props.qa.id, index)
}

// 是不是一张能收进思维模型的图
function keepable(block: QA["blocks"][number], index: number): boolean {
  return (
    !!props.inRetell &&
    block.t === "view" &&
    (block as ViewBlock).kind === "draw" &&
    index < props.qa.blocks.length &&
    str((block as ViewBlock).svg)
  )
}

// 这张图收过没有
function kept(block: QA["blocks"][number]): boolean {
  return !!(block as ViewBlock & { kept?: string }).kept
}

// 复述过这个回答的页 有就在图标上点亮
const retelled = (): boolean => store.retellsOfQa(props.qa.id).length > 0

// 从这段回答里长出来的备注
function anchors(): AnchorMark[] {
  return store.qas
    .filter((item) => item.anchor && item.anchor.qa === props.qa.id && item.thread)
    .map((item) => {
      const t = item.thread as string
      return {
        t,
        anchor: item.anchor as Anchor,
        color: colorOf(store.qas, t),
        active: store.active === t
      }
    })
    .sort((a, b) => a.anchor.start - b.anchor.start)
}

// 把标记和备注锚点画到页面上 先拆掉旧的那些再画
async function decorate(): Promise<void> {
  await nextTick()
  const host = root.value
  if (!host) return
  const question = host.querySelector<HTMLElement>(".q")
  if (question) {
    clearDecor(question)
    applyMarks(question, props.qa.qmarks, "q")
  }
  const answer = host.querySelector<HTMLElement>(".a")
  if (answer) {
    clearDecor(answer)
    applyMarks(answer, props.qa.marks, "a")
    applyAnchors(answer, anchors())
    linkTimes(answer, store.topic)
  }
}

onMounted(decorate)

watch(
  () => [props.qa.marks, props.qa.qmarks, props.qa.blocks, store.active, store.qas.length],
  decorate,
  { deep: true }
)
</script>

<template>
  <article
    :id="'qa-' + qa.id"
    ref="root"
    class="qa"
    :class="{ lesson: !!qa.lesson, asked: !qa.thread && qa.near }"
    :data-qa="qa.id"
  >
    <div class="q">{{ qa.q }}</div>
    <div class="a">
      <div v-for="item in blocks()" :key="item.index" class="blk">
        <BlockView :block="item.block" :qa-id="qa.id" :index="item.index" />
        <button
          v-if="keepable(item.block, item.index)"
          type="button"
          class="ico keep"
          :class="{ on: kept(item.block) }"
          :aria-label="kept(item.block) ? '已收进思维模型' : '收进思维模型'"
          :data-tip="kept(item.block) ? '已收进思维模型' : '收进思维模型'"
          @click="onKeep(item.index)"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M7 3.5h10a1 1 0 0 1 1 1V20.5l-6-4-6 4V4.5a1 1 0 0 1 1-1z" />
            <path
              class="k-plus"
              :d="kept(item.block) ? 'M9 10.2l2.2 2.2 4-4.2' : 'M12 7v6.5M8.75 10.25h6.5'"
            />
          </svg>
        </button>
      </div>
      <div v-if="qa.interrupted" class="retry-answer">
        <span class="hint">图文未完整生成，已保留收到的部分。</span>
        <button type="button" class="linkish" :disabled="!!store.pending"
          @click="store.ask(qa.q, { t: qa.thread ?? '', near: qa.near })">
          重新提问
        </button>
      </div>
      <button
        v-if="!inRetell"
        type="button"
        class="ico rt"
        :class="{ on: retelled() }"
        aria-label="复述"
        data-tip="用我的话讲一遍"
        @click="onRetell"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M5 4.5h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7.5L7 21v-3.5H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z" />
          <path d="M14.9 11.3a2.9 2.9 0 1 1-1-2.4M14.3 7.1l-.4 1.8 1.8.4" />
        </svg>
      </button>
    </div>
  </article>
</template>

<style scoped>
.blk {
  position: relative;
}

/* 提示放在回答正文之后，保留已经收到的部分 */
.retry-answer { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
</style>
