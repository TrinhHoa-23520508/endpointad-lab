# EndpointAD Lab – lệnh gộp cho Windows PowerShell.
# Dùng: powershell -ExecutionPolicy Bypass -File scripts\ead.ps1 <lệnh> [run_id]
# Lệnh: setup | demo-artifact | up | down | logs | check | validate <run_id> | send-logs
#       fetch-data | build-data | train | report <run_id> | import <tệp .tar.gz hoặc artifacts\<run_id>>
param(
    [Parameter(Position = 0)][string]$Command = "help",
    [Parameter(Position = 1)][string]$RunId = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Py = Join-Path $Root ".venv\Scripts\python.exe"
$env:PYTHONUTF8 = "1"   # in tiếng Việt ra console Windows không lỗi cp1252

function Assert-Ok { if ($LASTEXITCODE -ne 0) { throw "Lệnh thất bại (exit $LASTEXITCODE)" } }

switch ($Command) {
    "setup" {
        if (-not (Test-Path $Py)) { py -3.12 -m venv .venv; Assert-Ok }
        & $Py -m pip install -r pipeline\requirements.txt -r pipeline\requirements-train.txt -r pipeline\requirements-data.txt -r ml-service\requirements.txt pytest ruff; Assert-Ok
        if (-not (Test-Path ".env")) { Copy-Item .env.example .env; Write-Host "Đã tạo .env từ .env.example – HÃY đổi mật khẩu/khóa trước khi demo." }
    }
    "demo-artifact" { & $Py -m pipeline.demo --out artifacts; Assert-Ok }
    "up" { docker compose up -d --build; Assert-Ok; docker compose ps }
    "down" { docker compose down }
    "logs" { docker compose logs -f api ml }
    "check" {
        & $Py -m ruff check pipeline tools ml-service; Assert-Ok
        & $Py -m pytest; Assert-Ok
        Push-Location api; mvn -q -B verify; Assert-Ok; Pop-Location
        Push-Location web; npm run lint; Assert-Ok; npm run test -- --run; Assert-Ok; npm run build; Assert-Ok; Pop-Location
    }
    "validate" {
        if (-not $RunId) { throw "Cần run_id: scripts\ead.ps1 validate <run_id>" }
        & $Py tools\validate_artifact.py "artifacts\$RunId"; Assert-Ok
        & $Py tools\verify_metrics.py "artifacts\$RunId"; Assert-Ok
    }
    "fetch-data" { & $Py scriptsetch_datasets.py; Assert-Ok }
    "build-data" {
        if (-not $env:ANON_KEY) {
            $line = Select-String -Path .env -Pattern '^ANON_KEY=(.*)$' -ErrorAction SilentlyContinue
            if ($line) { $env:ANON_KEY = $line.Matches[0].Groups[1].Value }
        }
        & $Py -m pipeline.data build --config configsench.yaml; Assert-Ok
    }
    "train" {
        & $Py -m pipeline.models run --config configs\exp.yaml; Assert-Ok
        & $Py -m pipeline.models export --config configs\exp.yaml --out artifacts; Assert-Ok
    }
    "report" {
        if (-not $RunId) { throw "Cần run_id: scripts\ead.ps1 report <run_id>" }
        & $Py tools\model_report.py "artifacts\$RunId"; Assert-Ok
    }
    "import" {
        if (-not $RunId) { throw "Cần đường dẫn: scripts\ead.ps1 import <run_id>.tar.gz" }
        & $Py scripts\import_artifact.py $RunId; Assert-Ok
    }
    "send-logs" {
        $token = (Select-String -Path .env -Pattern '^INGEST_TOKEN=(.*)$').Matches[0].Groups[1].Value
        & $Py tools\log_sender.py --track W --generate 300 --rate 20 --token $token
    }
    default { Write-Host "Lệnh: setup | demo-artifact | up | down | logs | check | validate <run_id> | send-logs | fetch-data | build-data | train | report <run_id> | import <tệp>" }
}
