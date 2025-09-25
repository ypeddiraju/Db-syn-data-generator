@echo off
echo Creating Python virtual environment...

REM Check if Python is available
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo Error: Python is not installed or not in PATH
    exit /b 1
)

REM Create virtual environment
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
) else (
    echo Virtual environment already exists.
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Upgrade pip
echo Upgrading pip...
python -m pip install --upgrade pip

REM Install requirements
echo Installing requirements...
pip install -r requirements.txt

REM Create logs directory
if not exist "logs" mkdir logs

REM Copy example env file if .env doesn't exist
if not exist ".env" (
    echo Creating .env file from example...
    copy .env.example .env
)

echo.
echo ========================================
echo Setup complete!
echo ========================================
echo.
echo To activate the virtual environment, run:
echo   venv\Scripts\activate.bat
echo.
echo To run the data generator:
echo   python -m adventureworks_datagen.cli
echo.
echo Or install in development mode:
echo   pip install -e .
echo   awdatagen --help
echo.
pause
