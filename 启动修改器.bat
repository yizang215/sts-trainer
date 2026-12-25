@echo off
chcp 65001 >nul
cd /d "%~dp0"
if exist "dist\STS-Trainer-v1.0.0.exe" (
    start "" "dist\STS-Trainer-v1.0.0.exe"
) else (
    D:\python\python.exe trainer.py
)
