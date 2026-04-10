# Bus Ticket AI - Environment Setup Guide

## Virtual Environment Setup

### Option 1: Python Virtual Environment (Recommended)

#### Windows
```cmd
# Navigate to project directory
cd "bus ticket ai"

# Create virtual environment
python -m venv venv

# Activate virtual environment
venv\Scripts\activate

# Verify activation
# You should see (venv) in your command prompt

# Install dependencies
pip install -r requirements.txt

# Deactivate when done
deactivate
```

#### macOS/Linux
```bash
# Navigate to project directory
cd "bus ticket ai"

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Verify activation
# You should see (venv) in your command prompt

# Install dependencies
pip install -r requirements.txt

# Deactivate when done
deactivate
```

### Option 2: Conda Environment

#### Windows/macOS/Linux
```bash
# Create conda environment
conda create -n bus-ticket-ai python=3.11

# Activate environment
conda activate bus-ticket-ai

# Navigate to project directory
cd "bus ticket ai"

# Install dependencies
pip install -r requirements.txt

# Deactivate when done
conda deactivate
```

### Option 3: Docker Environment

#### Create Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "backend/manage.py", "runserver", "0.0.0.0:8000"]
```

#### Create docker-compose.yml
```yaml
version: '3.8'

services:
  db:
    image: postgres:15
    environment:
      POSTGRES_DB: bus_ticket_ai
      POSTGRES_USER: busticket
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
    ports:
      - "5432:5432"

  web:
    build: .
    command: python backend/manage.py runserver 0.0.0.0:8000
    volumes:
      - .:/app
    ports:
      - "8000:8000"
    depends_on:
      - db
    environment:
      - DATABASE_URL=postgresql://busticket:password@db:5432/bus_ticket_ai

  frontend:
    image: nginx:alpine
    ports:
      - "3000:80"
    volumes:
      - ./frontend:/usr/share/nginx/html
      - ./nginx.conf:/etc/nginx/nginx.conf
    depends_on:
      - web

volumes:
  postgres_data:
```

#### Run with Docker
```bash
# Build and run containers
docker-compose up --build

# Run in background
docker-compose up -d --build

# Stop containers
docker-compose down

# View logs
docker-compose logs -f web
```

## Environment Configuration Files

### .env (Development)
```bash
# Copy from example
cp .env.example .env

# Edit the file
nano .env
```

### .env.development
```bash
# Development environment settings
DJANGO_SETTINGS_MODULE=bus_ticket_ai.settings.development
DEBUG=True
SECRET_KEY=django-insecure-dev-key-for-testing-only
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0

# Database
DATABASE_URL=sqlite:///db.sqlite3

# Email (for development, use console backend)
EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# ML Models
ML_MODEL_PATH=./ml-models
DATASET_PATH=./datasets

# Logging
LOG_LEVEL=DEBUG
```

### .env.production
```bash
# Production environment settings
DJANGO_SETTINGS_MODULE=bus_ticket_ai.settings.production
DEBUG=False
SECRET_KEY=your-very-secure-production-secret-key
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# Database
DATABASE_URL=postgresql://username:password@localhost:5432/bus_ticket_ai

# Email
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-app-password

# Security
SECURE_SSL_REDIRECT=True
SESSION_COOKIE_SECURE=True
CSRF_COOKIE_SECURE=True

# ML Models
ML_MODEL_PATH=/opt/bus-ticket-ai/ml-models
DATASET_PATH=/opt/bus-ticket-ai/datasets

# Logging
LOG_LEVEL=INFO
LOG_FILE=/var/log/bus-ticket-ai/django.log
```

## IDE Configuration

### VS Code (.vscode/settings.json)
```json
{
    "python.defaultInterpreterPath": "./venv/bin/python",
    "python.linting.enabled": true,
    "python.linting.pylintEnabled": true,
    "python.formatting.provider": "black",
    "python.testing.pytestEnabled": true,
    "python.testing.pytestArgs": [
        "backend"
    ],
    "files.exclude": {
        "**/__pycache__": true,
        "**/*.pyc": true,
        "venv/": true,
        ".env": true
    }
}
```

### VS Code (.vscode/launch.json)
```json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Django Server",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/backend/manage.py",
            "args": [
                "runserver"
            ],
            "django": true,
            "justMyCode": false
        },
        {
            "name": "Django Shell",
            "type": "python",
            "request": "launch",
            "program": "${workspaceFolder}/backend/manage.py",
            "args": [
                "shell"
            ],
            "django": true
        }
    ]
}
```

### PyCharm Configuration
1. Open Project in PyCharm
2. Go to File → Settings → Project → Python Interpreter
3. Click "Add Interpreter" → "Existing Environment"
4. Select `./venv/bin/python` (or `venv\Scripts\python.exe` on Windows)
5. Mark the `backend` directory as "Sources Root"
6. Configure Django run configuration

## Pre-commit Hooks

### Install pre-commit
```bash
# Install pre-commit
pip install pre-commit

# Create .pre-commit-config.yaml
cat > .pre-commit-config.yaml << EOF
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
      - id: check-merge-conflict

  - repo: https://github.com/psf/black
    rev: 23.10.0
    hooks:
      - id: black
        language_version: python3

  - repo: https://github.com/pycqa/flake8
    rev: 6.1.0
    hooks:
      - id: flake8
        args: [--max-line-length=88]
EOF

# Install hooks
pre-commit install
```

## Environment Scripts

### setup_env.sh (macOS/Linux)
```bash
#!/bin/bash

# Bus Ticket AI Environment Setup Script

echo " Setting up Bus Ticket AI Environment..."

# Check if Python 3.8+ is installed
if ! command -v python3 &> /dev/null; then
    echo " Python 3 is not installed. Please install Python 3.8 or higher."
    exit 1
fi

# Create virtual environment
echo " Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo " Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "⬆ Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo " Installing dependencies..."
pip install -r requirements.txt

# Copy environment file
echo " Setting up environment file..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo " Created .env file from template"
fi

# Run database migrations
echo " Setting up database..."
cd backend
python manage.py makemigrations
python manage.py migrate

# Setup initial data
echo "Setting up initial data..."
python ../setup_project.py

# Create logs directory
echo " Creating logs directory..."
mkdir -p logs

echo " Environment setup complete!"
echo ""
echo " Next steps:"
echo "1. Activate environment: source venv/bin/activate"
echo "2. Start backend: cd backend && python manage.py runserver"
echo "3. Start frontend: cd frontend && python -m http.server 3000"
echo "4. Open browser: http://localhost:3000"
```

### setup_env.bat (Windows)
```batch
@echo off
REM Bus Ticket AI Environment Setup Script for Windows

echo  Setting up Bus Ticket AI Environment...

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo  Python is not installed. Please install Python 3.8 or higher.
    pause
    exit /b 1
)

REM Create virtual environment
echo  Creating virtual environment...
python -m venv venv

REM Activate virtual environment
echo  Activating virtual environment...
call venv\Scripts\activate.bat

REM Upgrade pip
echo ⬆ Upgrading pip...
python -m pip install --upgrade pip

REM Install dependencies
echo  Installing dependencies...
pip install -r requirements.txt

REM Copy environment file
echo  Setting up environment file...
if not exist .env (
    copy .env.example .env
    echo  Created .env file from template
)

REM Run database migrations
echo  Setting up database...
cd backend
python manage.py makemigrations
python manage.py migrate

REM Setup initial data
echo  Setting up initial data...
python ..\setup_project.py

REM Create logs directory
echo  Creating logs directory..
mkdir ..\logs

echo  Environment setup complete!
echo.
echo  Next steps:
echo 1. Activate environment: venv\Scripts\activate.bat
echo 2. Start backend: python manage.py runserver
echo 3. Start frontend: cd ..\frontend && python -m http.server 3000
echo 4. Open browser: http://localhost:3000
pause
```

## Environment Validation

### validate_env.py
```python
#!/usr/bin/env python
"""
Environment validation script for Bus Ticket AI
"""

import sys
import os
import django
from pathlib import Path

def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f" Python {version.major}.{version.minor} detected. Python 3.8+ required.")
        return False
    print(f" Python {version.major}.{version.minor}.{version.micro} detected.")
    return True

def check_django():
    """Check Django installation"""
    try:
        import django
        print(f" Django {django.get_version()} installed.")
        return True
    except ImportError:
        print(" Django not installed.")
        return False

def check_database():
    """Check database connection"""
    try:
        os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'bus_ticket_ai.settings')
        django.setup()
        
        from django.db import connection
        cursor = connection.cursor()
        cursor.execute("SELECT 1")
        print(" Database connection successful.")
        return True
    except Exception as e:
        print(f" Database connection failed: {e}")
        return False

def check_ml_models():
    """Check ML model files"""
    model_dir = Path("ml-models")
    if not model_dir.exists():
        print(" ML models directory not found.")
        return False
    
    required_models = [
        "bus_price_prediction_model.pkl",
        "fraud_detection_model.pkl"
    ]
    
    missing_models = []
    for model_file in required_models:
        if not (model_dir / model_file).exists():
            missing_models.append(model_file)
    
    if missing_models:
        print(f" Missing ML models: {', '.join(missing_models)}")
        return False
    
    print(" All required ML models found.")
    return True

def check_dataset():
    """Check dataset file"""
    dataset_file = Path("datasets/indian_bus_fare_dataset.csv")
    if not dataset_file.exists():
        print(" Dataset file not found.")
        return False
    
    print(" Dataset file found.")
    return True

def main():
    """Run all validation checks"""
    print(" Validating Bus Ticket AI Environment...")
    print()
    
    checks = [
        ("Python Version", check_python_version),
        ("Django Installation", check_django),
        ("Database Connection", check_database),
        ("ML Models", check_ml_models),
        ("Dataset", check_dataset),
    ]
    
    passed = 0
    total = len(checks)
    
    for name, check_func in checks:
        print(f"Checking {name}...")
        if check_func():
            passed += 1
        print()
    
    print(f" Validation Results: {passed}/{total} checks passed.")
    
    if passed == total:
        print(" Environment is ready!")
        return True
    else:
        print(" Some issues found. Please fix them before running the application.")
        return False

if __name__ == "__main__":
    main()
```

## Quick Start Commands

### After Environment Setup
```bash
# Activate environment
source venv/bin/activate  # macOS/Linux
# or
venv\Scripts\activate     # Windows

# Validate environment
python validate_env.py

# Start backend
cd backend
python manage.py runserver

# Start frontend (new terminal)
cd frontend
python -m http.server 3000

# Run tests
python manage.py test

# Access application
# Frontend: http://localhost:3000
# Backend API: http://localhost:8000/api
# Admin Panel: http://localhost:8000/admin
```

## Troubleshooting

### Common Issues

1. **Virtual Environment Issues**
   ```bash
   # Remove and recreate venv
   rm -rf venv
   python -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Import Errors**
   ```bash
   # Check Python path
   which python
   python -c "import sys; print(sys.path)"
   ```

3. **Database Issues**
   ```bash
   # Reset database
   rm backend/db.sqlite3
   python manage.py makemigrations
   python manage.py migrate
   ```

4. **ML Model Issues**
   ```bash
   # Check model files
   ls -la ml-models/
   python -c "import joblib; print(joblib.load('ml-models/bus_price_prediction_model.pkl'))"
   ```

---


