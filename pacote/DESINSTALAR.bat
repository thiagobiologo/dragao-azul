@echo off
title Dragao Azul - Desinstalar
if not exist "%~dp0scripts\desinstalar.ps1" goto semzip
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\desinstalar.ps1"
echo.
pause
exit /b
:semzip
echo.
echo Primeiro extraia o ZIP: clique no arquivo com o botao direito e escolha "Extrair tudo".
echo.
pause
