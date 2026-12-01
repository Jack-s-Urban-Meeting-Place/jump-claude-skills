@echo off
rem install-windows.bat: copies the JUMP skill into your Claude Code skills folder
rem (C:\Users\<you>\.claude\skills), so every new Claude session can use it.
rem Run it again after downloading a newer version to update the skill.

set "SOURCE=%~dp0plugins\jump-attractors\skills\jump-attractor-docs"
set "TARGET=%USERPROFILE%\.claude\skills\jump-attractor-docs"

if not exist "%SOURCE%\SKILL.md" (
  echo Can't find the skill next to this file.
  echo Did you extract the zip first? Right-click the zip, choose Extract All, then run this again.
  pause
  exit /b 1
)

if exist "%TARGET%" rmdir /s /q "%TARGET%"
xcopy "%SOURCE%" "%TARGET%\" /e /i /q /y >nul

echo.
echo Done! The JUMP Attractor docs skill is installed in:
echo   %TARGET%
echo Start a new Claude Code session and ask it to "make the PLAY Button style docs".
echo.
pause
