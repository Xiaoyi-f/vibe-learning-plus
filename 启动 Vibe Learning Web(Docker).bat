@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".env" goto init
if exist "mail.env" goto launch
:init
docker run --rm --mount "type=bind,source=%CD%,target=/project" python:3.12-slim python /project/server/scripts/init_config.py
if errorlevel 1 (
  echo 初始化本地配置失败
  pause
  exit /b 1
)
:launch
echo 用 docker 构建并启动 Vibe Learning Web ……
docker compose up -d --build
if errorlevel 1 (
  echo 启动失败 看上面的报错
  pause
  exit /b 1
)
echo 服务已起 打开浏览器看 http://127.0.0.1:8000/
start "" http://127.0.0.1:8000/
pause
