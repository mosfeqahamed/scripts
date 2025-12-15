@echo off
echo.
echo ================================================================================
echo                    SVT PLAY WEB PLAYER - STARTING SERVER
echo ================================================================================
echo.
echo Starting Flask web server...
echo.
echo Make sure you have extracted streams first by running:
echo     python main.py
echo.

cd /d "%~dp0"

python web_player.py

pause
