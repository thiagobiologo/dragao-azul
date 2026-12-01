@echo off
title Dragao Azul - Instalar
if not exist "%~dp0scripts\instalar.ps1" goto semzip
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar.ps1"
echo.
pause
exit /b
:semzip
echo.
echo Primeiro extraia o ZIP: clique no arquivo com o botao direito e escolha "Extrair tudo".
echo.
pause
