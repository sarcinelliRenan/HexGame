#!/bin/bash

if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
    
    echo "Installing dependencies..."
    .venv/bin/pip install -r requirements.txt
fi

echo "Launching HexGame..."
source .venv/bin/activate
python main.py
