@echo off
REM Setup script for Windows - creates venv and installs dependencies
echo Creating Python virtual environment...
py -m venv .venv

echo Activating virtual environment...
call .venv\Scripts\activate.bat

echo Installing dependencies...
pip install -q -r requirements.txt

echo Setup complete! 
echo To activate the environment in future sessions, run: .venv\Scripts\activate.bat
