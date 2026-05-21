@echo off
cd /d "%~dp0"
echo STEM Separator を起動しています...
echo GPU: NVIDIA GeForce RTX 3060
echo モデル: mdx_extra
echo.
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
