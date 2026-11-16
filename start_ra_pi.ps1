# Start RA pi Backend (FastAPI :8000) and Frontend (Next.js :3000)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Write-Host "Starting RA pi Enterprise Backend on http://127.0.0.1:8000 ..."
$backend = Start-Process -FilePath "$root\venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory $root -PassThru

Write-Host "Starting RA pi Enterprise Frontend on http://127.0.0.1:3000 ..."
$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev" `
    -WorkingDirectory "$root\frontend" -PassThru

Write-Host "RA pi is running. Frontend: http://localhost:3000 | Backend API Docs: http://localhost:8000/docs"
Write-Host "Backend PID: $($backend.Id) | Frontend PID: $($frontend.Id)"
