#!/bin/bash

# Bus Ticket AI Environment Setup Script for macOS/Linux

echo " Setting up Bus Ticket AI Environment..."

# Check if Python 3.8+ is installed
if ! command -v python3 &> /dev/null; then
    echo " Python 3 is not installed. Please install Python 3.8 or higher."
    exit 1
fi

# Check Python version
python_version=$(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:2])))')
required_version="3.8"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo " Python $python_version detected. Python 3.8+ required."
    exit 1
fi

echo " Python $python_version detected."

# Create virtual environment
echo " Creating virtual environment..."
if [ -d "venv" ]; then
    echo " Virtual environment already exists. Removing it..."
    rm -rf venv
fi

python3 -m venv venv

# Activate virtual environment
echo " Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo " Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo " Installing dependencies..."
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    echo " requirements.txt not found."
    exit 1
fi

# Copy environment file
echo " Setting up environment file..."
if [ ! -f .env ]; then
    if [ -f ".env.example" ]; then
        cp .env.example .env
        echo " Created .env file from template"
    else
        echo " .env.example not found. Creating basic .env file..."
        cat > .env << EOF
DJANGO_SECRET_KEY=django-insecure-dev-key-for-testing-only
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,0.0.0.0
DATABASE_URL=sqlite:///db.sqlite3
ML_MODEL_PATH=./ml-models
DATASET_PATH=./datasets
EOF
    fi
else
    echo " .env file already exists."
fi

# Create necessary directories
echo " Creating necessary directories..."
mkdir -p logs
mkdir -p media
mkdir -p staticfiles

# Run database migrations
echo " Setting up database..."
cd backend
python manage.py makemigrations
python manage.py migrate

# Setup initial data
echo " Setting up initial data..."
if [ -f "../setup_project.py" ]; then
    python ../setup_project.py
else
    echo " setup_project.py not found. Skipping initial data setup."
fi

# Collect static files
echo " Collecting static files..."
python manage.py collectstatic --noinput

# Create superuser 
echo ""
echo " Do you want to create a superuser? (y/n)"
read -r response
if [[ "$response" =~ ^([yY][eE][sS]|[yY])$ ]]; then
    python manage.py createsuperuser
fi

cd ..

# Run validation
echo " Validating environment..."
python validate_env.py

echo ""
echo " Environment setup complete!"
echo ""
echo " Next steps:"
echo "1. Activate environment: source venv/bin/activate"
echo "2. Start backend: cd backend && python manage.py runserver"
echo "3. Start frontend: cd frontend && python -m http.server 3000"
echo "4. Open browser: http://localhost:3000"
echo "5. Admin panel: http://localhost:8000/admin"
echo ""
echo " Additional commands:"
echo "- Deactivate: deactivate"
echo "- Run tests: cd backend && python manage.py test"
echo "- Validate environment: python validate_env.py"

