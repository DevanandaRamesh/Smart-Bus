# Start both backend and frontend servers

Write-Host "Starting Bus Ticket AI Development Servers..." -ForegroundColor Green
Write-Host ""

# Start backend in background
$backend = Start-Process -FilePath "python" -ArgumentList "manage.py", "runserver" -WorkingDirectory "c:\Users\ADMIN\Desktop\Projects\bus ticket ai\backend" -PassThru

# Wait 2 seconds for backend to start
Start-Sleep -Seconds 2

# Start frontend in background
$frontend = Start-Process -FilePath "python" -ArgumentList "-m", "http.server", "3000" -WorkingDirectory "c:\Users\ADMIN\Desktop\Projects\bus ticket ai\frontend" -PassThru

Write-Host ""
Write-Host "Servers started successfully!" -ForegroundColor Green
Write-Host "Backend: http://127.0.0.1:8000" -ForegroundColor Cyan
Write-Host "Frontend: http://127.0.0.1:3000" -ForegroundColor Cyan
Write-Host ""
Write-Host "Press Ctrl+C to stop both servers" -ForegroundColor Yellow

# Wait for user to stop
try {
    while ($true) {
        Start-Sleep -Seconds 1
    }
}
finally {
    Write-Host "Stopping servers..." -ForegroundColor Red
    Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
    Write-Host "Servers stopped." -ForegroundColor Red
}
