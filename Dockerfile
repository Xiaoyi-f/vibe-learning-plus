# 两段构建 产物是同一个镜像 前端构建完由后端一起发

# 第一段 装依赖并构建学习页
FROM node:22-alpine AS web
WORKDIR /web
RUN npm i -g pnpm@12.26.0 --registry=https://registry.npmmirror.com
RUN pnpm config set registry https://registry.npmmirror.com
COPY web/package.json web/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile --config.dangerously-allow-all-builds=true
COPY web/ ./
RUN pnpm build

# 第二段 后端 同时把前端页面发出去
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 \
    VIBE_LEARNING_HOST=0.0.0.0 \
    VIBE_LEARNING_PORT=8000 \
    VIBE_LEARNING_HOME=/data \
    WEB_DIST=../web/dist
RUN pip install --no-cache-dir uv -i https://pypi.tuna.tsinghua.edu.cn/simple
COPY server/requirements.txt /app/server/requirements.txt
RUN uv pip install --system --no-cache -r /app/server/requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
COPY server/ /app/server/
COPY --from=web /web/dist /app/web/dist
WORKDIR /app/server
EXPOSE 8000
CMD ["python", "-m", "app.main"]
