@echo off
chcp 65001 >nul
cd /d "%~dp0server"
set PY=.venv\Scripts\python.exe
if not exist "%PY%" exit /b 0
echo 跑一遍后端自测……
"%PY%" -m pytest -q
echo.
echo 看一下现在配的 AI……
"%PY%" -c "from app.services import storage; from app.services.llm_config import ai_config; c = ai_config(storage.global_settings()); print('未配置 AI 接口' if c is None else '模型 ' + c.model + ' 地址 ' + c.base_url)"
echo.
pause
