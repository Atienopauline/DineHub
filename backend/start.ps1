$ErrorActionPreference = "Stop"

# 1. Create venv only if it does not exist
if (-Not (Test-Path "venv")) {
    Write-Host "venv not found. Creating virtual environment and installing Django..."
    python -m venv venv
    .\venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    pip install django

    if (-Not (Test-Path "manage.py")) {
        django-admin startproject myproject .
    }
    if (Test-Path "requirements.txt") {
        pip install -r requirements.txt
    }
    python manage.py migrate
} else {
    .\venv\Scripts\Activate.ps1
    if (Test-Path "requirements.txt") {
        Write-Host "Installing dependencies from requirements.txt..."
        pip install -r requirements.txt
    }
}

# 2. Start the development server
python manage.py runserver