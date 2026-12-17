@echo off
cd /d "%~dp0"
python Speed_Slicer.py
if errorlevel 1 pause
