# Shared helpers for the Sanbula installer and launcher (Windows PowerShell 5.1+).
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$PyFile = Join-Path $Root '.sanbula-python'   # path of the Python that runs Sanbula (written by the installer)
$DataDir = Join-Path $Root 'data'
$Ports = 8765..8775
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

function Get-InstalledPython {
    if (Test-Path $PyFile) {
        $p = (Get-Content $PyFile -Raw).Trim()
        if ($p -and (Test-Path $p)) { return $p }
    }
    return $null
}

function Test-SanbulaPort([int]$Port) {
    # 'sanbula' = our server answers here | 'free' = nothing listens | 'busy' = another program uses the port
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/health" -TimeoutSec 2
        if ($r.app -eq 'sanbula') { return 'sanbula' }
        return 'busy'
    } catch {
        $c = New-Object Net.Sockets.TcpClient
        try { $c.Connect('127.0.0.1', $Port); return 'busy' } catch { return 'free' } finally { $c.Close() }
    }
}
