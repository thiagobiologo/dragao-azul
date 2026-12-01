@echo off
title Dragao Azul - Pedir ajuda
if not exist "%~dp0scripts\ajuda.ps1" goto semzip
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\ajuda.ps1"
echo.
pause
exit /b
:semzip
echo.
echo Primeiro extraia o ZIP: clique no arquivo com o botao direito e escolha "Extrair tudo".
echo.
pause
