@echo off
IF NOT EXIST ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
    
    echo Installing dependencies...
    .venv\Scripts\python -m pip install -r requirements.txt
)

echo Launching HexGame...
call .venv\Scripts\activate.bat
python main.py
pause
