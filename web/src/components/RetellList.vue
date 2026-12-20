<script setup lang="ts">
// 复述合集：这个项目里所有的复述 一次一张卡片 最近说过话的在前

import { computed } from "vue"

import { useTopicStore } from "@/stores/topic"
import { arr, plain } from "@/utils/format"
import { ago, colorOf, Draft, headOf, pageLabel, pageQAs } from "@/utils/pages"

const store = useTopicStore()

// 一次复述
interface Card {
  t: string
  label: string
  color: string
  quote: string
  meta: string
}

// 有内容的复述页
const cards = computed<Card[]>(() => {
  const draft = store.draft as Draft | null
  return store.retells
    .filter((t) => pageQAs(store.qas, t).length > 0)
    .map((t) => {
      const list = pageQAs(store.qas, t)
      const head = headOf(store.qas, t)
      const kept = list.reduce((sum, qa) => sum + arr(qa.blocks).filter((b) => b && (b as { kept?: string }).kept).length, 0)
      const last = list[list.length - 1]
      const meta = [
        list.length > 1 ? list.length + " 条" : "",
        kept ? "收进 " + kept + " 个思维模型" : "",
        last ? ago(String(last.at)) : ""
      ]
        .filter(Boolean)
        .join(" · ")
      return {
        t,
        label: pageLabel(store.qas, draft, store.topic, t),
        color: colorOf(store.qas, t),
        quote: head ? plain(head.q) : "",
        meta
      }
    })
})
</script>

<template>
  <section class="rt-list">
    <h1>复述</h1>
    <div v-if="cards.length" class="rt-grid">
      <button
        v-for="card in cards"
        :key="card.t"
        type="button"
        class="rt-card"
        :data-tag="card.color || undefined"
        @click="store.goPage(card.t)"
      >
        <b>{{ card.label }}</b>
        <p>{{ card.quote }}</p>
        <span>{{ card.meta }}</span>
      </button>
    </div>
    <p v-else class="hint">还没有复述。</p>
  </section>
</template>
