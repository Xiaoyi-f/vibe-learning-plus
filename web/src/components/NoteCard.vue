<script setup lang="ts">
// 右栏的一张备注卡片：引用的那段话 这条备注里的问答 追问框 颜色和删除

import { computed, nextTick, ref, watch } from "vue"

import BlockView from "@/components/BlockView.vue"
import { useTopicStore } from "@/stores/topic"
import type { Anchor, QA } from "@/types"
import { arr } from "@/utils/format"
import { colorOf, pageQAs } from "@/utils/pages"

const props = defineProps<{ note: { t: string; anchor: Anchor } }>()
const store = useTopicStore()
const box = ref<HTMLTextAreaElement | null>(null)

// 输入框跟着字长高 到顶就不再长
function fit(): void {
  const el = box.value
  if (!el) return
  el.style.height = "auto"
  el.style.height = Math.min(120, el.scrollHeight + 2) + "px"
}

// 草稿回填或换页后把框撑到合适的高度
watch(
  () => store.inputs[props.note.t] || "",
  () => void nextTick(fit),
  { immediate: true }
)

// 这条备注里已经有的问答
const list = computed<QA[]>(() => pageQAs(store.qas, props.note.t))

// 正在写的草稿
const isDraft = computed<boolean>(() => !!store.draft && store.draft.t === props.note.t)

// 正在回答的那一问
const pendingHere = computed(() => (store.pending && store.pending.t === props.note.t ? store.pending : null))

// 一共几条
const count = computed<number>(() => list.value.length + (pendingHere.value ? 1 : 0))

// 这一页的颜色
const color = computed<string>(() => colorOf(store.qas, props.note.t))

// 一条问答里的各块
const blocksOf = (qa: QA): QA["blocks"] => arr<QA["blocks"][number]>(qa.blocks)

// 点卡片：展开成整页 或者点亮它
function onCard(event: MouseEvent): void {
  const target = event.target as HTMLElement | null
  if (!target || target.closest("textarea, button")) return
  const selection = window.getSelection()
  if (selection && !selection.isCollapsed) return
  if (list.value.length && store.page !== props.note.t) {
    store.goPage(props.note.t)
    return
  }
  if (store.draft && store.draft.t !== props.note.t) store.dropDraft()
  if (store.active !== props.note.t) store.activate(props.note.t)
}

// 卡片里的输入框打字
function onInput(event: Event): void {
  const el = event.target as HTMLTextAreaElement
  store.setInput(props.note.t, el.value)
  fit()
}

// 输入框里回车问出去 没按 Shift 才算
function onKeydown(event: KeyboardEvent): void {
  const el = event.target as HTMLTextAreaElement
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void store.ask(el.value, { t: props.note.t, card: true })
  } else if (event.key === "Escape") {
    el.blur()
    store.dropDraft()
    store.activate("")
  }
}

// 取消还没问出去的备注
function cancel(): void {
  store.setInput(props.note.t, "")
  store.dropDraft()
}

// 打开调色盘
function pick(): void {
  store.cpopT = props.note.t
}

// 删除：点两下才真删
function onDelete(): void {
  if (store.delArm === props.note.t) void store.deleteNote(props.note.t)
  else store.armDelete(props.note.t)
}
</script>

<template>
  <article
    class="card"
    :class="{ on: store.active === note.t }"
    :data-t="note.t"
    :data-qa="note.anchor.qa"
    :data-tag="color || undefined"
    :title="list.length ? '点一下展开成整页' : ''"
    @click="onCard"
  >
    <div class="card-quote">{{ note.anchor.text }}</div>
    <div v-if="list.length || pendingHere" class="card-body">
      <template v-for="qa in list" :key="qa.id">
        <div class="cq">{{ qa.q }}</div>
        <div class="ca">
          <BlockView v-for="(block, i) in blocksOf(qa)" :key="i" :block="block" :qa-id="qa.id" :index="i" />
        </div>
      </template>
      <template v-if="pendingHere">
        <div class="cq">{{ pendingHere.q }}</div>
        <div class="ca">
          <div v-if="pendingHere.think" class="think slim">
            <span class="think-tag">{{ pendingHere.text ? "想过" : "在想" }}</span>
            <span class="think-text">{{ pendingHere.think }}</span>
          </div>
          <p v-if="pendingHere.status" class="status">{{ pendingHere.status }}</p>
          <BlockView
            v-for="(block, i) in pendingHere.blocks"
            :key="'p' + i"
            :block="block"
            qa-id="pending"
            :index="i"
            live
          />
        </div>
      </template>
    </div>
    <div class="card-foot">
      <textarea
        ref="box"
        class="card-input"
        aria-label="备注提问"
        rows="1"
        :value="store.inputs[note.t] || ''"
        :placeholder="count ? '追问…' : '想问这段什么？'"
        :data-t="note.t"
        @input="onInput"
        @keydown="onKeydown"
      ></textarea>
      <button
        v-if="store.active === note.t && store.inputs[note.t]?.trim()"
        type="button"
        class="btn sm primary note-send"
        :disabled="!!store.pending"
        @click.stop="store.ask(store.inputs[note.t], { t: note.t, card: true })"
      >
        发送
      </button>
      <div class="card-btns">
        <span>{{ count > 1 ? count + " 条问答" : "" }}</span>
        <button v-if="isDraft && !pendingHere" type="button" class="linkish" @click.stop="cancel">取消</button>
        <span v-else-if="list.length" class="card-acts">
          <button type="button" class="cpick" :data-cpick="note.t" :data-tag="color || undefined" @click.stop="pick">
            颜色
          </button>
          <button type="button" class="cdel" :class="{ arm: store.delArm === note.t }" @click.stop="onDelete">
            {{ store.delLabel(note.t) }}
          </button>
        </span>
      </div>
    </div>
  </article>
</template>
