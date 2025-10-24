@echo off
echo Checking Docker setup...

REM Check if Docker is installed
where docker >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo X Docker is not installed. Please install Docker Desktop first.
    exit /b 1
)

REM Check if Docker daemon is running
docker info >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo X Docker daemon is not running. Please start Docker Desktop.
    echo   Look for Docker Desktop in your system tray and start it.
    exit /b 1
)

echo √ Docker is installed and running

REM Check if we're in the right directory
if not exist "docker-compose.yml" (
    echo X docker-compose.yml not found. Are you in the right directory?
    echo   Current directory: %CD%
    exit /b 1
)

echo √ Found docker-compose.yml

REM Check if .env file exists
if not exist ".env" (
    echo ! No .env file found. Creating from example...
    if exist ".env.example" (
        copy .env.example .env
        echo   Please edit .env file with your actual API keys
    ) else (
        echo X No .env.example file found either. Please create .env file manually.
    )
)

echo Building Docker images...
docker compose build

if %ERRORLEVEL% EQU 0 (
    echo √ Docker build successful!
    echo.
    echo You can now run the application using:
    echo    API server:     docker compose up api
    echo    CLI mode:       docker compose run --rm cli
    echo    Single query:   docker compose run --rm cli python company_agent.py -c "Company" -o "objective"
) else (
    echo X Docker build failed. Please check the error messages above.
)
