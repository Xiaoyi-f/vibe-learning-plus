// 拼给 AI 的材料

import type { QA, Topic, ViewBlock } from "@/types"
import { KINDS, str } from "@/utils/format"
import { anchorOf, answerText, Draft, pageOf, pageQAs, pathTo, qaById, retellOf, RT } from "@/utils/pages"

// 一次问答的梗概 给 AI 看前面聊过什么
export function qaGist(qa: QA): string {
  const views = qa.blocks
    .filter((block) => block.t === "view")
    .map((block) => {
      const view = block as ViewBlock
      return (view.title ? "「" + view.title + "」" : KINDS[view.kind] || "") + (view.alt ? "：" + view.alt : "")
    })
  const answer = answerText(qa).slice(0, 400)
  return "问：" + qa.q + "\n答：" + answer + (views.length ? "\n配的图：" + views.join("、") : "")
}

// 这一页一路是怎么长出来的 每一步选中了哪一段
export function chainTo(qas: QA[], draft: Draft | null, t: string): string[] {
  return pathTo(qas, draft, t)
    .map((page) => {
      const anchor = anchorOf(qas, draft, page)
      const source = anchor ? qaById(qas, anchor.qa) : null
      if (!anchor) return ""
      return (
        "他在「" +
        (source ? source.q : "") +
        "」的回答里选中了「" +
        anchor.text +
        "」来问。" +
        (source ? "\n那条回答是：" + answerText(source).slice(0, 500) : "")
      )
    })
    .filter(Boolean)
}

// 复述页：把要复述的那个回答连同它的来路一起给它
export function retellBrief(qas: QA[], draft: Draft | null, t: string): string {
  const retell = retellOf(qas, draft, t)
  const source = retell ? qaById(qas, retell.qa) : null
  if (!source) return "【这是一页复述】他想复述的那个回答找不到了，照他说的来。"
  const views = source.blocks
    .filter((block) => block.t === "view")
    .map((block) => {
      const view = block as ViewBlock
      const head = "图「" + (view.title || KINDS[view.kind] || "") + "」" + (view.alt ? "：" + view.alt : "")
      const svg = (view.kind === "draw" || view.kind === "steps") && str(view.svg) ? "\n" + view.svg : ""
      return head + svg
    })
  const siblings = pageQAs(qas, pageOf(source))
  const position = siblings.indexOf(source)
  const before = siblings.slice(Math.max(0, position - 4), Math.max(0, position)).map(qaGist)
  const chain = chainTo(qas, draft, pageOf(source))
  return (
    "【这是一页复述】他在下面这个回答上点了「复述」，到这一页用自己的话讲他理解的模型。原来的回答他这时看不到。照回答格式里「复述」那一节做。\n\n" +
    "【他要复述的回答】\n问：" +
    source.q +
    "\n答：" +
    answerText(source) +
    (views.length ? "\n" + views.join("\n") : "") +
    (chain.length ? "\n\n【这个回答是怎么来的】\n" + chain.join("\n接着，") : "") +
    (before.length ? "\n\n【同一页里在它前面的问答】\n" + before.join("\n\n") : "")
  )
}

// 主问用分步图，侧栏和复述保留各自的版式
export function drawingRule(card: boolean, retell: boolean): string {
  const companion = "最后单独输出一行 {\"t\":\"companion\",\"md\":\"……\"}。用小山的口吻，贴着这次问答自然地聊一句，12 到 36 个字，可以俏皮地追问一个具体细节，不评价学习者。"
  if (card) return "按备注卡片要求简明回答选中的那一段。" + companion
  if (retell) return "按复述要求用 draw 画出学习者的理解，必要时再画修正后的模型。" + companion
  return "先用 text 直接回答当前问题，再用 steps 画出 3 到 6 步，每步写 say。" +
    "简单模型用顶层 svg，从第一步开始有图形，每步用 data-step 新增图形。" +
    "路线或复杂模型必须逐页画，每个步骤都写独立的 svg，一页一个场景。只有短标签放图内，长说明、练习和过关标准放在 say 里。" +
    "每幅 SVG 保留边距和清楚的字号，不越界、不遮挡，不要只写文字或空图框。" + companion
}

const FOLLOW_UPS = new Set(["继续", "继续讲", "接着说", "然后呢", "还有呢", "举例", "再解释", "展开说", "详细讲", "为什么", "怎么样"])
const STOP_TERMS = new Set(["什么", "怎么", "如何", "为什么", "是否", "是不是", "怎样", "请问", "讲讲", "解释", "介绍", "一下", "学习", "知识", "主题", "问题"])

// 比较有内容的词，避免新问题沿用旧项目的底稿和标题
function topicTerms(value: string): Set<string> {
  const terms = new Set<string>()
  const normalized = value.toLowerCase()
  for (const match of normalized.matchAll(/[a-z0-9]+/g)) {
    if (!STOP_TERMS.has(match[0])) terms.add(match[0])
  }
  for (const match of normalized.matchAll(/[\u3400-\u9fff]+/g)) {
    const run = match[0]
    if (run.length === 1 && !STOP_TERMS.has(run)) terms.add(run)
    for (let index = 0; index < run.length - 1; index++) {
      const term = run.slice(index, index + 2)
      if (!STOP_TERMS.has(term)) terms.add(term)
    }
  }
  return terms
}

function relatesToTopic(question: string, topic: Topic): boolean {
  if (FOLLOW_UPS.has(question.replace(/[？?！!。.\s]/g, ""))) return true
  const asked = topicTerms(question)
  if (!asked.size) return true
  const context = topicTerms([topic.title, topic.scope, topic.brief].join(" "))
  return Array.from(asked).some((term) => context.has(term))
}

// 拼出这一次要发给 AI 的整段材料
export function buildPrompt(question: string, t: string, card: boolean, ctx: {
  topic: Topic
  spec: string
  qas: QA[]
  draft: Draft | null
}): string {
  const { topic, spec, qas, draft } = ctx
  const recent = pageQAs(qas, t)
    .filter((qa) => qa.q.trim() !== question.trim())
    .filter((qa) => !!t || relatesToTopic(qa.q, topic))
    .slice(-5)
    .map(qaGist)
    .join("\n\n") || "（这一页还没有问答）"
  const sources =
    (topic.sources ?? [])
      .map((item) => "- " + (item.path || item.url) + (item.note ? "：" + item.note : ""))
      .join("\n") || "（没有指定）"
  const chain = chainTo(qas, draft, t)
  const isRetell = !!retellOf(qas, draft, t)
  const inRetell = !isRetell ? pathTo(qas, draft, t).find((page) => retellOf(qas, draft, page)) : undefined
  const useContext = !!t || isRetell || relatesToTopic(question, topic)
  return [
    "你是学习者的导师。直接帮助学习者弄懂他最后提出的问题。先读清楚问题，再回答。不要因为项目标题、旧回答或历史记录而替换问题。",
    "项目底稿和旧回答只作参考，不能当成事实依据。发现其中有错误、含糊或与可靠知识冲突时，优先给准确的回答，并简要说明需要修正的地方。",
    "学习者：" + (topic.learner || "没有说明"),
    useContext ? "当前项目主题：" + topic.title + (topic.scope ? "。范围：" + topic.scope : "") : "",
    useContext ? "资料在哪（只有 files/ 可以写）：\n" + sources : "",
    useContext && topic.brief ? "【只在问题与项目相关时参考底稿】\n" + topic.brief : "",
    "【回答格式】\n" + spec,
    isRetell ? retellBrief(qas, draft, t) : "",
    inRetell ? "【这一页在一页复述里】他在复述时选中一段接着问。" : "",
    chain.length ? "【这一页是怎么来的】这是一条备注，他选中一段文字问出来的，围绕那一段回答：\n" + chain.join("\n接着，") : "",
    useContext ? "【这一页最近的问答，只供理解上下文】\n" + recent : "",
    card ? "【这次的回答显示在侧栏的备注卡片里】卡片很窄，照回答格式里「备注卡片」那一节答。" : "",
    (isRetell || inRetell ? "【他现在说】\n" : "【他现在问】\n") + question,
    "【当前问题，必须直接回答】\n" + question,
    "这是最高优先级要求。项目和历史内容只是参考。无论材料里讨论什么，都必须回应上面的当前问题。"
      + (useContext ? "" : "这条问题与当前项目无关。不要提到旧项目、旧问题或旧底稿。"),
    drawingRule(card, isRetell),
    "只输出 JSON 行。SVG 属性全部用单引号，svg 是一个完整的字符串，内部不要出现原始换行。不要输出代码围栏、草稿或格式说明。"
  ]
    .filter(Boolean)
    .join("\n\n")
}

// 复述合集页不需要拼原文 这里留给以后判断用
export const isCollection = (t: string): boolean => t === RT
