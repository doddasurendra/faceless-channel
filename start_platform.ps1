# Start 100% Faceless AI YouTube Automation Platform (Backend + Frontend)
$env:TEMP = 'D:\FacelessYT\storage\temp'
$env:TMP = 'D:\FacelessYT\storage\temp'

Write-Host "Starting FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:TEMP='D:\FacelessYT\storage\temp'; `$env:TMP='D:\FacelessYT\storage\temp'; Set-Location 'D:\FacelessYT\backend'; & 'D:\venvs\faceless-yt\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

Write-Host "Starting React Control Center on http://127.0.0.1:5173 ..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$env:TEMP='D:\FacelessYT\storage\temp'; `$env:TMP='D:\FacelessYT\storage\temp'; Set-Location 'D:\FacelessYT\frontend'; npm run dev"
