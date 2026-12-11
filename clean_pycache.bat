@echo off
setlocal enabledelayedexpansion

set "ROOT=%~1"
if "%ROOT%"=="" set "ROOT=%~dp0"

if not exist "%ROOT%\" (
    echo 目录不存在: %ROOT%
    exit /b 1
)

set /a COUNT=0
rem 先收集到临时文件，再删除，避免遍历中被删导致跳过
set "LIST=%TEMP%\__pycache_list_%RANDOM%.txt"
if exist "%LIST%" del "%LIST%"

for /d /r "%ROOT%" %%D in (__pycache__) do (
    echo %%~fD>>"%LIST%"
)

if not exist "%LIST%" (
    echo 没有找到 __pycache__ 目录
    exit /b 0
)

for /f "usebackq delims=" %%P in ("%LIST%") do (
    if exist "%%P" (
        rd /s /q "%%P"
        if exist "%%P" (
            echo 删除失败: %%P
        ) else (
            echo 已删除: %%P
            set /a COUNT+=1
        )
    )
)

del "%LIST%"
echo.
echo 共删除 !COUNT! 个 __pycache__ 目录
endlocal