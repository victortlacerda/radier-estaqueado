@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PY=python
where python >nul 2>nul || set PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
cd /d "%~dp0.."
rem Testes com um PLAXIS falso.
%PY% testes\teste_contas.py
%PY% testes\teste_fluxo_falso.py
%PY% testes\teste_app.py
pause
