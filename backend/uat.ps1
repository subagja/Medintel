# Episteme-ID - Mode UAT / validasi ahli (data beku)
#
# Pemakaian (dari folder backend):
#   .\uat.ps1 reset -Copy P1     # reset salinan kerja peserta P1 (D0 = hari ini)
#   .\uat.ps1 reset-semua        # reset P1..P5 sekaligus (D0 sama untuk semua)
#   .\uat.ps1 server -Copy P1    # jalankan salinan P1 (port 8001; P2 = 8002, dst.)
#   .\uat.ps1 verify -Copy P1    # daftar periksa Instrumen F untuk salinan P1
#   .\uat.ps1 tabel              # skenario, kunci jawaban, panduan ahli ke uat\
#   .\uat.ps1 ekspor-nyata       # SEKALI, sebelum reset: salin isi artikel nyata
#                                # kasus K dari database penelitian (hanya baca)
#                                # ke uat\data\artikel_nyata.json (tidak ikut git)
#   .\uat.ps1 ekspor-nyata -Sementara   # artikel yang tidak ada di DB ini diberi
#                                # teks pengganti berlabel (uji coba saja)
#   .\uat.ps1 reset -AnchorDate 2026-12-10   # kunci D0 ke tanggal tertentu
#
# Mode multi-salinan, SAMA dengan Railway (/p1/ .. /p50/, /ahli/, /kontrol/):
#   .\uat.ps1 multi              # http://127.0.0.1:8000 (salinan dibuat sekali)
#   .\uat.ps1 multi -Port 8080 -Copies 50
# Data di uat\data\multi\ (tidak ikut git). Password /kontrol/ diambil dari
# MEDINTEL_UAT_ADMIN_PASSWORD di backend\.env; bila kosong: Episteme-UAT-2026.
#
# Salinan kerja: P1..P5 untuk peserta UAT (akun peserta_p1..peserta_p5 hanya
# ada di salinannya sendiri), AHLI untuk validasi ahli, tanpa -Copy = salinan
# umum (uat\uat.sqlite3). Setiap salinan adalah database SQLite terpisah, jadi
# validasi di satu salinan tidak muncul di salinan lain, dan data kerja di
# Postgres tidak tersentuh. Hentikan server salinan itu sebelum reset.
param(
    [Parameter(Position = 0)]
    [ValidateSet("reset", "reset-semua", "server", "verify", "tabel", "ekspor-nyata", "multi")]
    [string]$Action = "reset",
    [ValidateSet("", "P1", "P2", "P3", "P4", "P5", "AHLI")]
    [string]$Copy = "",
    [string]$AnchorDate = "",
    [string]$Port = "",
    [int]$Copies = 50,
    [switch]$Sementara
)

$ErrorActionPreference = "Stop"
$backend = $PSScriptRoot
$python = Join-Path $backend "..\venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Python virtual environment tidak ditemukan: $python"
}
Set-Location $backend

function Use-Copy([string]$name) {
    $file = if ($name) { "uat_$($name.ToLower()).sqlite3" } else { "uat.sqlite3" }
    $dbPath = (Join-Path $backend "uat\$file") -replace "\\", "/"
    $env:MEDINTEL_UAT_MODE = "1"
    # "0" (bukan dihapus) supaya MEDINTEL_UAT_MULTI=1 di .env tidak ikut terbaca.
    $env:MEDINTEL_UAT_MULTI = "0"
    if (-not $env:MEDINTEL_AI_MODE) { $env:MEDINTEL_AI_MODE = "replay" }
    $env:MEDINTEL_UAT_COPY = $name
    $env:DATABASE_URL = "sqlite:///$dbPath"
    $env:AUTO_INTEGRATED_PROCESSING = "false"
}

function Reset-Copy([string]$name, [string]$anchor) {
    Use-Copy $name
    $label = if ($name) { $name } else { "umum" }
    Write-Host "=== Reset salinan kerja $label ==="
    $resetArgs = @("manage.py", "uat_reset", "--yes", "--anchor-date", $anchor)
    & $python @resetArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $python manage.py uat_verify
    & $python manage.py uat_scenarios --with-results
}

$anchor = if ($AnchorDate) { $AnchorDate } else { (Get-Date).ToString("yyyy-MM-dd") }

# Variabel di bawah hanya berlaku selama skrip ini berjalan. Tanpa ini, $env:
# yang diubah (mis. MEDINTEL_UAT_MULTI dari "multi") tertinggal di jendela
# PowerShell dan membuat perintah berikutnya (mis. ekspor-nyata) salah database.
$touched = @(
    "DATABASE_URL", "MEDINTEL_UAT_MODE", "MEDINTEL_UAT_COPY", "MEDINTEL_UAT_MULTI",
    "MEDINTEL_UAT_DATA_DIR", "MEDINTEL_UAT_COPIES", "MEDINTEL_UAT_ADMIN_PASSWORD",
    "MEDINTEL_AI_MODE", "AUTO_INTEGRATED_PROCESSING"
)
# Sisa dari versi skrip lama yang belum membersihkan diri.
foreach ($name in @("MEDINTEL_UAT_MULTI", "MEDINTEL_UAT_DATA_DIR", "MEDINTEL_UAT_COPIES")) {
    Remove-Item "Env:$name" -ErrorAction SilentlyContinue
}
if ($env:DATABASE_URL -like "sqlite:*uat*") { Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue }

$saved = @{}
foreach ($name in $touched) { $saved[$name] = [Environment]::GetEnvironmentVariable($name) }
try {
switch ($Action) {
    "ekspor-nyata" {
        # Pakai database penelitian dari backend\.env, bukan salinan UAT.
        foreach ($name in @("DATABASE_URL", "MEDINTEL_UAT_MODE", "MEDINTEL_UAT_COPY")) {
            Remove-Item "Env:$name" -ErrorAction SilentlyContinue
        }
        # Bukan mode multi-salinan, walaupun .env memuat MEDINTEL_UAT_MULTI=1.
        $env:MEDINTEL_UAT_MULTI = "0"
        $exportArgs = @("manage.py", "uat_export_real")
        if ($Sementara) { $exportArgs += "--sementara" }
        & $python @exportArgs
        exit $LASTEXITCODE
    }
    "reset" { Reset-Copy $Copy $anchor }
    "reset-semua" {
        foreach ($name in @("P1", "P2", "P3", "P4", "P5")) { Reset-Copy $name $anchor }
        Write-Host "Bandingkan 'sidik data' di uat\DAFTAR_PERIKSA_F_P1..P5.md: harus sama."
    }
    "server" {
        Use-Copy $Copy
        if (-not $Port) {
            $Port = switch ($Copy) {
                "P1" { "8001" } "P2" { "8002" } "P3" { "8003" } "P4" { "8004" } "P5" { "8005" }
                "AHLI" { "8010" } default { "8000" }
            }
        }
        $account = if ($Copy -like "P*") { "peserta_$($Copy.ToLower())" } else { "uat_analis, uat_reviewer, pakar_1 ..." }
        Write-Host "Mode UAT aktif, salinan $Copy. Buka http://127.0.0.1:$Port (akun: $account)"
        Write-Host "Worker koleksi sengaja tidak dijalankan: data kasus K-01..K-05 tetap beku selama sesi."
        & $python manage.py runserver $Port
    }
    "multi" {
        # Sama dengan service Railway: satu server, banyak salinan SQLite beku.
        # DATABASE_URL diarahkan ke SQLite supaya Postgres riset di .env tidak terpakai.
        $dataDir = Join-Path $backend "uat\data\multi"
        New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
        foreach ($name in @("MEDINTEL_UAT_MODE", "MEDINTEL_UAT_COPY")) {
            Remove-Item "Env:$name" -ErrorAction SilentlyContinue
        }
        $env:MEDINTEL_UAT_MULTI = "1"
        $env:MEDINTEL_UAT_DATA_DIR = $dataDir
        $env:MEDINTEL_UAT_COPIES = "$Copies"
        $env:DATABASE_URL = "sqlite:///" + ((Join-Path $dataDir "uat_belum_dipilih.sqlite3") -replace "\\", "/")
        $env:AUTO_INTEGRATED_PROCESSING = "false"
        if (-not $env:MEDINTEL_AI_MODE) { $env:MEDINTEL_AI_MODE = "replay" }
        $envFile = Join-Path $backend ".env"
        $hasAdmin = (Test-Path $envFile) -and (Select-String -Path $envFile -Pattern "^\s*MEDINTEL_UAT_ADMIN_PASSWORD\s*=\s*\S" -Quiet)
        if (-not $env:MEDINTEL_UAT_ADMIN_PASSWORD -and -not $hasAdmin) {
            $env:MEDINTEL_UAT_ADMIN_PASSWORD = "Episteme-UAT-2026"
        }

        # artikel_nyata.json dari ekspor-nyata dipakai juga oleh mode multi.
        $real = Join-Path $backend "uat\data\artikel_nyata.json"
        $realMulti = Join-Path $dataDir "artikel_nyata.json"
        if ((Test-Path $real) -and (-not (Test-Path $realMulti) -or
                (Get-Item $real).LastWriteTime -gt (Get-Item $realMulti).LastWriteTime)) {
            Copy-Item $real $realMulti -Force
        }

        & $python manage.py uat_multi siapkan
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        if (Test-Path $realMulti) {
            # Pertama kali (atau setelah -Copies dinaikkan): buat salinan yang belum ada.
            & $python manage.py uat_multi reset --yang-belum-ada --anchor-date $anchor
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            if (-not (Test-Path (Join-Path $dataDir "uat_ahli.sqlite3"))) {
                & $python manage.py uat_multi reset --salinan AHLI --anchor-date $anchor
                if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
            }
        } else {
            Write-Host "artikel_nyata.json belum ada: jalankan .\uat.ps1 ekspor-nyata dulu, atau unggah di /kontrol/."
        }

        # Sama dengan Railway: file statis dari collectstatic (aman bila DEBUG=False).
        & $python manage.py collectstatic --noinput -v 0
        if (-not $Port) { $Port = "8000" }
        Write-Host ""
        Write-Host "Mode UAT multi-salinan (sama dengan Railway)."
        Write-Host "  Aplikasi: http://127.0.0.1:$Port/  (login peserta_p1 .. peserta_p$Copies = data peserta itu; pakar_1..3 = data ahli)"
        Write-Host "  Cadangan: http://127.0.0.1:$Port/p1/ .. /p$Copies/ dan /ahli/"
        Write-Host "  Kontrol : http://127.0.0.1:$Port/kontrol/"
        Write-Host "Worker koleksi tidak dijalankan. Hentikan dengan Ctrl+C."
        & $python manage.py runserver $Port
    }
    "verify" { Use-Copy $Copy; & $python manage.py uat_verify }
    "tabel" { Use-Copy $Copy; & $python manage.py uat_scenarios --with-results }
}
} finally {
    foreach ($name in $touched) { [Environment]::SetEnvironmentVariable($name, $saved[$name]) }
}
