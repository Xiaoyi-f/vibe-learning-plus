# 文件格式

## 账号与存储

MySQL 数据库 `vibe_learning` 由应用启动时建表。项目数据根目录由 `VIBE_LEARNING_HOME` 指定，Docker 中为 `/data`。

| 表 | 用途 |
|---|---|
| `accounts` | 账号 ID、唯一邮箱、Argon2 密码哈希、唯一项目目录标识及创建时间 |
| `sessions` | 会话摘要、账号 ID 和到期时间。登录有效期为 7 天，退出时删除当前会话，重置密码后删除该账号全部会话 |
| `challenges` | 图片或邮箱验证码的校验摘要、剩余次数、到期时间。图片有效期 3 分钟且仅用一次，邮箱验证码有效期 10 分钟，最多尝试 5 次 |
| `auth_limits` | 验证码、登录等操作的频率计数与到期时间 |

`GET /api/auth/session` 获取登录状态和发信配置状态，`GET /api/auth/captcha` 获取图片验证码。发送邮箱验证码、注册、登录、重置密码、退出分别使用 `POST /api/auth/code`、`register`、`login`、`reset`、`logout`，均位于 `/api/auth/` 下。学习接口要求有效的 `vl_session` Cookie。

新账号使用 `_accounts/<账号 ID>/` 作为项目目录。注册邮箱与 `mail.env` 中明确指定的 `VL_OWNER_EMAIL` 相符并验证成功时，唯一的 `legacy` 标识将该账号绑定到原项目目录。未绑定时原项目保留，用户无法访问。改动邮箱配置不会自动重新分配已有目录。

## 项目文件

下表中 `settings.json` 在数据根目录共享，项目和个人资料路径均以各自账号的目录为准。

| 文件 | 谁写 | 内容 |
|---|---|---|
| `profile.json` | 学习者（可选） | `{"learner": "学习者是谁、喜欢怎么学"}`，新开的项目都带上这段；没有就用默认的 |
| `settings.json` | 管理员 | `ai` 段配置共享模型，缺失时提示 `no_ai`。文件工具仅访问当前项目，旧版 `readAnywhere` 已停用 |
| `server.log` | 旧版 Node 服务 | 旧版写的日志；Web 版写到 `server/logs/app.log`（`LOG_DIR` 可改），不再写这里 |
| `<slug>/topic.json` | 首页开项目时服务写，后台开题再补全 | 项目名、学习者、资料在哪、底稿、起步问题 |
| `<slug>/data/qa/<id>.json` | 页面写 | 一次问答 |
| `<slug>/files/` | 页面上的 AI 写 | 学习者让它存下的资料（Markdown） |
| `<slug>/media/`、`<slug>/source/` | 做课程的工具 | 只有课程项目有：笔记里的截图；老师的原话，一块一份 |
| `_course/…` | 做课程的工具 | 只有课程项目有。下划线开头，不算项目 |
| `_deleted/<日期时间>-<slug>/` | 服务 | 首页上删掉的项目，整个挪到这里，首页不再列。挪回数据目录、去掉前面的日期时间就找回来了。下划线开头，不算项目 |
| `_deleted/<slug>-备注/qa/<id>.json` | 服务 | 学习页上删掉的备注（连同挂在它下面的备注），每个问答挪到这里。挪回 `<slug>/data/qa/` 就找回来了 |

学习页是打包好的静态前端（`web/dist`），由服务一起发，不再往数据目录里生成 `index.html`。以前留下的 `index.html`、`meta.json` 没用了，留着不影响。

学习者的问答和资料，不改不删，除非学习者要求。改数据前先看清每个文件是谁写的，学习者可能刚在页面上问过。

## topic.json

```jsonc
{
  "schema": 2,
  "slug": "mvs1j7ovsvz",             // 小写字母、数字、连字符；和目录名一样
  "title": "VS Code 怎么用",          // 主题名，短
  "scope": "这次想弄懂什么，一句话",
  "learner": "学习者是谁、会什么、为什么学、喜欢怎么学",
  "sources": [                        // 项目资料或网址，文件读取仅限当前项目目录
    { "path": "files/my-site", "note": "他自己的代码，主要逻辑在哪个文件" },
    { "url": "https://code.visualstudio.com/docs", "note": "官方文档" }
  ],
  "brief": "底稿：整理好的事实、数字、学习者自己的情况。页面上的 AI 每次都会读到",
  "starters": ["可以从这里问起的问题，2 到 4 个"],
  "createdAt": "2026-10-27T00:00:00.000Z",
  "preparing": true,                  // 只在刚开的项目上：后台还在起标题、写底稿；两路都写成后去掉（不会写错误字段，没写成自己重试）
  "course": {                         // 只有课程项目有（做课程的工具写，公开版不带这个工具）：一门视频课的一集
    "id": "python",                   // 课的 id：同一门课的几集写一样的，首页按它收成一张卡片，这门课的页在 /_course/<id>/
    "name": "某门课", "no": 1, "total": 9, "teacher": "谁讲的",
    "duration": "2:02:28",            // 视频多长
    "video": "/Users/me/Movies/…/01.mp4"  // 视频文件；页面从 <slug>/video 播放，能拖进度条
  }
}
```

`sources` 里有敏感文件（密钥、密码）时，在 `note` 里写明「只看结构，不写出来」。

## data/qa/<id>.json：一次问答

```jsonc
{
  "id": "q1a17c555744",               // 和文件名一样
  "at": "2026-10-27T00:00:00.000Z",
  "q": "学习者的问题",
  "thread": "mvqp1x2abc",              // 可选：在哪条备注那一页里；没有就是开头那一页
  "anchor": { "qa": "<问答 id>", "start": 30, "end": 38, "text": "选中的那段" },  // 只有一条备注的第一个问答有：从哪个问答的回答里、哪一段长出来
  "retell": { "qa": "<问答 id>" },      // 只有一页复述的第一个问答有：复述的是哪个回答。复述页也用 thread 记一页，但不挂在原文下面
  "lesson": { "part": "learn", "no": 2, "from": 1260, "to": 3900, "raw": "/…/source/块2 ….md" },
                                       // 只有课程项目的笔记有（做课程的工具写）：part 是 pre（预习）、learn（学）、review（复习）；
                                       // 学的那几块还有第几块、视频里从几秒到几秒、这一块老师原话的文件。笔记不算学习者问的问题
  "near": "<笔记的问答 id>",            // 只在课程项目开头那一页上学习者问的问题上：问的时候正在看笔记的哪一块，回答就接在那一块后面
  "color": "red",                      // 可选，只在带 anchor 或 retell 的那个问答上：学习者给这一页（这条备注）标的颜色，red、pink、coral、orange、brown、sand、lime、green、mint、teal、cyan、sky、indigo、violet、purple、magenta、gray、slate 之一
  "blocks": [                          // 回答本身：text、view、saved；可选 companion 单独显示在学习伙伴气泡。格式见 answer-spec.md。课程笔记还可有 img、fold 和一步一张图的 steps，见下面
    { "t": "text", "md": "……" },
    { "t": "view", "kind": "flow", "…": "…" }
  ],
  "interrupted": true,                 // 可选：回答中途断了，存下的是收到的部分
  "marks": [                           // 可选：学习者在这个回答里标黄的地方
    { "start": 12, "end": 40, "text": "标记的原文" }  // 在回答文字（textContent）里的位置；对不上时按原文找
  ],
  "qmarks": [                          // 可选：学习者在自己的问题里标黄的地方，位置算在问题文字 q 里
    { "start": 0, "end": 4, "text": "标记的原文" }
  ]
}
```

`blocks` 里复述页上 AI 画的图（`kind: "draw"`），学习者点了「收进思维模型」，会多一个 `"kept": "<收进来的时间>"`，首页的「思维模型」一栏就列这些图；再点一下取消，字段删掉。

一步步翻的图（`kind: "steps"`，「上一步」「下一步」翻）有两种图法。每一页的话有两种放法：`say` 是页面讲解（若句子已经标在 SVG 里，页面不重复显示）；`md` 是旧写法，显示在图上面。复杂图可以让每个步骤带自己的 `svg`，一页只展示一幅图；简单图仍可共用顶层 SVG 并用 `data-step` 分层。

- 页面上的 AI 回答可使用共享图或逐页图：`{"t":"view","kind":"steps","title":"……","alt":"……","steps":[{"say":"第 1 页图旁的讲解","svg":"<svg…>"},{"say":"第 2 页图旁的讲解","svg":"<svg…>"}]}`。逐页图只显示当前步骤的 SVG，长路线因此能分开排版。共享图仍可用顶层 `svg`；图层标 `data-step="2"` 或 `data-step="2-3"`，讲解可以画在图里并标 `data-say="2"`。学习伙伴另用 `{"t":"companion","md":"一句短回应或关联追问"}` 存在同一 `blocks`，显示在侧栏气泡，不显示在回答正文。
- 课程笔记用的（做课程的工具写）：一页一张图，`steps` 里每页带自己的 `svg`：`{"t":"view","kind":"steps","title":"……","alt":"……","steps":[{"svg":"<svg…>","say":"这一页图里那句话"}]}`。前面几页的话变淡，画图时就画好。

课程笔记里另外两种块（只有做课程的工具写，页面上的 AI 不用）：

- `{"t":"img","items":[{"src":"media/文件名.jpg","caption":"说明"}]}`：一排截图，点了看大图。
- `{"t":"fold","kind":"raw"|"quiz","title":"……","md":"……"}`：折起来的一段。raw 是老师原话，quiz 是自测题（标题是题目，点开是答案）。

文字里的时间（`0:41`、`0:41:12`，时:分 或 时:分:秒；`0:21–1:05` 算一个）在课程项目里会变成能点的链接，点了视频跳过去。

一页复述也是 `thread` 相同的一串问答，第一个带 `retell`。它在复述合集下面，不在原文那一页的侧栏里。

一条备注就是 `thread` 相同的一串问答；它挂在 `anchor.qa` 那个问答的回答上，那个问答在哪一页，备注就在哪一页的侧栏里。备注里还能再长备注，一层层下去。

旧版本留下的字段（`topic.json` 的 `root`、`base`；问答里的 `tier`、`focus`、`angles`、`ctx`、`pano`、`extra`；`data/meta/map.json`）页面不再用，留着不影响。问答里的 `extra` 还会接在原回答后面显示。

## settings.json，ai 段

页面上的 AI 走 OpenAI 规范的接口（中转站、Ollama、vLLM、官方 OpenAI 都行），没配 `ai` 段时页面提示 `no_ai`。`ai` 段的字段写得宽容，中转站后台里叫什么名字的都能认：

```jsonc
{
  "ai": {
    "baseUrl": "https://api.huyon.cn/v1",   // 也能写 base_url、baseURL、url、endpoint
    "apiKey": "sk-……",                      // 也能写 api_key、key、token
    "model": "Deepseek-V4.1-Flash",         // 也能写 modelName
    "tools": true,                          // 默认 true：给模型 read_file/list_files/grep/web_search/web_fetch/write_file
    "timeoutMs": 600000,                    // 一次请求最长多久，默认 10 分钟
    "temperature": 0.3,                     // 不写就不传
    "maxTokens": 0,                         // 不写就不传
    "stripThink": true,                     // 默认 true：把混在正文里的思考过程（qwen3 之类）滤掉
    "thinking": false                       // 默认 false：不让模型长篇推理；写 true 才放开
  }
}
```

`baseUrl` 只写到版本号就行（`https://xxx/v1`），服务自己接 `/chat/completions`；写全了也认。环境变量 `VIBE_LEARNING_BASE_URL`、`VIBE_LEARNING_API_KEY`、`VIBE_LEARNING_MODEL` 覆盖同名项，方便临时试一个接口；`VIBE_LEARNING_THINKING=1` 覆盖 `thinking`。

`stripThink` 关掉时，思考过程会一起显示在页面上；开着时，`<think` 开头的那段（`<｜end▁of▁thinking｜>` 或 `</think` 收尾）在流里就丢掉，不会闪一下。

`thinking` 默认关：请求体里带 `thinking: {type: disabled}` 与 `enable_thinking: false`，上游不认时按顺序换写法重试或去掉。开着时模型先输出思考过程，页面边到边显示（SSE 的 `think` 事件），但整条回答会慢很多（实测几十秒到两分钟）。
