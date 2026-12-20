<script setup lang="ts">
// 备注页与复述页的抬头：这一段是从哪段话长出来的 或者复述的是哪个回答

import { computed, nextTick } from "vue"

import { useTopicStore } from "@/stores/topic"
import type { QA } from "@/types"
import { short } from "@/utils/format"
import { anchorOf, colorOf, Draft, pageOf, qaById, retellOf } from "@/utils/pages"

const store = useTopicStore()

// 这一页在复述哪个回答
const retell = computed(() => retellOf(store.qas, store.draft as Draft | null, store.page))

// 这一页从哪段话长出来
const anchor = computed(() => anchorOf(store.qas, store.draft as Draft | null, store.page))

// 复述的原回答
const source = computed<QA | null>(() => (retell.value ? qaById(store.qas, retell.value.qa) : null))

// 选中那段话所在的原回答
const origin = computed<QA | null>(() => (anchor.value ? qaById(store.qas, anchor.value.qa) : null))

// 这一页的颜色
const color = computed<string>(() => colorOf(store.qas, store.page))

// 这一页有没有记着颜色的地方 草稿还没落盘就没有
const tagged = computed<boolean>(() => !!store.qas.find((qa) => qa.thread === store.page && (qa.anchor || qa.retell)))

// 看原回答：回到复述的那个白框
async function goSource(): Promise<void> {
  const qa = source.value
  if (qa) {
    store.goPage(pageOf(qa))
    await locate(qa.id)
  }
}

// 返回对应问答，长页上也能看见原来的位置
async function locate(id: string): Promise<void> {
  await nextTick()
  const el = document.getElementById("qa-" + id)
  el?.scrollIntoView({ block: "center" })
  el?.classList.add("flash")
}

// 回到原文：回到选中段所在的那一页 点开这条备注
function goOrigin(): void {
  const t = store.page
  store.goPage(parentOfOrigin())
  store.activate(t)
  if (origin.value) {
    void locate(origin.value.id)
  }
}

// 原文所在的那一页
function parentOfOrigin(): string {
  const qa = origin.value
  return qa ? pageOf(qa) : ""
}

// 打开调色盘
function pick(): void {
  if (!tagged.value) return
  store.cpopT = store.page
}

// 删除：点两下才真删
function onDelete(): void {
  if (store.pending && store.pagesUnder(store.page).includes(store.pending.t)) return
  if (store.delArm === store.page) void store.deleteNote(store.page)
  else store.armDelete(store.page)
}
</script>

<template>
  <section v-if="retell" class="thread-head rt-head" :data-tag="color || undefined">
    <h1 class="rt-title">
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M5 4.5h14a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7.5L7 21v-3.5H5a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2z" />
        <path d="M14.9 11.3a2.9 2.9 0 1 1-1-2.4M14.3 7.1l-.4 1.8 1.8.4" />
      </svg>
      <span>复述「{{ source ? short(source.q, 60) : "" }}」</span>
    </h1>
    <p class="hint">
      <button v-if="source" type="button" class="linkish" @click="goSource">看原回答</button>
      <template v-else>原来的回答找不到了</template>
      <template v-if="tagged">
        <span> · </span>
        <button type="button" class="cpick" :data-cpick="store.page" :data-tag="color || undefined" @click="pick">
          颜色
        </button>
      </template>
    </p>
  </section>

  <section v-else-if="anchor" class="thread-head" :data-tag="color || undefined">
    <div class="q-quote">{{ anchor.text }}</div>
    <p class="hint">
      <template v-if="origin">出自「{{ short(origin.q, 40) }}」的回答 · </template>
      <button type="button" class="linkish" @click="goOrigin">回到原文</button>
      <template v-if="tagged">
        <span> · </span>
        <button type="button" class="cpick" :data-cpick="store.page" :data-tag="color || undefined" @click="pick">
          颜色
        </button>
        <span> · </span>
        <button type="button" class="cdel" :class="{ arm: store.delArm === store.page }" @click="onDelete">
          {{ store.delLabel(store.page) }}
        </button>
      </template>
    </p>
  </section>

  <p v-else class="hint">
    找不到这一页。
    <button type="button" class="linkish" @click="store.goPage('')">回到开头</button>
  </p>
</template>
