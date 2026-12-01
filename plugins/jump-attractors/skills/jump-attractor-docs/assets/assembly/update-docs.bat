@echo off
rem update-docs.bat: double-click to refresh the documents shown in the 3D viewer.
rem It runs update_docs.py, which copies README.md, BOM.md and the code into docs-data.js.
cd /d "%~dp0"
python update_docs.py
pause
