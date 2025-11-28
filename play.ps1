# Check if .venv exists
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    python -m venv .venv
    
    Write-Host "Installing dependencies..."
    .\.venv\Scripts\python -m pip install -r requirements.txt
}

# Activate and Run
Write-Host "Launching HexGame..."
$env:VIRTUAL_ENV = "$PWD\.venv"
$env:Path = "$PWD\.venv\Scripts;$env:Path"

python main.py
