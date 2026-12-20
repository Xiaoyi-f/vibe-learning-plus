<script setup lang="ts">
// 给备注标颜色的小色盘 弹在点的那个小圆圈下面 下面放不下就放上面

import { computed, nextTick, onMounted, onBeforeUnmount, ref, watch } from "vue"

import { useTopicStore } from "@/stores/topic"
import { TAGS } from "@/utils/format"
import { colorOf } from "@/utils/pages"

const store = useTopicStore()
const pop = ref<HTMLElement | null>(null)
const left = ref(0)
const top = ref(0)

// 这一页现在的颜色
const current = computed<string>(() => colorOf(store.qas, store.cpopT))

// 找那个还看得见的小圆圈 把色盘摆在它旁边
function place(t: string): void {
  const buttons = Array.from(document.querySelectorAll<HTMLElement>('[data-cpick="' + CSS.escape(t) + '"]'))
  const target = buttons.find((el) => el.offsetParent !== null) ?? buttons[0]
  const box = pop.value
  if (!target || !box) return
  const rect = target.getBoundingClientRect()
  const width = box.offsetWidth
  const height = box.offsetHeight
  left.value = Math.max(8, Math.min(window.innerWidth - width - 8, rect.left + rect.width / 2 - width / 2))
  top.value = rect.bottom + 6 + height > window.innerHeight - 8 ? rect.top - height - 6 : rect.bottom + 6
}

// 打开时摆好位置
watch(
  () => store.cpopT,
  async (t) => {
    if (!t) return
    await nextTick()
    place(t)
  }
)

// 点色块就标上 然后关掉
async function pick(color: string): Promise<void> {
  const t = store.cpopT
  store.cpopT = ""
  if (t) await store.setColor(t, color)
}

// 按 Esc 关掉
function onKey(event: KeyboardEvent): void {
  if (event.key === "Escape") store.cpopT = ""
}

onMounted(() => window.addEventListener("keydown", onKey))
onBeforeUnmount(() => window.removeEventListener("keydown", onKey))
</script>

<template>
  <div
    v-if="store.cpopT"
    ref="pop"
    class="cpop"
    role="menu"
    aria-label="给这一页标颜色"
    :style="{ left: left + 'px', top: top + 'px' }"
    @click.stop
  >
    <button
      v-for="tag in TAGS"
      :key="tag[0]"
      type="button"
      class="sw"
      :class="{ on: tag[0] === current }"
      :data-tag="tag[0]"
      :title="tag[1]"
      :aria-label="tag[1]"
      @click="pick(tag[0])"
    ></button>
    <button v-if="current" type="button" class="sw-none" @click="pick('')">不标</button>
  </div>
</template>
