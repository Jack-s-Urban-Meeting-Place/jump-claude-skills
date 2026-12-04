@echo off
rem install-windows.bat: copies every JUMP skill into your Claude Code skills folder
rem (C:\Users\<you>\.claude\skills), so every new Claude session can use them.
rem Run it again after downloading a newer version to update the skills.
rem It replaces older copies of the same skills; your other skills are left alone.

set "SKILLS=%~dp0plugins\jump-attractors\skills"
set "TARGET=%USERPROFILE%\.claude\skills"

if not exist "%SKILLS%\jump-attractor-docs\SKILL.md" (
  echo Can't find the skills next to this file.
  echo Did you extract the zip first? Right-click the zip, choose Extract All, then run this again.
  pause
  exit /b 1
)

echo Installing the JUMP skills into %TARGET%
for /d %%S in ("%SKILLS%\*") do (
  if exist "%%S\SKILL.md" (
    if exist "%TARGET%\%%~nxS" rmdir /s /q "%TARGET%\%%~nxS"
    xcopy "%%S" "%TARGET%\%%~nxS\" /e /i /q /y >nul
    echo   %%~nxS
  )
)

echo.
echo Done! Start a new Claude Code session and try:
echo   "make the PLAY Button style docs"       (jump-attractor-docs)
echo   "make a 3D model of this part number"   (part-model-from-datasheet)
echo   "help me photo-scan this object"        (scan-object-from-photos)
echo   "turn this scan into clean shapes"      (model-from-mesh)
echo.
pause
