@echo off
:: 把脚本注册为 Windows 开机自启任务
:: 双击运行一次即可，之后每次开机自动启动

schtasks /create /tn "飞书审批人自动填充" /tr "\"%~dp0run_hidden.vbs\"" /sc onstart /ru %username% /f
echo 已注册开机自启。
echo.
echo 现在手动启动一次...
start "" "%~dp0run_hidden.vbs"
echo 脚本已在后台运行，可以关掉本窗口。
pause
