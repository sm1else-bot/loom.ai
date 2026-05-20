@echo off
setlocal EnableDelayedExpansion

echo.
echo  ===================================
echo   loom - knowledge graph tutor
echo  ===================================
echo.

:: Check Ollama
where ollama >nul 2>&1
if errorlevel 1 (
    echo  ERROR: Ollama not found. Download it from https://ollama.com
    pause
    exit /b 1
)

:: Start Ollama in background if not already running
curl -s http://localhost:11434/api/tags >nul 2>&1
if errorlevel 1 (
    echo  [1/3] Starting Ollama...
    start /min "Ollama" ollama serve
    timeout /t 3 /nobreak >nul
) else (
    echo  [1/3] Ollama already running.
)

:: Pull model if needed
echo  [2/3] Ensuring model is available (qwen2.5:7b)...
ollama pull qwen2.5:7b

:: Backend
echo  [3/3] Starting backend...
cd backend
if not exist venv (
    echo  Creating Python virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    pip install -r requirements.txt --quiet
) else (
    call venv\Scripts\activate.bat
)

copy ..\\.env . >nul 2>&1
start "Loom Backend" cmd /k "call venv\Scripts\activate.bat && uvicorn main:app --host 127.0.0.1 --port 8000 --reload"
cd ..

:: Frontend
echo  Starting frontend...
cd frontend
if not exist node_modules (
    echo  Installing frontend dependencies...
    npm install
)
start "Loom Frontend" cmd /k "npm run dev"
cd ..

echo.
echo  ===================================
echo   Loom is running!
echo.
echo   Open: http://localhost:5173
echo  ===================================
echo.
pause
