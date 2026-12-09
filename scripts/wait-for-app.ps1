# Waits up to 3 minutes for the app to answer. Used by start-windows.bat.
for ($i = 0; $i -lt 90; $i++) {
    try {
        Invoke-WebRequest -UseBasicParsing -Uri "http://localhost:3000" -TimeoutSec 2 | Out-Null
        exit 0
    } catch {
        Start-Sleep -Seconds 2
    }
}
exit 1
