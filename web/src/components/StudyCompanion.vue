<script setup lang="ts">
// 学习页里的小山，显示本页或侧栏里刚回答的问题
import { computed } from "vue"

import WelcomeArt from "@/components/WelcomeArt.vue"
import { useTopicStore } from "@/stores/topic"
import type { QA } from "@/types"
import { plain, str } from "@/utils/format"

const store = useTopicStore()
const latest = computed(() => {
  const list = store.pageList
  const thread = store.active
  const note = thread && store.qas.filter((qa) => qa.thread === thread).at(-1)
  const last = list.at(-1)
  return note && (!last || note.at > last.at) ? note : last
})
const pending = computed(() => !!store.pending && (store.pending.t === store.page || store.pending.t === store.active))

// 旧记录没有气泡，尽可能从问题里找一个能接着聊的角度
function localLine(qa?: QA): string {
  if (!qa) return "今天想弄明白什么呀，我陪你一起琢磨。"
  if (qa.interrupted) return "刚才那段没讲完，我陪你再试一次吧。"
  if (/\bjava\b/i.test(qa.q)) return "要是用 Java 做个小玩意儿，你最想让它帮你干什么？"
  if (/记忆|记住|大脑/.test(qa.q)) return "有没有一首歌，前奏一响你就想起了好多事？"
  if (/路线|入门|怎么学/.test(qa.q)) return "要是今天只走一小步，你想先试哪一步呀？"
  const view = qa.blocks.find((block) => block.t === "view")
  const topic = plain(view?.title || qa.q).replace(/[？?！!。]+$/, "")
  if (topic && topic.length <= 14 && !/[<>\n]/.test(topic)) return "说到「" + topic + "」，你最想拿什么例子试试呀？"
  return "换你来出一道题考考我，怎么样？"
}

const message = computed(() => {
  if (pending.value) return "等我想一想，咱们一起把这道题拆开看。"
  const qa = latest.value
  const block = qa?.blocks.find((item) => item.t === "companion")
  const line = block && str(block.md) ? plain(block.md) : ""
  return !qa?.interrupted && line && line.length <= 64 ? line : localLine(qa)
})
</script>

<template>
  <aside class="study-companion" aria-label="学习伙伴小山">
    <div class="speech-wrap" role="status" aria-atomic="true">
      <p :key="pending ? 'thinking' : latest?.id" class="companion-bubble">{{ message }}</p>
    </div>
    <div class="companion-art">
      <!-- 山坡只作背景，太阳和小山保留在可点击的插画中 -->
      <svg class="meadow" viewBox="0 0 268 174" preserveAspectRatio="none" aria-hidden="true">
        <g fill="var(--cloud)">
          <path d="M-6 45h71a8 8 0 0 0-9-9 13 13 0 0 0-16-6 18 18 0 0 0-34 5A12 12 0 0 0-6 45Z" />
          <path d="M211 68h65V52a15 15 0 0 0-19 3 13 13 0 0 0-25 4q-9-4-13 3-8-1-8 6Z" />
        </g>
        <path fill="var(--ridge)" d="M0 108 43 67q7-7 15 0l48 48 40-14 22 6 47-35q6-5 13 0l40 28v74H0Z" />
        <path fill="var(--hill)" d="M0 81q32 2 84 28c65 29 113-16 184-21v86H0Z" />
        <path fill="var(--grass)" d="M0 126q63-28 147-4t121-4v56H0Z" />
        <path fill="var(--trail)" d="M94 123c46 2 93 14 68 28-11 6-16 13-4 23h-58c-12-17 33-18 37-29 3-9-17-16-43-22Z" />
        <g fill="var(--grove)">
          <path d="M15 129q-3-6 4-15l-4 1q-1-6 9-19 10 12 9 18h-4q11 14 1 16Z" />
          <path d="M227 128q-4-4 5-16h-4q-2-4 9-20 12 16 10 20h-5q13 15 3 17Z" />
          <path d="M247 132q-4-6 8-23 14 18 8 23Z" />
        </g>
        <path fill="none" stroke="var(--grove)" stroke-width="2.5" stroke-linecap="round" d="M24 124v12m213-11v11m18-6v6M58 147l-3-4m5 4 3-6m143 17-3-4m5 4 3-6M10 159l-2-4m5 4 2-5" />
        <g fill="#ffcc56" stroke="var(--cloud)" stroke-width="3.5">
          <circle cx="43" cy="158" r="4" />
          <circle cx="73" cy="133" r="3" />
          <circle cx="222" cy="144" r="3.5" />
        </g>
      </svg>
      <WelcomeArt mode="companion" />
    </div>
  </aside>
</template>

<style scoped>
/* 气泡只在收到新回答时浮现，底下的插画独立活动 */
.study-companion {
  --sky: #daf6f8;
  --cloud: #fffffff2;
  --ridge: #c2efe2;
  --hill: #a5e7cd;
  --grass: #d4f5c9;
  --trail: #fff2c6;
  --grove: #67cda5;
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-items: center;
  align-self: center;
  width: min(100%, 268px);
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--edge) 55%, var(--rule));
  border-radius: var(--r);
  background: linear-gradient(170deg, var(--wash), var(--sky) 47%, var(--wash) 88%);
  box-shadow: var(--shadow);
}
@media (prefers-color-scheme: dark) {
  .study-companion {
    --sky: #194344;
    --cloud: #86c9c464;
    --ridge: #236159;
    --hill: #297768;
    --grass: #255c4d;
    --trail: #84885d;
    --grove: #479e79;
  }
}
.speech-wrap { z-index: 1; min-width: 0; padding: 14px 14px 0; }
.companion-bubble {
  position: relative;
  padding: 12px 15px;
  background: var(--sheet);
  border: 1px solid color-mix(in srgb, var(--edge) 70%, var(--rule));
  border-radius: 16px;
  box-shadow: 0 6px 20px #08754b0b;
  font-size: 14px;
  line-height: 1.8;
  text-wrap: pretty;
  overflow-wrap: anywhere;
}
.companion-bubble::after {
  content: "";
  position: absolute;
  left: 42%;
  bottom: -7px;
  width: 12px;
  height: 12px;
  transform: rotate(45deg);
  background: inherit;
  border: inherit;
  border-top: 0;
  border-left: 0;
}
.companion-art {
  position: relative;
  display: flex;
  align-items: end;
  width: 100%;
  height: 174px;
  padding-bottom: 23px;
}
.meadow {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
.companion-art :deep(.greeting) { position: relative; width: 116px; }
@media (prefers-reduced-motion: no-preference) {
  .companion-bubble { animation: speak .32s ease-out; }
}
@keyframes speak {
  from { opacity: 0; transform: translateY(5px); }
}
@media (max-width: 1099px), (max-height: 690px) {
  .study-companion { width: min(100%, 540px); grid-template-columns: auto minmax(0, 1fr); align-items: center; }
  .speech-wrap { padding: 12px 12px 12px 0; }
  .companion-art { position: static; grid-area: 1 / 1; width: 84px; height: 100%; min-height: 100px; padding: 0 8px 16px; }
  .meadow { width: 162px; height: 104px; inset: auto auto 0 -40px; mask-image: linear-gradient(90deg, black 75%, transparent); }
  .companion-art :deep(.greeting) { width: 100%; }
  .companion-bubble { font-size: 13px; padding: 10px 12px; }
  .companion-bubble::after { left: -7px; bottom: 35%; transform: rotate(135deg); }
}
</style>
