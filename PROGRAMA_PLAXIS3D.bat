@echo off
rem Abre o programa de sapata no PLAXIS 3D 2024.2 (interface no navegador).
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
set PYTHONIOENCODING=utf-8
title Sapata - PLAXIS 3D (deixe esta janela aberta)
%PY% programa_plaxis3d.py %*
if errorlevel 1 pause
