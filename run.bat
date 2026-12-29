@echo off
REM Visual Compiler Pipeline - double-click to run
REM Uses the .venv you already created, so no pip install is needed again.
REM Opens the app at http://127.0.0.1:8000
cd /d "%~dp0"
if exist backend\app\main.py cd backend
if exist visual-compiler-pipeline\backend\app\main.py cd visual-compiler-pipeline\backend
if not exist .venv\Scripts\python.exe (
  echo .venv nahi mila - is folder me venv nahi hai.
  echo Purana folder delete mat karo, usi me .venv hai. Ya pehle ye commands chalao:
  echo python -m venv .venv
  echo .venv\Scripts\activate.bat
  echo pip install --upgrade fastapi uvicorn pydantic sqlalchemy httpx pytest
  pause
  exit /b 1
)
echo Starting Visual Compiler Pipeline...
start "Visual Compiler Pipeline" .venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
timeout /t 4 /nobreak >nul
start "" http://127.0.0.1:8000
echo Server alag window me chal raha hai. Band karne ke liye us window me Ctrl+C dabao.
echo Browser khul gaya ho to Compile dabao.
pause
