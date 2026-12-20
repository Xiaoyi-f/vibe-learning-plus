<script setup lang="ts">
// 首页：写一句想学的开新项目 下面是学过的项目和收进来的思维模型

import { ElMessageBox } from "element-plus"
import { storeToRefs } from "pinia"
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue"
import { useRouter } from "vue-router"

import { createTopic, fetchHome, removeTopic } from "@/api"
import AccountMenu from "@/components/AccountMenu.vue"
import BrandMark from "@/components/BrandMark.vue"
import LearnIcon from "@/components/LearnIcon.vue"
import WelcomeArt from "@/components/WelcomeArt.vue"
import { account, authMode } from "@/stores/account"
import { useTopicStore } from "@/stores/topic"
import { useUiStore } from "@/stores/ui"
import type { HomeData, MindModel, TopicSummary } from "@/types"
import { short } from "@/utils/format"
import { cleanSvg } from "@/utils/md"
import { ago } from "@/utils/pages"
import { fixDrawings } from "@/utils/svg"

const router = useRouter()
const store = useTopicStore()
const ui = useUiStore()
const { lastQuestion: question } = storeToRefs(ui)
const busy = ref(false)
const loading = ref(true)
const failed = ref(false)
const query = ref("")
const data = ref<HomeData>({ topics: [], models: [], page: "" })
const modelsEl = ref<HTMLElement | null>(null)
const box = ref<HTMLTextAreaElement | null>(null)
let timer = 0
let request = 0
let disposed = false

// 空首页的两道起步问题可以改好再发
const samples = [
  { icon: "cap", title: "大脑是怎么记住知识的？", detail: "从短期记忆到长期记忆，看看为什么隔一段时间再复习更有效。" },
  { icon: "code", title: "网页是怎么打开的？", detail: "从输入网址开始，跟着一次请求，看看浏览器如何把代码变成页面。" }
] as const
const icons = ["cap", "code", "book", "layers"] as const
const term = computed(() => query.value.trim().toLowerCase())
const hasLibrary = computed(() => data.value.topics.length + data.value.models.length > 0)

// 只在已经拿到的摘要里查找，不向服务发送搜索词
function matches(...fields: string[]): boolean {
  return !term.value || fields.some((field) => field?.toLowerCase().includes(term.value))
}

const topics = computed(() => data.value.topics.filter((item) => matches(item.title, item.scope, item.last, item.course?.name ?? "")))
// 净化过的图随首页数据更新，打字和筛选时直接复用
const previews = computed(() => data.value.models.map((model) => ({ ...model, preview: cleanSvg(model.svg) })))
const models = computed(() => previews.value.filter((item) => matches(item.title, item.project, item.alt)))
const noResults = computed(() => term.value && !topics.value.length && !models.value.length)

// 列表筛选后重新出现的图也要隔离内部标识
watch(models, () => {
  if (modelsEl.value) {
    fixDrawings(modelsEl.value)
  }
}, { flush: "post" })

// 拉首页数据
async function load(): Promise<void> {
  window.clearTimeout(timer)
  const id = ++request
  try {
    const result = await fetchHome()
    if (disposed || id !== request) {
      return
    }
    data.value = result
    failed.value = false
  } catch {
    // 拉不到就显示空列表的做法会掩盖断线，保留上次结果供重试
    if (id === request) {
      failed.value = true
    }
  } finally {
    if (!disposed && id === request) {
      loading.value = false
      follow()
    }
  }
}

// 有项目正在写底稿时每两秒刷新 写完自己换上
function follow(): void {
  if (!failed.value && data.value.topics.some((item) => item.preparing)) {
    timer = window.setTimeout(() => void load(), 2500)
  }
}

// 输入框跟着字长高 到上限就不再长
function autosize(): void {
  const el = box.value
  if (!el) {
    return
  }
  el.style.height = "auto"
  el.style.height = Math.min(el.scrollHeight, 200) + "px"
}

// 选中示例后仍可修改，输入法选字时回车只确认候选
async function choose(text: string): Promise<void> {
  question.value = text
  await nextTick()
  autosize()
  box.value?.focus()
}

function onKeydown(event: KeyboardEvent): void {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault()
    void start()
  }
}

// 开新项目 建好后跳到学习页
async function start(): Promise<void> {
  const text = question.value.trim()
  if (!text || busy.value) {
    return
  }
  if (!account.value?.id) {
    authMode.value = "login"
    return
  }
  busy.value = true
  try {
    const { slug } = await createTopic(text)
    if (!disposed) {
      ui.first = { slug, question: text }
      await router.push({ name: "topic", params: { slug } })
    }
  } catch {
    // 请求层已显示错误，保留草稿
    box.value?.focus()
  } finally {
    busy.value = false
  }
}

// 进入一个项目，收藏的图直接定位到原回答
function open(slug: string, model?: MindModel): void {
  const hash = model ? "#" + new URLSearchParams({ t: model.thread, qa: model.qa, block: String(model.i) }) : ""
  void router.push({ name: "topic", params: { slug }, hash })
}



// 删一个项目 先问一句
async function remove(item: TopicSummary): Promise<void> {
  try {
    await ElMessageBox.confirm("删掉「" + item.title + "」？会挪到 _deleted 里，还能找回来。", "删项目", {
      confirmButtonText: "确认删除",
      autofocus: false,
      cancelButtonText: "取消",
      type: "warning"
    })
  } catch {
    return
  }
  try {
    await removeTopic(item.slug)
    store.say("项目已移到回收目录")
    data.value.topics = data.value.topics.filter((topic) => topic.slug !== item.slug)
    data.value.models = data.value.models.filter((model) => model.slug !== item.slug)
    await load()
  } catch {
    // 删除失败 接口层已经提示过
  }
}

// 一张图上的文字标题取不准 用 title 兜底
function modelTitle(title: string): string {
  return short(title || "思维模型", 28)
}

// 时间只留日期和时分
function when(at: string): string {
  return at ? String(at).replace("T", " ").slice(5, 16) : ""
}

onMounted(() => {
  // 从未打开成功的项目返回时，保留首页文字，取消待发送动作
  ui.first = null
  autosize()
  if (account.value?.id) {
    void load()
  } else {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  disposed = true
  window.clearTimeout(timer)
})
</script>

<template>
  <!-- 白色顶栏和可滚动的学习空间 -->
  <div class="learning-home">
    <header class="home-bar">
      <nav aria-label="首页导航">
        <BrandMark />
        <AccountMenu />
      </nav>
    </header>

    <main :class="{ fresh: !hasLibrary }">
      <section class="welcome" aria-labelledby="home-title">
        <div class="headline">
          <WelcomeArt />
          <h1 id="home-title">今天想学什么？</h1>
        </div>
        <p>从一个问题开始，用图看懂背后的原理。</p>
        <form class="ask-row" @submit.prevent="start">
          <textarea
            ref="box"
            v-model="question"
            rows="1"
            aria-label="想学什么"
            placeholder="写下你想弄懂的问题…"
            :readonly="busy"
            @input="autosize"
            @keydown="onKeydown"
          ></textarea>
          <button type="submit" class="start" :disabled="busy || !question.trim()" aria-label="开始学习">
            <span>{{ busy ? "创建中" : "开始学习" }}</span>
            <LearnIcon name="arrow" />
          </button>
        </form>
      </section>

      <!-- 搜索覆盖项目及收藏，加载失败时保留原来的卡片 -->
      <div v-if="loading" class="notice status" role="status">正在加载学习记录…</div>
      <div v-else-if="failed" class="notice" role="alert">
        没能加载学习记录
        <button type="button" class="btn" @click="load">重新加载</button>
      </div>
      <section v-if="hasLibrary" class="library">
        <div class="library-head">
          <h2>{{ term ? "搜索结果" : "我的学习" }}<span>{{ topics.length + (term ? models.length : 0) }}</span></h2>
          <label class="filter">
            <LearnIcon name="search" />
            <input v-model="query" type="search" aria-label="搜索项目和思维模型" placeholder="搜索项目和模型" @keydown.esc="query = ''" />
          </label>
        </div>
        <div v-if="noResults" class="notice" role="status">
          没有匹配的项目或模型
          <button type="button" class="linkish" @click="query = ''">清空搜索</button>
        </div>
        <div v-if="topics.length" class="tiles">
          <article v-for="(item, i) in topics" :key="item.slug" class="tile">
            <button type="button" class="proj" @click="open(item.slug)">
              <span class="tile-icon"><LearnIcon :name="item.course ? 'book' : icons[i % icons.length]" /></span>
              <b>{{ item.title }}</b>
              <span class="summary">{{ item.last || item.scope || item.course?.name }}</span>
              <span class="tile-foot">
                <span v-if="item.preparing" class="status">正在起标题、写底稿</span>
                <span v-else class="action">{{ item.count ? "继续学习" : "进入学习" }}<LearnIcon name="next" /></span>
                <span v-if="!item.preparing" :title="when(item.at)">{{ [item.count + " 个问题", ago(item.at)].filter(Boolean).join(" · ") }}</span>
              </span>
            </button>
            <button type="button" class="pdel" :aria-label="'删除项目 ' + item.title" title="删除项目" @click="remove(item)">
              <LearnIcon name="trash" />
            </button>
          </article>
        </div>
      </section>

      <section v-else-if="!failed && !loading" class="tiles samples" aria-label="示例问题">
        <button v-for="sample in samples" :key="sample.icon" type="button" class="tile proj"
          :aria-pressed="question === sample.title" @click="choose(sample.title)">
          <span class="tile-icon"><LearnIcon :name="sample.icon" /></span>
          <b>{{ sample.title }}</b>
          <span class="summary">{{ sample.detail }}</span>
          <span v-if="question === sample.title" class="action">
            已选用
            <svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"
              stroke-linecap="round" stroke-linejoin="round"><path d="m3 8 3.2 3.2L13 4.5" /></svg>
          </span>
          <span v-else class="action">用这个问题<LearnIcon name="next" /></span>
        </button>
      </section>

      <section v-if="models.length" ref="modelsEl" class="models">
        <h2>思维模型<span>{{ models.length }}</span></h2>
        <div class="tiles">
          <button
            v-for="model in models"
            :key="model.slug + '-' + model.qa + '-' + model.i"
            type="button"
            class="tile model"
            :title="model.alt"
            @click="open(model.slug, model)"
          >
            <div class="dw" v-html="model.preview"></div>
            <b>{{ modelTitle(model.title) }}</b>
            <span>{{ [model.project, when(model.at)].filter(Boolean).join(" · ") }}</span>
          </button>
        </div>
      </section>
    </main>
    <p v-if="store.toast" class="toast" role="status">{{ store.toast }}</p>
  </div>
</template>

<style scoped>
/* 顶栏固定在滚动区域内，点阵底色随视口延展 */
.learning-home {
  height: 100%;
  overflow-y: auto;
  scroll-padding-top: 86px;
}
.home-bar {
  position: sticky;
  top: 0;
  background: var(--sheet);
  z-index: 5;
  border-bottom: 1px solid color-mix(in srgb, var(--rule) 56%, transparent);
}
.home-bar nav, .headline, .library-head, .filter, h2, .action, .tile-foot, .notice, .start {
  display: flex;
  align-items: center;
}
.home-bar nav {
  margin: auto;
  max-width: 1040px;
  height: 58px;
  padding: 0 24px;
  justify-content: space-between;
}
button:not(:disabled) { cursor: pointer; }

/* 让插画的脸与标题对齐，气泡上方留出呼吸空间 */
main {
  width: min(730px, 100% - 40px);
  margin: auto;
  padding: clamp(46px, 8vh, 96px) 0 80px;
}
main.fresh { width: min(650px, 100% - 40px); padding-top: clamp(50px, 10vh, 136px); }
.welcome { text-align: center; }

.headline { justify-content: center; gap: 12px; margin: 8px 0 14px; }
h1 { margin: 22px 0 0; font: 750 34px/1.3 var(--f-display); letter-spacing: -.6px; }
.welcome p { font-size: 15px; color: var(--ink-2); margin-bottom: 26px; }
.ask-row {
  max-width: 650px;
  margin-inline: auto;
  text-align: left;
  border-color: color-mix(in srgb, var(--edge) 68%, var(--rule));
  padding: 10px 10px 10px 22px;
}
.ask-row textarea {
  flex: 1;
  width: 0;
  max-height: 200px;
  padding: 10px 0;
  border: 0;
  outline: 0;
  resize: none;
  font: 16px/24px var(--f-body);
  scrollbar-width: none;
}
/* 输入框里不画滚动条 字多了先长高 */
.ask-row textarea::-webkit-scrollbar { display: none; }
.start {
  gap: 9px;
  justify-content: center;
  border-radius: 13px;
  padding: 0 18px;
  height: 44px;
  background: var(--accent);
  color: var(--accent-ink);
  font-weight: 600;
  font-size: 14px;
}
.start:disabled { background: var(--accent-soft); color: var(--accent); cursor: default; }
.start:enabled:hover { background: color-mix(in srgb, var(--accent) 88%, var(--ink)); }

/* 项目和收藏用双列同宽卡片 */
.library, .models, .samples { margin-top: 38px; }
.library-head { justify-content: space-between; gap: 10px; margin-bottom: 16px; }
h2 { gap: 10px; font-size: 18px; font-weight: 700; }
h2 span { color: var(--accent); background: var(--accent-soft); font-size: 12px; padding: 1px 8px; border-radius: 24px; }
.filter {
  gap: 7px;
  border: 1px solid var(--rule);
  border-radius: 12px;
  padding: 0 11px;
  font-size: 13px;
  color: var(--ink-3);
  background: var(--sheet);
  width: min(48%, 208px);
}
.filter input { outline: none; min-width: 0; flex: 1; height: 37px; color: var(--ink); }
.filter:focus-within { border-color: var(--mint); }
.filter svg, .pdel svg, .action svg { width: 16px; }
.tiles { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.tile {
  min-width: 0;
  position: relative;
  border: 1px solid var(--rule);
  border-radius: 22px;
  background: var(--sheet);
  box-shadow: var(--shadow);
  text-align: left;
  transition: border-color .16s, box-shadow .16s, transform .16s;
}
.proj {
  width: 100%;
  height: 100%;
  min-height: 224px;
  padding: 24px 26px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  border-radius: 22px;
  text-align: left;
}
.tile-icon {
  display: grid;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 13px;
  color: var(--accent);
  background: var(--accent-soft);
  margin-bottom: 14px;
  transition: background-color .16s, color .16s;
}
.tile-icon svg { width: 24px; height: 24px; }
/* 选中状态跟随输入框，修改或清空示例问题就自动取消 */
.tile:focus-visible, .tile:has(:focus-visible) { border-color: var(--edge); }
.tile[aria-pressed="true"] {
  border-color: var(--mint);
  background: color-mix(in srgb, var(--accent-soft) 35%, var(--sheet));
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--mint) 12%, transparent);
}
.tile:focus-visible .tile-icon, .tile:has(:focus-visible) .tile-icon, .tile[aria-pressed="true"] .tile-icon {
  background: var(--mint);
  color: var(--accent-ink);
}
.tile b, .summary {
  display: -webkit-box;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow: hidden;
  overflow-wrap: anywhere;
}
.tile b { font-size: 18px; line-height: 1.45; font-weight: 700; }
.summary { color: var(--ink-2); font-size: 13.5px; line-height: 1.65; margin: 8px 0 18px; }
.tile-foot {
  margin-top: auto;
  gap: 4px 12px;
  width: 100%;
  flex-wrap: wrap;
  justify-content: space-between;
  color: var(--ink-3);
  font-size: 12px;
}
.action { gap: 7px; margin-top: auto; font-size: 13px; font-weight: 600; color: var(--accent); }
.pdel { position: absolute; top: 16px; right: 14px; display: grid; place-items: center; width: 36px; height: 36px; border-radius: 10px; color: var(--ink-3); }
.pdel:hover, .pdel:focus-visible { background: color-mix(in srgb, var(--r-contrast) 8%, var(--sheet)); color: var(--r-contrast); }
.models h2 { margin-bottom: 16px; }
.model { display: grid; align-content: start; gap: 6px; padding: 20px; }
.model .dw { display: grid; align-items: center; height: 154px; overflow: hidden; margin-bottom: 10px; }
.model .dw :deep(svg) { max-height: 154px; }
.model span { font-size: 13px; color: var(--ink-3); overflow-wrap: anywhere; }
.notice { gap: 12px; justify-content: center; margin: 36px 0; font-size: 14px; color: var(--ink-2); }
@media (hover: hover) {
  .tile:hover:not([aria-pressed="true"]) { border-color: var(--edge); box-shadow: 0 9px 18px #123f2910, 0 3px 6px #123f2910; transform: translateY(-2px); }
  .tile:hover .tile-icon { background: var(--mint); color: var(--accent-ink); }
  .tile:not(:hover):not(:focus-within) .pdel { opacity: 0; pointer-events: none; }
}
@media (max-width: 660px) {
  .home-bar nav { padding: 0 16px; }
  .home-bar :deep(.vl-brand) { font-size: 16px; gap: 6px; }
  .home-bar :deep(.vl-brand img) { width: 30px; height: 30px; }
  main, main.fresh { width: calc(100% - 32px); padding: 34px 0 52px; }
  .headline { gap: 6px; margin: 5px 0 12px; }
  .headline .greeting { width: 66px; }
  h1 { font-size: clamp(22px, 7vw, 28px); }
  .welcome p { font-size: 13px; margin-bottom: 21px; }
  .ask-row { padding: 8px 8px 8px 16px; }
  .start { width: 44px; padding: 0; }
  .start span { display: none; }
  .tiles { grid-template-columns: minmax(0, 1fr); gap: 14px; }
  .library, .samples, .models { margin-top: 26px; }
  .proj { min-height: 0; padding: 20px; }
  .tile-icon { width: 40px; height: 40px; margin-bottom: 12px; }
  .summary { margin: 6px 0 14px; }
}
@media (prefers-reduced-motion: reduce) {
  .tile:hover:not([aria-pressed="true"]) { transform: none; }
}
</style>
