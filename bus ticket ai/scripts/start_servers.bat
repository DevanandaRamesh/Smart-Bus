@echo off
REM Start both backend and frontend servers

echo Starting Bus Ticket AI Development Servers...
echo.

REM Start backend in new window
start "Backend Server" cmd /k "cd /d c:\Users\ADMIN\Desktop\Projects\bus ticket ai\backend && python manage.py runserver"

REM Wait 2 seconds for backend to start
timeout /t 2 /nobreak >nul

REM Start frontend in new window
start "Frontend Server" cmd /k "cd /d c:\Users\ADMIN\Desktop\Projects\bus ticket ai\frontend && python -m http.server 3000"

echo.
echo Servers started in separate windows!
echo Backend: http://127.0.0.1:8000
echo Frontend: http://127.0.0.1:3000
echo.
echo Close this window to keep servers running.
pause
