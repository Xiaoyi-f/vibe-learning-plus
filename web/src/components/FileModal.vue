<script setup lang="ts">
// 点「已存到资料」或截图时浮出的层：看一份文件 或者看一张大图

import { computed } from "vue"

import { useTopicStore } from "@/stores/topic"
import { md } from "@/utils/md"

const store = useTopicStore()

// 有东西就看
const visible = computed<boolean>(() => !!store.fileView || !!store.zoomSrc)

// 文件标题
const title = computed<string>(() => {
  if (store.fileView) return store.fileView.title
  return "截图"
})

// 关掉
function close(): void {
  store.fileView = null
  store.zoomSrc = ""
}
</script>

<template>
  <div v-if="visible" class="modal" @click.self="close">
    <div class="modal-box" role="dialog" aria-modal="true" aria-labelledby="modal-title">
      <div class="modal-head">
        <b id="modal-title">{{ title }}</b>
        <button type="button" class="btn sm" @click="close">关闭</button>
      </div>
      <div class="modal-body">
        <template v-if="store.fileView">
          <div v-if="store.fileView.md" class="md" v-html="md(store.fileView.text)"></div>
          <pre v-else class="raw">{{ store.fileView.text }}</pre>
        </template>
        <img v-else-if="store.zoomSrc" class="zoom" :src="store.zoomSrc" alt="" />
      </div>
    </div>
  </div>
</template>
