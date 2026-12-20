<script setup lang="ts">
// 小山自动做轻跳或散步动作，点击才笑着挥手
import { onUnmounted, ref } from "vue"

const props = withDefaults(defineProps<{ mode?: "welcome" | "companion" }>(), { mode: "welcome" })
const arm = ref<SVGPathElement>()
const happy = ref(false)
let smileTimer = 0
let wave: Animation | undefined

function greet(): void {
  happy.value = true
  window.clearTimeout(smileTimer)
  wave?.cancel()
  wave = arm.value?.animate(
    [62, -29, 15, -29, 15, -24, 62].map((angle) => ({ transform: "rotate(" + angle + "deg)", easing: "ease-in-out" })),
    { duration: 1150 }
  )
  smileTimer = window.setTimeout(() => {
    happy.value = false
  }, 1150)
}

onUnmounted(() => {
  window.clearTimeout(smileTimer)
  wave?.cancel()
})
</script>

<template>
  <!-- 保持标题位置固定，只有插画内部各部件运动 -->
  <button type="button" class="greeting" :class="{ companion: props.mode === 'companion', greetingBack: happy }" aria-label="和小山打招呼" @click="greet">
    <svg :viewBox="props.mode === 'companion' ? '0 40 94 84' : '0 0 94 124'" aria-hidden="true" fill="none">
      <defs>
        <linearGradient id="peak" x1=".24" y1="0" x2=".59" y2="1">
          <stop stop-color="#86f7db" />
          <stop offset=".55" stop-color="#23d4b4" />
          <stop offset="1" stop-color="#00b59f" />
        </linearGradient>
        <linearGradient id="sun" x1="0" y1="0" x2=".2" y2="1">
          <stop stop-color="#ffdf70" />
          <stop offset="1" stop-color="#ff9d22" />
        </linearGradient>
      </defs>
      <g v-if="props.mode === 'welcome'" class="speech">
        <path d="M32 37H24A14 14 0 0 1 10 23v-6A14 14 0 0 1 24 3h20a14 14 0 0 1 14 14v6a14 14 0 0 1-14 14h-2l-5 6Z" fill="white" stroke="#bef3de" />
        <text x="34" y="25.5" font-size="14" text-anchor="middle" font-weight="600" fill="#008e6b">Hi~</text>
      </g>
      <g transform="translate(3 -8)">
        <g class="sunlight" stroke="#ffb62d" stroke-linecap="round" stroke-width="1.8">
          <path d="M73 37v6m0 24v6m-18-18h6m24 0h6m-5.5-12.5-4 4m-17 17-4 4m0-25 4 4m17 17 4 4" />
          <circle cx="73" cy="55" r="8" stroke="none" fill="url(#sun)" />
        </g>
      </g>
      <ellipse class="shadow" cx="38" cy="118" rx="34" ry="3.5" fill="#16b893" opacity=".12" />
      <g class="mascot">
        <g stroke="#15bba6" stroke-width="6" stroke-linecap="round" stroke-linejoin="round">
          <path class="foot left" d="M27 110v6h-4" />
          <path class="foot right" d="M47 110v6h5" />
        </g>
        <g class="body">
          <path ref="arm" class="arm" d="M60 92q17 1 23-11" stroke="#00bba2" stroke-width="5" stroke-linecap="round" />
          <path d="M8 97C13 84 23 69 33 61q5-4.5 10 0c13 11 22 26 27 40 2.4 7-2.5 11-9 11H17C7 112 4 106 8 97Z" fill="url(#peak)" />
          <path class="left-arm" d="M15 95q-11 0-10 11" stroke="#00bca6" stroke-width="6" stroke-linecap="round" />
          <path d="M26 110q3-13 12-19" stroke="#80f5d7" opacity=".52" stroke-width="2.5" stroke-linecap="round" />
          <g v-show="!happy" class="eyes" fill="#123e37">
            <ellipse cx="29" cy="77" rx="2.25" ry="3.15" />
            <ellipse cx="47" cy="77" rx="2.25" ry="3.15" />
            <path d="M29 76h.2m18 0h.2" stroke="white" stroke-width="1.5" stroke-linecap="round" />
          </g>
          <path v-show="happy" d="M25 78q4-7 8 0m10 0q4-7 8 0" stroke="#123e37" stroke-linecap="round" stroke-width="2.5" />
          <path d="M34 83q4 5 8 0" stroke="#123e37" stroke-width="2.1" stroke-linecap="round" />
          <path d="M22 83h3m26 0h3" stroke="#ffaf81" stroke-width="3.2" stroke-linecap="round" />
        </g>
      </g>
    </svg>
  </button>
</template>

<style scoped>
/* 插画的动作为独立的 SVG 变换，避免挤动相邻标题 */
.greeting { display: block; width: 86px; flex: none; border-radius: 18px; cursor: pointer; }
.greeting.companion { max-width: 100%; padding: 0; margin-inline: auto; }
.greeting:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
.greeting svg { display: block; width: 100%; overflow: visible; }
.speech { transform-origin: 34px 42px; filter: drop-shadow(0 3px 3px #254b3b12); }
.mascot { transform-origin: 38px 118px; }
.shadow { transform-origin: 38px 118px; }
.arm { transform-origin: 60px 92px; transform: rotate(62deg); }
.left-arm { transform-origin: 15px 95px; }
.eyes { transform-origin: 38px 77px; }
.sunlight { transform-origin: 73px 55px; }

/* 两种模式都从第一步前开始播放，脚、身体和影子共用一条时间线 */
.greeting {
  --lift: -9px;
  --lean: 5deg;
  --beat: 2.4s;
}
.eyes { animation: blink 3.9s ease-in-out infinite; }
.companion {
  --walk-time: 12s;
  --walk-offset: -2.64s;
  --uphill: translate(-6px, -21px);
}
.companion .mascot {
  animation: stroll var(--walk-time) ease-in-out var(--walk-offset) infinite, bounce var(--beat) ease-in-out infinite;
}
.companion .shadow {
  animation: stroll var(--walk-time) ease-in-out var(--walk-offset) infinite, shade var(--beat) ease-in-out infinite;
}
.companion .body {
  transform-origin: 38px 111px;
  animation: sway var(--beat) ease-in-out infinite, bob var(--walk-time) ease-in-out var(--walk-offset) infinite;
}
.companion .foot { animation: step var(--walk-time) ease-in-out var(--walk-offset) infinite; }
.companion .foot.left { --first: -4px; --second: 0px; }
.companion .foot.right { --first: 0px; --second: -4px; }

/* 首页轻跳，学习区的左右重心变化与抬脚配合 */
@media (prefers-reduced-motion: no-preference) {
  .greeting:not(.companion) .mascot { animation: hop 2.8s ease-in-out infinite; }
  .greeting:not(.companion) .shadow { animation: ground 2.8s ease-in-out infinite; }
  .greeting:not(.companion) .left-arm { animation: swing 2.8s ease-in-out infinite; }
  .companion .left-arm { animation: swing var(--beat) ease-in-out infinite; }
  .speech { animation: float 2.8s ease-in-out infinite; }
  .sunlight { animation: sunshine 12s linear infinite; }
}
/* 减少动态时缩短散步距离，去掉太阳旋转、摆臂和气泡浮动 */
@media (prefers-reduced-motion: reduce) {
  .greeting { --lift: -4px; --lean: 2deg; --beat: 3s; }
  .companion { --uphill: translate(3px, -10px); }
  .greeting:not(.companion) .mascot { animation: breathe var(--beat) ease-in-out infinite; }
}

.greeting.greetingBack :is(.mascot, .shadow, .body, .foot, .left-arm) { animation-play-state: paused; }

/* 轻跳和影子分别使用位移与缩放，沿坡走动的坐标不受影响 */
@keyframes bounce {
  0%, 50%, 100% { translate: 0 0; }
  24% { translate: 0 var(--lift); }
  76% { translate: 0 calc(var(--lift) * .7); }
}
@keyframes shade {
  0%, 50%, 100% { scale: 1; opacity: .18; }
  24%, 76% { scale: .75 1; opacity: .08; }
}
@keyframes breathe {
  0%, 100% { transform: scale(1.02, .96); }
  50% { transform: scale(.98, 1.04); }
}
@keyframes hop {
  0%, 50%, 100% { transform: scale(1.025, .965); }
  24% { transform: translateY(-10px) rotate(-4deg); }
  76% { transform: translateY(-6px) rotate(4deg); }
}
@keyframes ground {
  0%, 50%, 100% { transform: scaleX(1); opacity: .16; }
  24% { transform: scaleX(.7); opacity: .07; }
  76% { transform: scaleX(.81); opacity: .1; }
}
/* 身体轻轻左右摇摆 */
@keyframes sway {
  0%, 100% { transform: rotate(calc(-1 * var(--lean))) scale(1.015, .975); }
  25%, 75% { transform: rotate(0deg) scale(.99, 1.035); }
  50% { transform: rotate(var(--lean)) scale(1.015, .975); }
}
/* 上下坡各走四小步，抬脚时轻轻起身，停下时继续呼吸 */
@keyframes stroll {
  0%, 24%, 72%, 100% { transform: translate(10px, 0); }
  36%, 60% { transform: var(--uphill); }
}
@keyframes step {
  0%, 24%, 27%, 30%, 33%, 36%, 60%, 63%, 66%, 69%, 72%, 100% { transform: translateY(0); }
  25.5%, 31.5%, 61.5%, 67.5% { transform: translateY(var(--first)); }
  28.5%, 34.5%, 64.5%, 70.5% { transform: translateY(var(--second)); }
}
@keyframes bob {
  0%, 24%, 27%, 30%, 33%, 36%, 60%, 63%, 66%, 69%, 72%, 100% { translate: 0 0; }
  25.5%, 28.5%, 31.5%, 34.5%, 61.5%, 64.5%, 67.5%, 70.5% { translate: 0 -2px; }
}
@keyframes swing {
  0%, 50%, 100% { transform: rotate(-8deg); }
  24%, 76% { transform: rotate(24deg); }
}
@keyframes blink {
  0%, 26%, 31%, 79%, 84%, 100% { transform: scaleY(1); }
  28%, 81% { transform: scaleY(.08); }
}
@keyframes float {
  0%, 50%, 100% { transform: translateY(2px) rotate(2deg); }
  24%, 76% { transform: translateY(-3px) rotate(-3deg); }
}
@keyframes sunshine {
  to { transform: rotate(360deg); }
}
</style>
