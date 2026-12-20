<template>
  <!-- Vibe Learning 的折页标志，收起文字时仍保留完整的无障碍名称 -->
  <span class="vl-brand">
    <img src="/vibe.svg" alt="" width="34" height="34" />
    <span>Vibe Learning</span>
  </span>
</template>

<style scoped>
/* 首页与学习页共用相同的字标 */
.vl-brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  font: 750 18px/1.2 var(--f-display);
  letter-spacing: -.55px;
  color: var(--ink);
  white-space: nowrap;
}

@media (max-width: 900px) {
  .top .vl-brand span { display: none; }
}
</style>
