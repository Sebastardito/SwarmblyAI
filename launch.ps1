# Swarmbly AI — start it and open it (Windows, PowerShell).
#   .\launch.ps1                 start Ollama if needed, start the App, open the browser
#   .\launch.ps1 --background    the same, detached (log in .swarmbly\logs\app.log)
#   .\launch.ps1 --status | --stop | --logs | doctor | --help
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$es = (Get-Culture).TwoLetterISOLanguageName -eq "es"
$py = $null
$recorded = $null
if (Test-Path ".swarmbly\install.json") {
    try { $recorded = (Get-Content ".swarmbly\install.json" -Raw | ConvertFrom-Json).venv } catch { }
}
foreach ($venv in @($recorded, ".venv")) {
    if ($venv -and (Test-Path (Join-Path $venv "Scripts\python.exe")) -and (Test-Path (Join-Path $venv "Scripts\swarmbly-app.exe"))) {
        $py = Join-Path $venv "Scripts\python.exe"; break
    }
}
if (-not $py) {
    if ($es) { Write-Host "Swarmbly no está instalado en esta carpeta. Instálalo primero:  .\install.ps1" }
    else { Write-Host "Swarmbly is not installed in this folder. Install it first:  .\install.ps1" }
    exit 1
}
& $py "installer\launch.py" @args
exit $LASTEXITCODE
