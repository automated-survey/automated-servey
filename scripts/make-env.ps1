# Creates .env from .env.example with new random passwords. Used by start-windows.bat.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
if (Test-Path .env) { exit 0 }

function New-Secret([int]$Length) {
    $chars = [char[]]"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    $bytes = New-Object byte[] $Length
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    -join ($bytes | ForEach-Object { $chars[$_ % $chars.Length] })
}

$db = New-Secret 24
$secret = New-Secret 40
$lines = Get-Content .env.example | ForEach-Object {
    if ($_ -match '^POSTGRES_PASSWORD=') { "POSTGRES_PASSWORD=$db" }
    elseif ($_ -match '^(DATABASE_URL=postgresql\+psycopg://[^:]*:)[^@]*(@.*)$') { $Matches[1] + $db + $Matches[2] }
    elseif ($_ -match '^SECRET_KEY=') { "SECRET_KEY=$secret" }
    else { $_ }
}
Set-Content -Path .env -Value $lines -Encoding ascii
