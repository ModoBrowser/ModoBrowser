@echo off
REM Gera o MODO para Windows: dist\MODO\MODO.exe, dist\MODO-windows.zip
REM e, se o Inno Setup estiver instalado, o instalador dist\MODO-Setup-windows.exe
setlocal
cd /d "%~dp0\.."

where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado. Instale em https://www.python.org/downloads/ e marque "Add python.exe to PATH".
    exit /b 1
)

echo [1/5] Criando ambiente virtual...
python -m venv .venv-build || goto :erro
call .venv-build\Scripts\activate.bat || goto :erro

echo [2/5] Instalando dependencias...
python -m pip install --upgrade pip >nul
pip install -r requirements.txt -r requirements-build.txt || goto :erro

echo [3/5] Rodando testes...
python -m unittest || goto :erro

echo [4/5] Gerando o executavel...
pyinstaller --noconfirm --clean modo.spec || goto :erro
powershell -NoProfile -Command "Compress-Archive -Path 'dist\MODO' -DestinationPath 'dist\MODO-windows.zip' -Force" || goto :erro

echo [5/5] Procurando o Inno Setup para criar o instalador...
set "ISCC="
where iscc >nul 2>nul && set "ISCC=iscc"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if defined ISCC (
    "%ISCC%" packaging\windows\modo.iss || goto :erro
) else (
    echo Inno Setup nao encontrado: pulei o instalador. Baixe em https://jrsoftware.org/isdl.php se quiser um.
)

echo.
echo Pronto!
echo   Programa:   dist\MODO\MODO.exe
echo   Compactado: dist\MODO-windows.zip
if defined ISCC echo   Instalador: dist\MODO-Setup-windows.exe
exit /b 0

:erro
echo.
echo Algo deu errado. Veja a mensagem acima.
exit /b 1
