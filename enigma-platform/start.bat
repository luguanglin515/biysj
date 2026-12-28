@echo off
chcp 65001 >nul
title 恩尼格玛仿真平台启动器
cd /d "%~dp0"

echo ============================================
echo   恩尼格玛密码机仿真与密码分析平台
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请先安装 Python 3.10 及以上版本并加入 PATH。
    pause
    exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 npm，请先安装 Node.js 18 及以上版本。
    pause
    exit /b 1
)

python -c "import fastapi, uvicorn" >nul 2>nul
if errorlevel 1 (
    echo [1/4] 安装后端依赖...
    python -m pip install -r "%~dp0backend\requirements.txt"
    if errorlevel 1 (
        echo [错误] 后端依赖安装失败。
        pause
        exit /b 1
    )
) else (
    echo [1/4] 后端依赖已就绪。
)

if not exist "%~dp0frontend\node_modules" (
    echo [2/4] 安装前端依赖，首次需要几分钟...
    pushd "%~dp0frontend"
    call npm install
    if errorlevel 1 (
        echo [错误] 前端依赖安装失败。
        popd
        pause
        exit /b 1
    )
    popd
) else (
    echo [2/4] 前端依赖已就绪。
)

if not exist "%~dp0backend\app\data\ngram_model.json" (
    echo [3/4] 首次运行：构建英文语言模型...
    pushd "%~dp0backend"
    python -m app.core.build_ngram
    popd
) else (
    echo [3/4] 语言模型已就绪。
)

echo [4/4] 启动服务...
start "Enigma Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
timeout /t 2 /nobreak >nul
start "Enigma Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

timeout /t 5 /nobreak >nul
start http://localhost:5173

echo.
echo 后端 http://127.0.0.1:8000  接口文档 http://127.0.0.1:8000/docs
echo 前端 http://localhost:5173
echo 关闭对应窗口即可停止服务。
echo.
pause
