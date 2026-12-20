# Vibe Learning：给维护它的 AI 看

新开一个会话，先读这一页：产品是什么、怎么运转、改东西要守的规矩。在这个目录里开会话，Claude Code 会自动读到它（`CLAUDE.md` 引用了它），Codex 也会读。给人看的说明在 `README.md`；页面和回答为什么是现在这样，在 `docs/design.md`；数据目录与文件的格式在 `schema.md`。

学习者用中文，回复也用中文，用大白话，少用缩写和行话。

## 一分钟了解

一个在自己电脑上运行的学习小产品。学习者在首页写一句想学的，AI 回答，每个回答配一张 AI 自己画的图（SVG），帮他在脑子里搭起模型；讲的是有先后的事，这张图分几页亮出来，边讲边画：每页出一个变化，讲它的话就画在图里、挨着它（`server/app/prompts/answer-spec.md`「一步步翻」）。回答里哪段没懂，选中它接着问，问答挂在旁边的备注里，备注还能展开成整页；左边的目录、顶上的地图记着一路是怎么问下来的。想检查自己懂没懂，点白框右上角的图标开一页复述，用自己的话讲，AI 把他讲的模型画出来、和正确的对比、改正；改好的图可以收进首页的「思维模型」。

```
浏览器（Vue3 静态页 web/dist，由 FastAPI 一起发）
        │  /api/*
        ▼
FastAPI（server/app）── /api/topic/{slug}/ask 走 SSE ──> LangGraph（app/agents/graph.py）──> OpenAI 规范接口（settings.json 的 ai 段）
        │
 ~/.vibe-learning/<项目>/：topic.json、data/qa/<id>.json、files/
```

- **开新项目**：首页写一句话 → `POST /api/topic/new` 建好 `<项目>/topic.json`（带 `preparing`）→ 页面跳到该项目并开始回答这句话。同时后台 `topic_prep.prepare_topic` 照 `server/app/prompts/topic-spec.md` 分两路同时问模型：一路写 `title`/`scope`/`sources`/`starters`，一路只写 `brief`（底稿）；哪一路先好先写回 `topic.json`（标题 4~5 秒就落到页面上），两路都写成后去掉 `preparing`。页面每两秒问一次 `/api/topic/{slug}/rev`，发现变了不刷新就换上新标题。
- **提问**：前端 `web/src/utils/prompt.ts` 的 `buildPrompt()` 把材料拼成一条消息（学习者是谁、项目、资料在哪、底稿、回答格式全文、这一页是怎么一路长出来的、这一页最近 5 个问答、是不是在备注卡片里问的、问题本身），发到 `POST /api/topic/{slug}/ask`；`app/services/ask_service.py` 的 `ask_stream` 调 `graph.stream_agent` 跑图，事件以 SSE 回给页面，页面边收边画，写完存成 `data/qa/<id>.json`。
- **AI 能碰什么**：能上网查；默认只读得到这个项目的文件夹和 `sources` 里写的路径（`readAnywhere: true` 时整台电脑都读得到）；只能往项目的 `files/` 里写；不能运行命令。见 `app/tools/`（`file_tools.py`、`web_tools.py`、`guard.py`、`registry.py`）。
- **页面自己更新**：开着的页面每两秒问一次 `/rev`，`topic.json` 或问答变了就取新的（`store.load` 与 `TopicView.vue` 的 `poll`）。开题两路各自失败自己重来（`_ask` 的循环，连不上最多歇 5 秒再试，一直试到写成），`topic.json` 里没有也不写 `prepareError` 这种错误字段，页面只会看到「正在起标题、写底稿」。

## 文件

| 文件 | 用途 |
|---|---|
| `server/app/main.py` | 装配：中间件（来源校验等）、异常处理、静态托管 `web/dist`、SPA 兜底；`python -m app.main` 起服务 |
| `server/app/api/` | 接口：`home.py`（健康、首页、开项目、删项目、模型列表）、`topic.py`（项目、版本、问答文档、资料、提问、重写底稿）、`media.py`（媒体与视频） |
| `server/app/services/storage.py` | 数据目录读写，落盘格式与 `schema.md` 一致；`topic_spec()`/`answer_spec()` 读 `app/prompts/` |
| `server/app/services/ask_service.py` | 提问：材料拼装（`flatten`）、SSE 事件（`sse`）、任务登记进 `active.py` 方便取消 |
| `server/app/services/topic_prep.py` | 开题：两路并行（标题那路 / 底稿那路），`_ask` 自动重试、`launch` 起任务、`resume_all` 补跑没写完的 |
| `server/app/services/llm_config.py` | 读 `settings.json` 的 `ai` 段与环境变量，归一成 `AiConfig` |
| `server/app/agents/graph.py` | LangGraph 图：模型节点 + 工具节点循环；`ThinkChatOpenAI` 保留思考字段；关思考的请求体与 400 回退（`THINK_OFF_VARIANTS`） |
| `server/app/agents/think.py` | `ThinkFilter`：把 `think` 标签包裹的思考从正文里拆出来（返回正文、思考二元组） |
| `server/app/prompts/answer-spec.md` | 回答格式：页面上的 AI 每次都照它答（`/api/spec` 也发它） |
| `server/app/prompts/topic-spec.md` | 开题格式：后台 AI 照它起标题、写底稿、想接着问的问题 |
| `server/app/tools/` | 模型可用的工具：`read_file`、`list_files`、`grep`、`web_search`、`web_fetch`、`write_file`；权限在 `guard.py` |
| `server/tests/` | pytest 单测 32 条 |
| `server/scripts/` | 手工验证脚本：`bench_think.py`（直连上游对比思考参数）、`check_speed.py`（走接口计时）；默认拿首页第一个项目，要测别的项目就 `python scripts/xxx.py <slug>` |
| `server/.env.example` | 后端环境变量样例 |
| `web/src/views/TopicView.vue` | 学习页（顶栏、目录、正文、提问框、选中文字的浮条、课程分段与视频） |
| `web/src/views/HomeView.vue` | 首页（开新项目、项目卡片、思维模型） |
| `web/src/components/` | `QaCard.vue` 一条问答、`BlockView.vue` 一种块、`NoteCard.vue` 与 `NoteRail.vue` 右侧备注卡片、`ThreadHead.vue` 备注/复述表头、`RetellList.vue` 复述合集、`TocNav.vue` 目录、`MapView.vue` 地图、`ColorPop.vue` 颜色、`VideoBox.vue` 视频小窗、`FileModal.vue` 文档与图片 |
| `web/src/utils/` | `views.ts` 每种图的画法、`marks.ts` 划线与锚点、`course.ts` 课程与时间链接、`pages.ts` 页与目录树、`prompt.ts` 拼提问材料、`stream.ts` 解析「一行一个 JSON」、`svg.ts` 图的 id 与一步步翻 |
| `web/src/stores/topic.ts` | 一次学习的全部状态：问答、提问流、页面切换、备注、复述、删除、颜色、标记 |
| `web/src/api/` | `http.ts` 统一 fetch 与返回体解包，`index.ts` 各接口与 `askStream`（SSE 解析） |
| `Dockerfile`、`docker-compose.yml` | 两段构建（Node 里 `pnpm build`，Python 里装依赖并托管 `web/dist`），挂 `~/.vibe-learning` 到 `/data` |
| `启动 Vibe Learning Web(Docker).bat`、`停止 Vibe Learning Web(Docker).bat` | Windows 双击用 docker 起停 |
| `启动 Vibe Learning Web.bat`、`自测 Vibe Learning Web.bat` | 本机（非 docker）起服务、跑单测与看当前配置 |
| `settings.example.json` | `settings.json` 的样子，复制到数据目录改名后填 `ai` 段 |
| `schema.md` | 数据目录、`topic.json`、`data/qa/`、`settings.json` 的格式 |
| `docs/design.md`、`docs/learning-science.md` | 设计记录与设计背后的研究证据 |

## 接口与 SSE

`/api/health`、`/api/home`、`/api/spec`、`/api/topic/new`、`/api/topic/{slug}`、`/api/topic/{slug}/rev`、`/api/topic/{slug}/docs|doc|files|file`、`/api/topic/{slug}/ask`、`/api/topic/{slug}/prepare`、`/api/media/...`。

提问是 SSE，事件字段：`think`（模型的思考过程：`reasoning_content` 这类附加字段，以及正文里由 think 标签包着的部分，边到边显示、不落盘）、`delta`（正文增量字，`partialBlocks` 边收边画文字与图）、`status`（在查资料，带 `reset` 时清掉已到的字和思考）、`done`（收尾，带 `text` 与 `model`）、`error`（错误码，另有 `no_ai`）。

模型客户端是 `graph.py` 里的 `ThinkChatOpenAI`：`langchain-openai` 默认会把 `delta.reasoning_content` 丢掉，重写 `_convert_chunk_to_generation_chunk` 挂到 `additional_kwargs["thought"]` 才拿得到。前端正在回答的那条是响应式代理（`reactive(item)`），改字段必须走代理，直接改原始对象页面不会刷新。

## 速度

模型默认不带思考（`settings.json` 的 `ai.thinking` 不写就关，写 `true` 或环境变量 `VIBE_LEARNING_THINKING=1` 才放开）。关思考靠 `extra_body` 里的 `thinking: {type: disabled}` 与 `enable_thinking: false`，`graph.py` 的 `THINK_OFF_VARIANTS` 按顺序试，上游回 400 就换下一个写法重来一次（没给页面发过字时才重来），结果按 `接口地址|模型` 记在内存里。实测 `Deepseek-V4.1-Flash` 跑真实提示词：开着思考 5 万到 11 万字推理、首字 46~129 秒、整条 69~133 秒；关掉后 0 推理字、首字 1.3 秒、整条 6 秒。前端流式刷新按帧合并（`requestAnimationFrame`），一段流只重画一两次。

开题要快就少让模型写字、别让它一直查：`topic_prep.py` 把原来一次问全改成两路并行（`META_NOTE` / `BRIEF_NOTE`），两路都走 `mode="none"`（不带工具——带了工具碰上查不到的问题会一直搜到轮数用尽，`research` 模式因此删掉），底稿那路限定 500~800 字；第一问给输出加上限（`META_TOKENS`/`BRIEF_TOKENS`），第二问起不再加（怕被截成半截 JSON）。实测临时容器连真上游：标题 2.5~3.7 秒落盘、整条 4.2~5.6 秒（原来 19~22 秒）。

## 行为约定

- 进学习页时 `boot` 先取一次 `rev` 当基线再 `store.load`，加载期间底稿或问答有变动由每两秒的 `poll` 补上（不然刚开的新项目会停在旧标题、没有推荐问题）。
- 输入框里打的字按页存在 `store.inputs[page]`；停掉回答（`store.stop`）或断线没收到东西时把问题放回原处，还能改一改再问。
- 底稿只会「正在起标题、写底稿」不会失败：`_ask` 自己重试到写成；服务重启或首页取数据时 `resume_all` 会把 `preparing` 还挂着、带老 `prepareError`、底稿空着的项目重新起一遍（`active.running` 挡重复，`course` 的课程集不碰）。`POST /api/topic/{slug}/prepare` 只是手工入口，页面不再有「重写底稿」按钮。

## 改东西

- 要改回答格式，改 `server/app/prompts/answer-spec.md`（每次现读，改了立即生效）；改了数据结构，同时改 `schema.md` 与 `app/services/storage.py`。
- 想要的是少。加功能前先问学习者；页面上不放操作说明类的文字。`docs/design.md` 里记着试过、去掉了的东西。
- 回答格式和发给 AI 的材料里，不写要不要读文件、要不要上网查，让它自己安排。
- 定下来的设计决定，写进 `docs/design.md`，写清原因。

## 数据

- 学习者的问答和资料，不改不删，除非他要求。改数据前先看清 `data/qa/` 里有哪些文件、各是什么时候写的，他可能刚在页面上问过。
- 他对回答不满意（看不懂、太简略、太白话）：先找 `answer-spec.md` 里是哪一条让回答变成这样，改它。要重画已有的回答时，先把项目的 `data/` 和 `topic.json` 复制到数据目录下的 `_backup/<日期时间>-<项目>/`，再按新格式改写 `blocks`，问题和时间不动。
- 重画被备注引用过的回答：别的问答的 `anchor.text` 是在这个回答里选中的原文，页面靠它找位置。重画后要在新回答里挑对应的那一段，改掉 `anchor` 的 `text`、`start`、`end`。

## 测试与跑

- 跑：`cd web && pnpm install && pnpm build`；`cd server && uv venv && uv pip install -r requirements.txt`；`python -m app.main`，开 `http://127.0.0.1:8000/`（Windows 双击 `启动 Vibe Learning Web.bat`）。
- 用 docker 跑：根目录 `Dockerfile` 两段（`node:22-alpine` 里 `pnpm build`，`python:3.12-slim` 里 `uv pip install`，前端产物放进 `/app/web/dist` 由后端一起发），`docker compose up -d --build` 一条起，`docker compose down` 停（Windows 双击 `启动 Vibe Learning Web(Docker).bat`、`停止 Vibe Learning Web(Docker).bat`）。数据目录挂进容器的 `/data`，宿主路径默认 `C:/Users/XiaoYi/.vibe-learning`，要在别处跑就设 `VL_DATA_DIR`（`VL_DATA_DIR=D:/vl-data docker compose up -d`），容器里 `VIBE_LEARNING_HOME=/data`、`VIBE_LEARNING_HOST=0.0.0.0`；`docker compose logs -f app` 看日志。`pnpm install` 要加 `--config.dangerously-allow-all-builds=true`：pnpm 12 不认 `package.json` 里的 `pnpm.onlyBuiltDependencies`，不加就报 `ERR_PNPM_IGNORED_BUILDS`（`Dockerfile` 里已经加了）。
- 单测：`cd server && python -m pytest`（32 条）。改前端后再 `pnpm type-check` 与 `pnpm build`。看页面用无头 Chrome（`--headless=new --screenshot` 或 CDP，`--dump-dom` 只看得到静态画面）。
- 要测真实的提问、开题，用临时数据目录和端口另起一个服务或临时容器，测完删掉，别动学习者真实的数据。
- 写代码守 `E:/AIApplicationDevelopmentResource/SKILL.md`：JS/TS 不加分号、双引号、`const`、两格缩进、不用 `any`；Python 用 `snake_case`、类型注解、注释不在句末加句号；返回体统一 `{code, message, data}`，成功码只有 0。
