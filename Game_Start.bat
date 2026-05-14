@echo off
chcp 65001 >nul
title 谁是卧底 - 游戏服务器

echo ==========================================
echo    谁是卧底 · Enhanced Edition
echo ==========================================
echo.

echo [1/3] 启动游戏服务器...
start "Flask Server" cmd /c "D:\anaconda\envs\undercover\python.exe app.py"

echo [2/3] 等待服务器启动...
timeout /t 3 /nobreak >nul

echo [3/3] 启动 cpolar 内网穿透...
echo.
echo ------------------------------------------
echo   cpolar 启动后，会显示一个公网地址
echo   类似: https://xxxxxx.r1.cpolar.cn
echo   把这个地址发给你的队友！
echo ------------------------------------------
echo.

cpolar http 5000

pause
