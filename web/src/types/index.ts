// 数据类型 与后端 schemas 及磁盘上的 topic.json data/qa 对齐

// 项目里的一段资料 文件路径或网页地址
export interface SourceItem {
  path?: string
  url?: string
  note?: string
}

// 视频课信息 只有课程项目才有
export interface CourseInfo {
  id?: string
  name?: string
  teacher?: string
  no?: number
  total?: number
  duration?: string
  video?: string
}

// 一个学习项目 对应磁盘上一份 topic.json
export interface Topic {
  slug: string
  title: string
  scope?: string
  learner?: string
  brief?: string
  sources?: SourceItem[]
  starters?: string[]
  createdAt?: string
  preparing?: boolean
  course?: CourseInfo | null
}

// 一张图 种类决定用哪个画法
export interface ViewBlock {
  t: "view"
  kind: string
  title?: string
  alt?: string
  svg?: string
  [key: string]: unknown
}

// 文字块
export interface TextBlock {
  t: "text"
  md: string
}

// 学习伙伴单独显示的回应 不混进问答正文
export interface CompanionBlock {
  t: "companion"
  md: string
}

// 存文件提示
export interface SavedBlock {
  t: "saved"
  path: string
  note?: string
  [key: string]: unknown
}

// 折叠块 课程笔记用
export interface FoldBlock {
  t: "fold"
  kind?: string
  title: string
  md: string
  [key: string]: unknown
}

// 截图里的一张图
export interface ImgItem {
  src?: string
  caption?: string
  note?: string
}

// 截图块 视频课的板书或课件
export interface ImgBlock {
  t: "img"
  items?: ImgItem[]
  [key: string]: unknown
}

// 回答里的一块 可能是文字 图 截图 存档提示或折叠块
export type Block = TextBlock | CompanionBlock | ViewBlock | SavedBlock | FoldBlock | ImgBlock

// 回答或问题里的一段标记 按文字里的位置记
export interface MarkItem {
  start: number
  end: number
  text: string
}

// 学习者选中原文后长出来的一条备注 记着锚点位置
export interface Anchor {
  qa: string
  start: number
  end: number
  text: string
}

// 复述页的来路 指向被复述的那个回答
export interface Retell {
  qa: string
}

// 课程笔记的一块
export interface LessonRef {
  part: string
  no?: number
  raw?: string
}

// 一次问答
export interface QA {
  id: string
  at: string
  q: string
  thread?: string
  near?: string
  anchor?: Anchor
  retell?: Retell
  blocks: Block[]
  interrupted?: boolean
  color?: string
  marks?: MarkItem[]
  qmarks?: MarkItem[]
  lesson?: LessonRef
  kept?: string
  extra?: { blocks?: Block[] }[]
}

// 首页上的一个项目摘要
export interface TopicSummary {
  slug: string
  title: string
  scope: string
  count: number
  last: string
  at: string
  preparing: boolean
  course: CourseInfo | null
}

// 首页上收进思维模型的一张图
export interface MindModel {
  slug: string
  project: string
  qa: string
  thread: string
  i: number
  title: string
  alt: string
  svg: string
  at: string
}

// 首页数据
export interface HomeData {
  topics: TopicSummary[]
  models: MindModel[]
  page: string
}

// 回答格式与页面版本
export interface SpecData {
  spec: string
  page: string
}

// 文档列表里的一项 文档本体是问答或其它记录
export interface DocItem {
  id: string
  data: QA
}

// 项目文件列表里的一项
export interface FileItem {
  name: string
  size: number
  mtime: number
}

// 版本号 每两秒轮询一次
export interface RevData {
  page: string
  topic: number
  files: string
  docs: Record<string, number>
}

// 提问的一轮对话
export interface Turn {
  role: "user" | "assistant"
  content: string
}
