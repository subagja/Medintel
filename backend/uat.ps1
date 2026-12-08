# Episteme-ID - Mode UAT / validasi ahli (data beku)
#
# Pemakaian (dari folder backend):
#   .\uat.ps1 reset      # hapus DB UAT lalu isi ulang data beku (D0 = hari ini)
#   .\uat.ps1 server     # jalankan web + worker koleksi pada mode UAT
#   .\uat.ps1 verify     # cek otomatis 19 skenario terhadap data beku
#   .\uat.ps1 tabel      # buat uat\SKENARIO_UAT.md dan .csv (lampiran)
#   .\uat.ps1 reset -AnchorDate 2026-12-10   # kunci D0 ke tanggal tertentu
#
# Database UAT terpisah (uat\uat.sqlite3), jadi data kerja di Postgres
# tidak tersentuh. Hentikan server sebelum reset.
param(
    [Parameter(Position = 0)]
    [ValidateSet("reset", "server", "verify", "tabel")]
    [string]$Action = "reset",
    [string]$AnchorDate = "",
    [string]$Port = "8000"
)

$ErrorActionPreference = "Stop"
$backend = $PSScriptRoot
$python = Join-Path $backend "..\venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python virtual environment tidak ditemukan: $python"
}

$dbPath = (Join-Path $backend "uat\uat.sqlite3") -replace "\\", "/"
$env:MEDINTEL_UAT_MODE = "1"
if (-not $env:MEDINTEL_AI_MODE) { $env:MEDINTEL_AI_MODE = "replay" }
$env:DATABASE_URL = "sqlite:///$dbPath"
$env:AUTO_INTEGRATED_PROCESSING = "false"
Set-Location $backend

switch ($Action) {
    "reset" {
        $resetArgs = @("manage.py", "uat_reset", "--yes")
        if ($AnchorDate) { $resetArgs += @("--anchor-date", $AnchorDate) }
        & $python @resetArgs
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $python manage.py uat_verify
        & $python manage.py uat_scenarios --with-results
    }
    "server" {
        Start-Process powershell.exe -WorkingDirectory $backend `
            -ArgumentList "-NoExit", "-Command", "& '$python' manage.py run_collection_worker"
        Write-Host "Mode UAT aktif. Buka http://127.0.0.1:$Port (akun: uat_analis, uat_reviewer, ...)"
        & $python manage.py runserver $Port
    }
    "verify" { & $python manage.py uat_verify }
    "tabel" { & $python manage.py uat_scenarios --with-results }
}
