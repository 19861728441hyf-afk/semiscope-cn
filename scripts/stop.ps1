$Ports = @(3000, 8765)
foreach ($Port in $Ports) {
    $Connections = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
    foreach ($Connection in $Connections) {
        Stop-Process -Id $Connection.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}
Write-Host "SemiScope CN services stopped. Evidence and review records were preserved."
