<script setup lang="ts">
// 左边的目录：开头那一页 下面挂着每条备注页 复述页另起一组挂在复述下面

import { computed, ref } from "vue"

import LearnIcon from "@/components/LearnIcon.vue"

import { useTopicStore } from "@/stores/topic"
import { answerText, Draft, pageOf, pathTo, retellGroup, RT, tocNode, TocNode } from "@/utils/pages"

const store = useTopicStore()
const emit = defineEmits<{ navigate: [page: string, qa?: string] }>()
const keyword = ref("")
const search = ref<HTMLInputElement | null>(null)
const term = computed(() => keyword.value.trim().toLowerCase())

// 在本项目的所有页查问题和回答，点结果跳到对应的问答
const results = computed(() => {
  if (!term.value) {
    return []
  }
  return store.qas.filter((qa) =>
    qa.q.toLowerCase().includes(term.value) || answerText(qa).toLowerCase().includes(term.value)
  )
})

function focusSearch(): void {
  search.value?.focus()
}

defineExpose({ focusSearch })

// 摊平的一行
interface Row {
  key: string
  t: string
  label: string
  color: string
  depth: number
  root: boolean
  group: boolean
  qa?: (typeof store.qas)[number]
}

// 把一棵目录树摊平 一层缩一格
function flatten(node: TocNode, depth: number, out: Row[]): Row[] {
  out.push({ key: "page:" + node.t, t: node.t, label: node.label, color: node.color, depth, root: depth === 0, group: false })
  for (const qa of store.qas.filter((item) => pageOf(item) === node.t)) {
    out.push({
      key: "qa:" + qa.id,
      t: node.t,
      label: qa.q,
      color: node.color,
      depth: depth + 1,
      root: false,
      group: false,
      qa
    })
  }
  for (const child of node.children) flatten(child, depth + 1, out)
  return out
}

// 这一路的所有页
const rows = computed<Row[]>(() => {
  const draft = store.draft as Draft | null
  const out = flatten(tocNode(store.qas, draft, store.topic, ""), 0, [])
  const group = retellGroup(store.qas, draft, store.topic, store.page)
  if (group.children.length) {
    out.push({ key: "page:" + RT, t: RT, label: group.label, color: "", depth: 0, root: true, group: true })
    for (const child of group.children) {
      out.push({ key: "page:" + child.t, t: child.t, label: child.label, color: child.color, depth: 1, root: false, group: true })
      for (const qa of store.qas.filter((item) => item.thread === child.t)) {
        out.push({ key: "qa:" + qa.id, t: child.t, label: qa.q, color: child.color, depth: 2, root: false, group: true, qa })
      }
    }
  }
  return out
})

// 通往这一页的那几级
const onPath = computed<Set<string>>(() => new Set(pathTo(store.qas, store.draft as Draft | null, store.page)))

// 打开某一页
function open(t: string, qa?: string): void {
  emit("navigate", t, qa)
}
</script>

<template>
  <nav class="toc" aria-label="目录">
    <p class="toc-title">学习目录</p>
    <label class="toc-search">
      <LearnIcon name="search" />
      <input ref="search" v-model="keyword" type="search" placeholder="查找问题和回答" aria-label="查找问题和回答" />
    </label>
    <template v-if="term">
      <p class="hint" role="status">{{ results.length ? results.length + " 条相关问答" : "没有找到相关问答" }}</p>
      <ul>
        <li v-for="qa in results" :key="qa.id">
          <button type="button" class="toc-i result" :title="qa.q" @click="emit('navigate', qa.thread ?? '', qa.id)">
            <span>{{ qa.q }}</span>
          </button>
        </li>
      </ul>
    </template>
    <ul v-else>
      <li v-for="row in rows" :key="row.key" :class="{ 'toc-group': row.t === RT && row.root }">
        <button
          type="button"
          class="toc-i"
          :class="{ 'toc-root': row.root, 'toc-question': !!row.qa, now: !row.qa && store.page === row.t, 'on-path': onPath.has(row.t) }"
          :style="{ paddingLeft: Math.min(row.depth, 6) * 12 + 10 + 'px' }"
          :aria-current="store.page === row.t ? 'page' : undefined"
          :data-tag="row.color || undefined"
          :title="row.label"
          @click="open(row.qa ? pageOf(row.qa) : row.t, row.qa?.id)"
        >
          <span>{{ row.label }}</span>
        </button>
      </li>
    </ul>
  </nav>
</template>

<style scoped>
/* 同一份目录用于桌面边栏和窄屏弹窗 */
.toc-search {
  display: flex;
  align-items: center;
  gap: 6px;
  border: 1px solid var(--rule);
  padding: 8px;
  border-radius: 10px;
  color: var(--ink-3);
  margin-bottom: 12px;
}
.toc-search:focus-within { border-color: var(--mint); }
.toc-search input { outline: none; flex: 1; min-width: 0; color: var(--ink); }
.hint { margin: 10px; }
.result span { white-space: normal; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 3; }
.result:hover { background: var(--accent-soft); color: var(--accent); }
.toc-question span { white-space: normal; overflow-wrap: anywhere; display: -webkit-box; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
.toc-question::before { content: ""; flex: none; width: 6px; height: 6px; border-radius: 50%; background: var(--edge); }
</style>
