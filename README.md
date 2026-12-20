# Vibe Learning

想学什么，写一句话。AI 回答你的时候，会一边讲一边把背后的道理画成一张图：有哪几样东西、它们怎么连、背后是哪条规律。看懂了图，你就能自己往下推。

浏览器使用 Vue 3，服务端使用 FastAPI 和 LangGraph。账号与会话由 MySQL 8 管理，登录后才能查看学习记录、创建项目或提问。管理员通过 `settings.json` 为所有账号配置兼容 OpenAI 接口的模型。

## 能做什么

- **每个回答一张 AI 自己画的图**。图上写真名字（术语），每个跟一句大白话。讲的是有先后的事，图会分页亮出来：每页出一个变化，讲它的话就画在图里、挨着它。
- **哪段没看懂，选中它接着问**。问答挂在旁边的备注里，备注还能展开成一整页，里面再选中再问。
- **记着你一路是怎么问下来的**。左边的目录、顶上的地图，重点的页可以标颜色。
- **复述**：想看看自己是不是真懂了，用自己的话讲一遍。AI 把你讲的画出来，和正确的对比，改掉想错的地方；改好的图可以收进首页的「思维模型」。
- **按账号保存进度**。不同账号的项目、问答、资料和草稿相互独立。

## 启动

### Docker Desktop

1. 打开 Docker Desktop，双击根目录的 `启动 Vibe Learning Web(Docker).bat`。首次运行会生成 `.env` 和 `mail.env`，再启动应用和 MySQL。也可以在项目根目录用 Python 运行 `python server/scripts/init_config.py`，再运行 `docker compose up -d --build`。
2. 在本机编辑根目录的 `mail.env`，参照 `mail.env.example`。将发件人的完整 163 邮箱地址填入 `VL_MAIL_ADDRESS`，将该邮箱开启 SMTP 后生成的客户端授权码填入 `VL_MAIL_AUTH_CODE`。发信使用 `smtp.163.com` 的 465 端口。请保管好两个配置文件，勿提交到仓库。
3. **在原项目所有者首次注册前**，把该用户用来登录的邮箱填到 `VL_OWNER_EMAIL`。该账号通过邮箱验证并注册后即可查看旧项目。留空时旧项目保留在原处，其他账号只能看到自己的项目。注册后修改配置不会改变已有账号的数据归属。
4. 保存后刷新 [首页](http://127.0.0.1:8000/)，点右上角「注册」。注册和找回密码要先填写图片验证码，再获取邮箱验证码。登录需要邮箱、密码和图片验证码。发信配置缺失时，页面会提示暂时无法获取验证码。

双击 `停止 Vibe Learning Web(Docker).bat` 或执行 `docker compose down` 可以停服。MySQL 使用命名卷 `accounts`，项目目录默认从 `C:/Users/XiaoYi/.vibe-learning` 挂载到 `/data`，可用 `VL_DATA_DIR` 指定其他位置。备份时请同时保留数据库、数据目录和配置文件。删除数据卷会丢失账号和项目归属。

## 配置 AI

把 `settings.example.json` 复制成 `~/.vibe-learning/settings.json`，在 `ai` 段填上接口、密钥、模型：

```json
{
  "ai": {
    "baseUrl": "https://api.example.com/v1",
    "apiKey": "sk-……",
    "model": "Deepseek-V4.1-Flash",
    "tools": true,
    "timeoutMs": 600000,
    "temperature": 0.3,
    "maxTokens": 0,
    "stripThink": true,
    "thinking": false
  }
}
```

- `thinking` 默认停用（`false`）：不让模型长篇推理，首字从几十秒降到 1 秒多。要让它自己先想一遍就写 `true`。
- 也可以用环境变量 `VIBE_LEARNING_BASE_URL`、`VIBE_LEARNING_API_KEY`、`VIBE_LEARNING_MODEL` 覆盖；其他变量见 `server/.env.example`。
- 字段说明与数据目录格式见 `schema.md`。

## 目录

```
├─ server/                后端：FastAPI + LangGraph
│  ├─ app/                接口、业务、模型图、工具、提示词
│  ├─ tests/              pytest 单测
│  └─ scripts/            初始化配置与计时对比脚本
├─ web/                   前端：Vue 3 + TypeScript + TailwindCSS + Element Plus + Pinia
│  ├─ src/
│  └─ dist/               构建产物，由后端一起发
├─ docs/                  设计记录（design.md）与学习科学研究（learning-science.md）
├─ Dockerfile             两段构建：Node 构建前端 → Python 装依赖并托管
├─ docker-compose.yml     容器编排（数据目录挂 /data，端口 8000）
├─ settings.example.json  配置文件样例
├─ schema.md              数据目录、topic.json、问答、settings.json 格式
└─ AGENTS.md              给维护 AI 看的约定
```

## 测试

```
cd server && python -m pytest
cd web && pnpm type-check && pnpm build
```

账号集成测试需要独立的临时 MySQL，运行时设置 `VL_TEST_MYSQL=1`、`VL_DB_HOST=127.0.0.1` 并指定测试用的 `VL_DB_PASSWORD` 和 `VL_AUTH_KEY`。测试使用模拟发信器。未提供临时数据库时会跳过相关用例。

## 协议

[MIT](LICENSE)。前端用 markdown-it、highlight.js、DOMPurify 渲染；后端用 FastAPI、LangChain、LangGraph。
