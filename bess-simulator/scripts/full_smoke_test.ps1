# scripts/full_smoke_test.ps1
# Exercises everything: automated suite, every REST route, error paths,
# all 5 scenarios, WebSocket, and CLI lifecycle. Run from the project root
# with the venv activated. Exits non-zero if anything fails.

$Port = 8080
$Base = "http://127.0.0.1:$Port"
$Failures = 0

function Test-Step {
    param([string]$Name, [scriptblock]$Block)
    try {
        & $Block
        Write-Host "[PASS] $Name" -ForegroundColor Green
    } catch {
        Write-Host "[FAIL] $Name -- $($_.Exception.Message)" -ForegroundColor Red
        $script:Failures++
    }
}

Write-Host "`n== 1. Automated test suite ==" -ForegroundColor Cyan
pytest tests/ -q
ruff check .
ruff format --check .
mypy src/

Write-Host "`n== 2. Start simulator (cell-imbalance) ==" -ForegroundColor Cyan
simulator stop 2>$null | Out-Null
simulator start --scenario cell-imbalance --port $Port
Start-Sleep -Seconds 1

Write-Host "`n== 3. REST routes ==" -ForegroundColor Cyan

Test-Step "GET /api/status" {
    $r = Invoke-RestMethod "$Base/api/status"
    if (-not $r.running) { throw "not running" }
}

Test-Step "GET /api/scenarios (expect 5)" {
    $r = Invoke-RestMethod "$Base/api/scenarios"
    if ($r.Count -ne 5) { throw "got $($r.Count)" }
}

Test-Step "GET /api/health-score (expect Good band 70-89, capped=True)" {
    $r = Invoke-RestMethod "$Base/api/health-score"
    if ($r.score -lt 70 -or $r.score -gt 89 -or -not $r.capped) { throw "got score=$($r.score) capped=$($r.capped)" }
}

Test-Step "GET /api/methods (expect 9, exact key set)" {
    $r = Invoke-RestMethod "$Base/api/methods"
    if ($r.Count -ne 9) { throw "got $($r.Count) methods" }
    $expected = @("id","watch","short","label","value","rangeLabel","message","trend","action") | Sort-Object
    $keys = $r[0].psobject.Properties.Name | Sort-Object
    if (Compare-Object $keys $expected) { throw "key mismatch: $keys" }
}

Test-Step "GET /api/methods/m8 (expect watch=True)" {
    $r = Invoke-RestMethod "$Base/api/methods/m8"
    if (-not $r.watch) { throw "expected watch=True" }
}

Test-Step "GET /api/methods/m1 (expect watch=False)" {
    $r = Invoke-RestMethod "$Base/api/methods/m1"
    if ($r.watch) { throw "expected watch=False" }
}

Test-Step "GET /api/methods/{id}/history?range=7d" {
    $r = Invoke-RestMethod "$Base/api/methods/m1/history?range=7d"
    if ($r.points.Count -eq 0) { throw "no points returned" }
}

Test-Step "GET /api/home-stats (exact key set)" {
    $r = Invoke-RestMethod "$Base/api/home-stats"
    $expected = @("soc","powerFlowW","packTempC","runtimeMin") | Sort-Object
    $keys = $r.psobject.Properties.Name | Sort-Object
    if (Compare-Object $keys $expected) { throw "key mismatch: $keys" }
}

Test-Step "GET /api/registers (4 cells, exact key set)" {
    $r = Invoke-RestMethod "$Base/api/registers"
    $expected = @("v","i","t","soc","cellV","chargeCycles","chargedEnergyWh","dischargedEnergyWh","nameplateAh","updatedAt") | Sort-Object
    $keys = $r.psobject.Properties.Name | Sort-Object
    if (Compare-Object $keys $expected) { throw "key mismatch: $keys" }
    if ($r.cellV.Count -ne 4) { throw "expected 4 cells, got $($r.cellV.Count)" }
}

Test-Step "GET /api/registers/history?range=7d" {
    $r = Invoke-RestMethod "$Base/api/registers/history?range=7d"
    if ($r.soc.Count -eq 0) { throw "no points returned" }
}

Write-Host "`n== 4. Error paths ==" -ForegroundColor Cyan

Test-Step "POST unknown scenario -> 404" {
    try {
        Invoke-RestMethod -Method Post "$Base/api/scenario/nope/activate"
        throw "did not raise"
    } catch {
        if ([int]$_.Exception.Response.StatusCode -ne 404) { throw "got $([int]$_.Exception.Response.StatusCode)" }
    }
}

Test-Step "GET unknown method -> 404" {
    try {
        Invoke-RestMethod "$Base/api/methods/m99"
        throw "did not raise"
    } catch {
        if ([int]$_.Exception.Response.StatusCode -ne 404) { throw "got $([int]$_.Exception.Response.StatusCode)" }
    }
}

Test-Step "GET bad history range -> 422" {
    try {
        Invoke-RestMethod "$Base/api/methods/m1/history?range=bogus"
        throw "did not raise"
    } catch {
        if ([int]$_.Exception.Response.StatusCode -ne 422) { throw "got $([int]$_.Exception.Response.StatusCode)" }
    }
}

Write-Host "`n== 5. All 5 scenarios land in their expected band ==" -ForegroundColor Cyan
$targets = [ordered]@{
    "baseline"       = @(90, 100)
    "cell-imbalance" = @(70, 89)
    "thermal-stress" = @(50, 69)
    "capacity-fade"  = @(50, 69)
    "multi-fault"    = @(10, 49)
}
foreach ($id in $targets.Keys) {
    $range = $targets[$id]
    Test-Step "scenario '$id' -> score in [$($range[0]), $($range[1])]" {
        Invoke-RestMethod -Method Post "$Base/api/scenario/$id/activate" | Out-Null
        Start-Sleep -Milliseconds 300
        $r = Invoke-RestMethod "$Base/api/health-score"
        if ($r.score -lt $range[0] -or $r.score -gt $range[1]) { throw "got $($r.score)" }
    }
}

Write-Host "`n== 6. WebSocket ==" -ForegroundColor Cyan
python scripts/ws_smoke_test.py

Write-Host "`n== 7. CLI lifecycle ==" -ForegroundColor Cyan
Test-Step "double-start is rejected" {
    $out = simulator start --scenario baseline 2>&1 | Out-String
    if ($out -notmatch "Already running") { throw "double-start not rejected: $out" }
}

simulator stop
Start-Sleep -Seconds 1
Test-Step "status after stop shows Not running" {
    $out = simulator status | Out-String
    if ($out -notmatch "Not running") { throw "expected Not running, got: $out" }
}

Write-Host "`n=================================="
if ($Failures -gt 0) {
    Write-Host "$Failures check(s) failed." -ForegroundColor Red
    exit 1
} else {
    Write-Host "All checks passed." -ForegroundColor Green
}
