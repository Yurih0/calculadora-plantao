@echo off
cd /d "%~dp0"

if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" (
    "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" "%~dp0app.py"
    goto :end
)

py --version >nul 2>nul
if %errorlevel%==0 (
    py "%~dp0app.py"
    goto :end
)

python --version >nul 2>nul
if %errorlevel%==0 (
    python "%~dp0app.py"
    goto :end
)

echo Python nao encontrado. Execute app.py com o seu interpretador Python 3.
pause

:end
