// 学习页的状态：项目 问答 提问流 页面切换 备注与复述

import { defineStore } from "pinia"
import { computed, markRaw, reactive, ref } from "vue"

import { askStream, deleteDoc, fetchDocs, fetchFile, fetchSpec, fetchTopic, putDoc, toQas } from "@/api"
import { account } from "@/stores/account"
import type { Anchor, Block, MarkItem, QA, Topic } from "@/types"
import { cloneDeep, ERR, newId, nowIso, sleep, TAGS } from "@/utils/format"
import {
  Draft,
  notesOfQa,
  pageOf,
  pageQAs,
  parentOf,
  qaById,
  retellOf,
  retellPages,
  retellsOf,
  RT
} from "@/utils/pages"
import { buildPrompt, drawingRule } from "@/utils/prompt"
import { answerBlocks, partialBlocks, StreamBuffer } from "@/utils/stream"

// 正在回答的一问 边收边画
export interface Pending {
  q: string
  t: string
  card: boolean
  near?: string
  text: string
  think: string
  status: string
  blocks: Block[]
  ctl: AbortController
}

// 一次提问的选项 卡片里的 near 是课程笔记里靠着的哪一块
export interface AskOptions {
  t?: string
  card?: boolean
  near?: string
}

// 打开的一份资料 陈列层里看
export interface FileView {
  title: string
  text: string
  md: boolean
}

// 本地存的每一步翻到第几页 各条备注打了一半的字
interface LocalState {
  stepAt: Record<string, number>
  inputs: Record<string, string>
  draft?: Draft
}

export const useTopicStore = defineStore("topic", () => {
  const slug = ref("")
  let loadId = 0
  const topic = ref<Topic | null>(null)
  const qas = ref<QA[]>([])
  const spec = ref("")
  const page = ref("")
  const draft = ref<Draft | null>(null)
  const pending = ref<Pending | null>(null)
  const stepAt = ref<Record<string, number>>({})
  const inputs = ref<Record<string, string>>({})
  const toast = ref("")
  const active = ref("")
  const delArm = ref("")
  const fileView = ref<FileView | null>(null)
  const zoomSrc = ref("")
  const cpopT = ref("")

  // 本地存储的键 按项目分开
  const storageKey = (): string => "vl:topic:v1:" + account.value?.id + ":" + slug.value + ":"

  // 读本地存的小状态
  function restoreLocal(): void {
    try {
      const raw = localStorage.getItem(storageKey() + "state")
      if (!raw) return
      const saved = JSON.parse(raw) as Partial<LocalState>
      stepAt.value = saved.stepAt ?? {}
      inputs.value = saved.inputs ?? {}
      if (saved.draft?.t && inputs.value[saved.draft.t]) {
        draft.value = saved.draft
      }
    } catch {
      // 存的东西坏了就当没有
    }
  }

  // 存本地的小状态
  function saveLocal(): void {
    try {
      // 刷新时可恢复尚未答完的提问，不保存流式回答内容
      const savedInputs = { ...inputs.value }
      const item = pending.value
      if (item && !savedInputs[item.t]) {
        savedInputs[item.t] = item.q
      }
      const savedDraft = draft.value && savedInputs[draft.value.t] ? draft.value : undefined
      localStorage.setItem(storageKey() + "state", JSON.stringify({
        stepAt: stepAt.value, inputs: savedInputs, draft: savedDraft
      }))
    } catch {
      // 存不了就算了
    }
  }

  // 弹一句提示 四秒后消失
  let toastTimer = 0
  function say(message: string): void {
    toast.value = message
    window.clearTimeout(toastTimer)
    toastTimer = window.setTimeout(() => {
      toast.value = ""
    }, 4000)
  }

  // 打开一个项目 拉齐项目 问答 回答格式
  async function load(nextSlug: string): Promise<void> {
    const id = ++loadId
    stop()
    slug.value = nextSlug
    topic.value = null
    qas.value = []
    stepAt.value = {}
    inputs.value = {}
    draft.value = null
    page.value = ""
    active.value = ""
    delArm.value = ""
    fileView.value = null
    zoomSrc.value = ""
    cpopT.value = ""
    restoreLocal()
    const [topicRes, specRes, docsRes] = await Promise.all([fetchTopic(nextSlug), fetchSpec(), fetchDocs(nextSlug)])
    if (id !== loadId) {
      return
    }
    topic.value = topicRes.topic
    spec.value = specRes.spec
    qas.value = toQas(docsRes.docs)
    const saved = draft.value as Draft | null
    if (saved) {
      const source = saved.anchor?.qa ?? saved.retell?.qa
      if (!source || !qaById(qas.value, source) || qas.value.some((qa) => qa.thread === saved.t)) {
        draft.value = null
      } else if (saved.anchor) {
        active.value = saved.t
      }
    }
  }

  // 只重拉项目本身 后台开题完成后标题底稿会变
  async function reloadTopic(): Promise<void> {
    if (!slug.value) return
    const id = loadId
    const res = await fetchTopic(slug.value)
    if (id === loadId) {
      topic.value = res.topic
    }
  }

  // 只重拉问答 别的页面存进来的
  async function reloadQas(): Promise<void> {
    if (!slug.value) return
    const id = loadId
    const res = await fetchDocs(slug.value)
    if (id === loadId && !pending.value) {
      qas.value = toQas(res.docs)
    }
  }

  // 当前这一页上的问答
  const pageList = computed<QA[]>(() => pageQAs(qas.value, page.value))

  // 正在回答的是不是这一页的
  const pendingHere = computed<Pending | null>(() =>
    pending.value && pending.value.t === page.value ? pending.value : null
  )
  const pendingOnRoot = computed<Pending | null>(() =>
    pending.value && !pending.value.t && page.value === "" ? pending.value : null
  )

  // 一条回答存下来 失败重试一次
  async function saveQA(qa: QA): Promise<void> {
    const owner = slug.value
    try {
      await putDoc(owner, "qa/" + qa.id, cloneDeep(qa))
    } catch {
      await sleep(500)
      try {
        await putDoc(owner, "qa/" + qa.id, cloneDeep(qa))
      } catch {
        say("没能保存，稍后再试。")
      }
    }
  }

  // 收到一段结束 把问答落盘
  async function settle(item: Pending, blocks: Block[], interrupted: boolean): Promise<void> {
    const qa: QA = { id: newId(), at: nowIso(), q: item.q, blocks }
    if (item.t) qa.thread = item.t
    if (item.near) qa.near = item.near
    const activeDraft = draft.value && draft.value.t === item.t ? draft.value : null
    if (activeDraft?.anchor) qa.anchor = activeDraft.anchor
    if (activeDraft?.retell) qa.retell = activeDraft.retell
    if (interrupted) qa.interrupted = true
    // 正在回答时翻过的页码记到这个问答名下
    for (const key of Object.keys(stepAt.value)) {
      if (!key.startsWith("pending:")) continue
      stepAt.value[qa.id + ":" + key.slice(8)] = stepAt.value[key]
      delete stepAt.value[key]
    }
    qas.value.push(qa)
    if (draft.value && draft.value.t === item.t) draft.value = null
    pending.value = null
    saveLocal()
    await saveQA(qa)
  }

  // 问一个问题 流式回答画出来
  async function ask(question: string, opt: AskOptions = {}): Promise<void> {
    const text = String(question || "").trim()
    const t = opt.t != null ? opt.t : page.value
    if (!text) return
    if (pending.value) {
      say("上一个问题还在回答，等它答完。")
      return
    }
    if (!topic.value) return
    const item: Pending = {
      q: text,
      t,
      card: !!opt.card,
      near: opt.near,
      text: "",
      think: "",
      status: "",
      blocks: [],
      ctl: markRaw(new AbortController())
    }
    // 后面的改动都要走响应式代理 直接改原始对象页面不会跟着刷新
    const live = reactive(item)
    pending.value = live
    if (opt.card) {
      delete inputs.value[t]
    }
    saveLocal()
    const buffer = new StreamBuffer()
    let errorCode = ""
    // 多页图收齐并通过校验前保留正文和画布，避免每收到半页就收起整张图
    let waitingForDrawing = false
    // 一帧最多刷一次界面 一段流里几十个增量只重画一两次
    let thinkBuf = ""
    let frame = 0
    const paint = (): void => {
      frame = 0
      live.think = thinkBuf
      live.text = buffer.text
      const preview = partialBlocks(buffer.text)
      const at = preview.findIndex((block) => block.t === "view" && (block.kind === "draw" || block.kind === "steps"))
      waitingForDrawing = at >= 0
      live.blocks = waitingForDrawing ? preview.slice(0, at + 1) : preview
    }
    const soon = (): void => {
      if (frame || waitingForDrawing) return
      frame = requestAnimationFrame(paint)
    }
    const prompt = buildPrompt(text, t, item.card, {
      topic: topic.value,
      spec: spec.value,
      qas: qas.value,
      draft: draft.value
    })
    const run = (content: string, tools: boolean): Promise<string> => askStream(
      slug.value,
      [{ role: "user", content }],
      {
        signal: item.ctl.signal,
        tools,
        onEvent: (event) => {
          if (typeof event.think === "string") {
            if (!tools) return
            // 思考过程边到边显示 不落盘 答完就收掉
            thinkBuf += event.think
            soon()
          } else if (typeof event.delta === "string") {
            buffer.push(event.delta)
            // 补画只在后台收集，成功后整组替换，失败时保留原回答
            if (!tools) return
            live.status = ""
            soon()
          } else if (typeof event.status === "string") {
            buffer.setStatus(event.status, !!event.reset)
            if (!tools) return
            live.status = event.status
            if (event.reset) {
              waitingForDrawing = false
              thinkBuf = ""
              live.text = ""
              live.think = ""
              live.blocks = []
            }
          } else if (event.error) {
            errorCode = event.error
            if (typeof event.text === "string" && event.text) {
              buffer.text = event.text
              live.text = event.text
            }
          }
        }
      }
    )
    let fallback: Block[] = []
    const retell = !!retellOf(qas.value, draft.value, t)
    // 备注卡片允许简答，存文件的请求不能因补图而再次执行
    const illustrated = (blocks: Block[]): boolean => item.card ||
      blocks.some((block) => block.t === "saved" || (block.t === "view" && block.kind === (retell ? "draw" : "steps")))
    const clearFrame = (): void => {
      if (frame) {
        cancelAnimationFrame(frame)
        frame = 0
      }
    }
    try {
      const complete = await run(prompt, true)
      clearFrame()
      if (pending.value !== live) {
        return
      }
      let blocks = answerBlocks(complete)
      if (!illustrated(blocks)) {
        // 只补一次，保留原问题、上下文和可用正文，禁止补画时重复调用工具
        fallback = answerBlocks(complete, true)
        if (!waitingForDrawing) {
          live.blocks = blocks
          live.status = "正在补充图解…"
          live.think = ""
        }
        buffer.setStatus("", true)
        thinkBuf = ""
        const retry = await run(prompt + "\n\n上次图解缺失或未通过验收。请重新直接回答「" + text +
          "」，用步骤独立 SVG 拆开难放的内容；逐行分开图中文字，保证每段文字都在画布和卡片内，互不重叠。图旁可以放步骤讲解。" + drawingRule(false, retell), false)
        clearFrame()
        if (pending.value !== live) {
          return
        }
        const repaired = answerBlocks(retry, true)
        blocks = illustrated(repaired) || !fallback.length ? repaired : fallback
      }
      if (!blocks.length) {
        errorCode = "invalid_answer"
        throw new Error("没有可显示的内容")
      }
      live.blocks = blocks
      await settle(live, blocks, !illustrated(blocks))
    } catch (error) {
      clearFrame()
      if (pending.value !== live) {
        return
      }
      const aborted = item.ctl.signal.aborted
      const blocks = fallback.length ? fallback : answerBlocks(buffer.text, true)
      if (blocks.length && !aborted) {
        await settle(live, blocks, true)
      } else {
        if (pending.value === live) pending.value = null
        // 停掉或没收到东西 把问题放回原处 还能改一改再问
        if (!(inputs.value[t] || "").trim()) {
          inputs.value[t] = text
          saveLocal()
        }
      }
      if (!errorCode && !aborted) {
        errorCode = (error as { code?: string })?.code || "upstream_error"
      }
      if (errorCode && errorCode !== "cancelled") say(ERR[errorCode] || ERR.upstream_error)
    }
  }

  // 停掉正在回答的这一问
  function stop(): void {
    const item = pending.value
    if (!item) {
      return
    }
    pending.value = null
    item.ctl.abort()
    if (!inputs.value[item.t]?.trim()) {
      inputs.value[item.t] = item.q
    }
    saveLocal()
  }

  // 现在停在哪一页
  function goPage(next: string): void {
    page.value = next
    active.value = ""
  }

  // 选中一段 开一条备注 还没问出去
  function startNote(qaId: string, anchor: Anchor): void {
    if (draft.value && pending.value && pending.value.t === draft.value.t) {
      say("上一个问题还在回答，等它答完。")
      return
    }
    const t = newId()
    draft.value = { t, anchor: { ...anchor, qa: qaId } }
    active.value = t
  }

  // 把正在写的备注草稿丢掉 有字或者还在回答就先留着
  function dropDraft(): boolean {
    const item = draft.value
    if (!item || item.retell) return false
    if ((inputs.value[item.t] || "").trim()) return false
    if (pending.value && pending.value.t === item.t) return false
    draft.value = null
    if (active.value === item.t) active.value = ""
    if (page.value === item.t) page.value = ""
    return true
  }

  // 在这个回答上开一页复述
  function startRetell(qaId: string): void {
    const t = newId()
    draft.value = { t, retell: { qa: qaId } }
    page.value = t
  }

  // 这一页的第一个问答 颜色和锚点都记在它身上
  function headOfPage(t: string): QA | null {
    return qas.value.find((qa) => qa.thread === t && (qa.anchor || qa.retell)) ?? null
  }

  // 给这一页换个颜色
  async function setColor(t: string, color: string): Promise<void> {
    if (!t) return
    const head = headOfPage(t)
    if (!head) return
    const next = TAGS.some(([key]) => key === color) ? color : ""
    head.color = next || undefined
    if (!next) delete head.color
    await saveQA(head)
  }

  // 点开的是哪条备注 右栏卡片和原文里的锚点跟着亮
  function activate(t: string): void {
    active.value = t || ""
  }

  // 复述页 最近说过话的在前
  const retells = computed<string[]>(() => retellPages(qas.value, draft.value, page.value))

  // 复述过这个回答的页
  function retellsOfQa(qaId: string): string[] {
    return retellsOf(qas.value, draft.value, page.value, qaId)
  }

  // 在一个回答上开复述页 已经复述过就回到那一页
  function openRetell(qaId: string): void {
    const existed = retellsOfQa(qaId)
    if (existed.length) {
      page.value = existed[0]
      active.value = ""
      return
    }
    if (draft.value && draft.value.retell && draft.value.retell.qa === qaId) {
      page.value = draft.value.t
      return
    }
    startRetell(qaId)
  }

  // 打开一份资料 陈列层里看它
  async function openFile(name: string): Promise<void> {
    const clean = String(name || "").replace(/^files\//, "")
    if (!clean) return
    try {
      const res = await fetchFile(slug.value, clean)
      fileView.value = { title: res.name || clean, text: res.text || "", md: /\.(md|markdown)$/i.test(clean) }
    } catch {
      say("打不开这个文件。")
    }
  }

  // 这条备注连同它下面挂着的备注 一共哪些页
  function pagesUnder(t: string): string[] {
    const out = [t]
    for (let i = 0; i < out.length; i++) {
      for (const qa of pageQAs(qas.value, out[i])) {
        for (const note of notesOfQa(qas.value, draft.value, qa.id)) {
          if (!out.includes(note.t)) out.push(note.t)
        }
      }
    }
    return out
  }

  // 点第一下按钮变成确定删除 过五秒自己恢复
  let armTimer = 0
  function armDelete(t: string): void {
    window.clearTimeout(armTimer)
    delArm.value = t
    armTimer = window.setTimeout(() => {
      delArm.value = ""
    }, 5000)
  }

  // 收起确认删除
  function disarmDelete(): void {
    window.clearTimeout(armTimer)
    delArm.value = ""
  }

  // 删除按钮上写什么
  function delLabel(t: string): string {
    if (delArm.value !== t) return "删除"
    const more = pagesUnder(t).length - 1
    return more ? "连下面 " + more + " 条备注一起删" : "确定删除"
  }

  // 删掉一条备注 下面挂着的备注一路跟着删 带的锚点的最后删
  async function deleteNote(t: string): Promise<void> {
    disarmDelete()
    const ts = pagesUnder(t)
    if (pending.value && ts.includes(pending.value.t)) {
      say("这条备注里还在回答，等它答完再删。")
      return
    }
    const gone = qas.value
      .filter((qa) => ts.includes(pageOf(qa)))
      .sort((a, b) => Number(!!a.anchor) - Number(!!b.anchor) || ts.indexOf(pageOf(b)) - ts.indexOf(pageOf(a)))
    if (ts.includes(page.value)) page.value = parentOf(qas.value, draft.value, t)
    qas.value = qas.value.filter((qa) => !gone.includes(qa))
    if (draft.value && ts.includes(draft.value.t)) draft.value = null
    if (ts.includes(active.value)) active.value = ""
    for (const key of ts) delete inputs.value[key]
    saveLocal()
    for (let i = 0; i < gone.length; i++) {
      try {
        await deleteDoc(slug.value, "qa/" + gone[i].id)
      } catch {
        const have = new Set(qas.value.map((qa) => qa.id))
        const back = gone.slice(i).filter((qa) => !have.has(qa.id))
        qas.value = qas.value.concat(back).sort((a, b) => String(a.at).localeCompare(String(b.at)))
        say("没能删完，稍后再试。")
        return
      }
    }
  }

  // 给一个回答或问题加一条标记 和已有的连上了就合成一条
  async function addMark(qaId: string, where: "a" | "q", start: number, end: number, full: string): Promise<void> {
    const qa = qaById(qas.value, qaId)
    if (!qa) return
    let from = Math.min(start, end)
    let to = Math.max(start, end)
    if (to <= from) return
    const key = where === "q" ? "qmarks" : "marks"
    const keep: MarkItem[] = []
    for (const item of qa[key] || []) {
      if (item.end < from || item.start > to) keep.push(item)
      else {
        from = Math.min(from, item.start)
        to = Math.max(to, item.end)
      }
    }
    const text = full.slice(from, to)
    if (!text.trim()) return
    qa[key] = keep.concat([{ start: from, end: to, text }]).sort((a, b) => a.start - b.start)
    await saveQA(qa)
  }

  // 去掉一个回答或问题上的一条标记
  async function removeMark(qaId: string, where: "a" | "q", index: number): Promise<void> {
    const qa = qaById(qas.value, qaId)
    if (!qa) return
    const key = where === "q" ? "qmarks" : "marks"
    const list = qa[key]
    if (!list || !list[index]) return
    list.splice(index, 1)
    if (!list.length) delete qa[key]
    await saveQA(qa)
  }

  // 复述页里画好的图收进思维模型 再点一次取消
  async function toggleKeep(qaId: string, blockIndex: number): Promise<void> {
    const qa = qaById(qas.value, qaId)
    if (!qa) return
    const block = qa.blocks[blockIndex]
    if (!block || block.t !== "view") return
    const kept = (block as { kept?: string }).kept
    if (kept) delete (block as { kept?: string }).kept
    else (block as { kept?: string }).kept = nowIso()
    await saveQA(qa)
  }

  // 这一页正在写的输入框内容
  function setInput(t: string, value: string): void {
    inputs.value[t] = value
    saveLocal()
  }

  // 一步翻页后记下来
  function setStepAt(key: string, value: number): void {
    stepAt.value[key] = value
    saveLocal()
  }

  // 当前页是不是复述页
  const onRetellPage = computed<boolean>(() => !!retellOf(qas.value, draft.value, page.value))

  // 当前页有没有锚点备注
  const pageIsNote = computed<boolean>(() => !!page.value && !onRetellPage.value)

  // 开头那一页上挂的备注页数
  const noteCount = computed<number>(() => qas.value.filter((qa) => qa.thread && qa.anchor).length)

  // 这一页有没有问答
  const pageEmpty = computed<boolean>(() => pageList.value.length === 0)

  return {
    slug,
    topic,
    qas,
    spec,
    page,
    draft,
    pending,
    stepAt,
    inputs,
    toast,
    active,
    delArm,
    fileView,
    zoomSrc,
    cpopT,
    pageList,
    pendingHere,
    pendingOnRoot,
    onRetellPage,
    pageIsNote,
    noteCount,
    pageEmpty,
    retells,
    load,
    reloadTopic,
    reloadQas,
    ask,
    stop,
    goPage,
    startNote,
    dropDraft,
    startRetell,
    headOfPage,
    setColor,
    activate,
    retellsOfQa,
    openRetell,
    openFile,
    pagesUnder,
    armDelete,
    disarmDelete,
    delLabel,
    deleteNote,
    addMark,
    removeMark,
    toggleKeep,
    setInput,
    setStepAt,
    saveQA,
    say
  }
})
