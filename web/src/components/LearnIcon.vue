<script setup lang="ts">
// 学习页与首页共用的线性图标，颜色随按钮状态变化
const paths = {
  arrow: "M5 12h14m-6-6 6 6-6 6",
  back: "M19 12H5m6-6-6 6 6 6",
  next: "m9 6 6 6-6 6",
  search: "M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0Zm-2 4.8 5 5",
  close: "M6 6l12 12M18 6 6 18",
  cap: "M2 9l10-5 10 5-10 5zM6 11v5q6 6 12 0v-5M3 10v6m0 0-1 2m1-2 1 2",
  code: "m7 7-5 5 5 5m10-10 5 5-5 5m-3-13-4 16",
  book: "M12 6q-4-3-10-1v14q6-2 10 1 4-3 10-1V5q-6-2-10 1Zm0 0v14",
  layers: "m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5",
  menu: "M4 5h16M4 12h16M4 19h10",
  map: "m3 6 6-3 6 3 6-3v15l-6 3-6-3-6 3zM9 3v15m6-12v15",
  trash: "M3 6h18M9 6V3h6v3M5 6l1.3 14a1 1 0 0 0 1 1h9.4a1 1 0 0 0 1-1L19 6M10 10v7m4-7v7",
  send: "M12 20V4M5.5 10.5 12 4l6.5 6.5"
}
defineProps<{ name: keyof typeof paths }>()
</script>

<template>
  <!-- 图标语义由按钮上的文字或无障碍名称提供 -->
  <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="1.75"
    stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <path :d="paths[name]" />
  </svg>
</template>
