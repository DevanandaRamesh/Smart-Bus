@echo off
REM Bus Ticket AI Environment Setup Script for Windows

echo  Setting up Bus Ticket AI Environment...

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo  Python is not installed. Please install Python 3.8 or higher.
    echo Download from: https://www.python.org/downloads/
    pause
    exit /b 1
)

REM Check Python version
for /f "tokens=2 delims= " %%i in ('python --version 2^>^&1') do set python_version=%%i
echo  Python %python_version% detected.

REM Create virtual environment
echo  Creating virtual environment...
if exist venv (
    echo  Virtual environment already exists. Removing it...
    rmdir /s /q venv
)

python -m venv venv
if errorlevel 1 (
    echo  Failed to create virtual environment.
    pause
    exit /b 1
)

REM Activate virtual environment
echo  Activating virtual environment...
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo  Failed to activate virtual environment.
    pause
    exit /b 1
)

REM Upgrade pip
echo ⬆ Upgrading pip...
python -m pip install --upgrade pip

REM Install dependencies
echo  Installing dependencies...
if exist requirements.txt (
    pip install -r requirements.txt
    if errorlevel 1 (
        echo  Failed to install dependencies.
        pause
        exit /b 1
    )
) else (
    echo  requirements.txt not found.
    pause
    exit /b 1
)

REM Copy environment file
echo  Setting up environment file...
if not exist .env (
    if exist .env.example (
        copy .env.example .env
        echo  Created .env file from template
    ) else (
        echo  .env.example not found. Creating basic .env file...
        (
            echo DJANGO_SECRET_KEY=django-insecure-dev-key-for-testing-only
            echo DEBUG=True
            echo ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
            echo DATABASE_URL=sqlite:///db.sqlite3
            echo ML_MODEL_PATH=./ml-models
            echo DATASET_PATH=./datasets
        ) > .env
        echo  Created basic .env file.
    )
) else (
    echo  .env file already exists.
)

REM Create necessary directories
echo  Creating necessary directories...
if not exist logs mkdir logs
if not exist media mkdir media
if not exist staticfiles mkdir staticfiles

REM Run database migrations
echo  Setting up database...
cd backend
python manage.py makemigrations
if errorlevel 1 (
    echo  Failed to create migrations.
    pause
    exit /b 1
)

python manage.py migrate
if errorlevel 1 (
    echo  Failed to run migrations.
    pause
    exit /b 1
)

REM Setup initial data
echo  Setting up initial data...
if exist ..\setup_project.py (
    python ..\setup_project.py
) else (
    echo  setup_project.py not found. Skipping initial data setup.
)

REM Collect static files
echo  Collecting static files...
python manage.py collectstatic --noinput

REM Create superuser 
echo  Do you want to create a superuser? (y/n)
set /p response=
if /i "%response%"=="y" (
    python manage.py createsuperuser
)

cd ..

REM Run validation
echo  Validating environment...
if exist validate_env.py (
    python validate_env.py
) else (
    echo  validate_env.py not found. Skipping validation.
)

echo.
echo  Environment setup complete!
echo.
echo  Next steps:
echo 1. Activate environment: venv\Scripts\activate.bat
echo 2. Start backend: cd backend && python manage.py runserver
echo 3. Start frontend: cd frontend && python -m http.server 3000
echo 4. Open browser: http://localhost:3000
echo 5. Admin panel: http://localhost:8000/admin
echo.
echo  Additional commands:
echo - Deactivate: deactivate
echo - Run tests: cd backend && python manage.py test
echo - Validate environment: python validate_env.py
echo.

