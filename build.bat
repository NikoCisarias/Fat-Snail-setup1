@echo off
echo [1/3] Instalando herramientas...
python -m pip install -r requirements.txt pyinstaller || goto :error
echo [2/3] Creando Launcher.exe...
python -m PyInstaller --noconfirm --onedir --noconsole --noupx --icon assets\icon.ico --version-file version_info.txt --add-data "assets;assets" --name Launcher launcher.py || goto :error
copy /Y config.json dist\Launcher\config.json >nul
echo [3/3] Creando instalador...
set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist %ISCC% (%ISCC% installer.iss) else (echo Inno Setup no esta instalado: bajalo de jrsoftware.org/isdl.php y volve a ejecutar este archivo.)
echo.
echo LISTO: installer\FatSnail-Setup.exe es lo que le das a los jugadores.
pause
exit /b
:error
echo Algo fallo. Necesitas Python instalado (python.org, marcando "Add Python to PATH").
pause
