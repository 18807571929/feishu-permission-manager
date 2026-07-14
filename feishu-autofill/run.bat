@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ========================================
echo  飞书权限管理系统
echo ========================================
echo.
echo 安装依赖...
pip install -q requests
echo.
echo 启动中... 按 Ctrl+C 停止
echo.
python main.py
pause
