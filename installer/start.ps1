# Sanbula launcher: starts the local server (hidden), opens the browser and shows a tray icon (Open / Stop).
# Started by the "Sanbula" desktop shortcut or "Start Sanbula.bat".
. (Join-Path $PSScriptRoot 'common.ps1')
Add-Type -AssemblyName System.Windows.Forms, System.Drawing

$py = Get-InstalledPython
if (-not $py) {  # not installed yet: open the installer instead
    & (Join-Path $PSScriptRoot 'install.ps1')
    exit
}

# Already running? just open it.
foreach ($p in $Ports) {
    if ((Test-SanbulaPort $p) -eq 'sanbula') { Start-Process "http://127.0.0.1:$p"; exit }
}
$port = $Ports | Where-Object { (Test-SanbulaPort $_) -eq 'free' } | Select-Object -First 1
if (-not $port) {
    [Windows.Forms.MessageBox]::Show("لا يوجد منفذ متاح لتشغيل سنبلة.`nNo free port (8765-8775) to run Sanbula.", 'Sanbula', 'OK', 'Error') | Out-Null
    exit 1
}
$url = "http://127.0.0.1:$port"

New-Item -ItemType Directory -Force $DataDir | Out-Null
$server = Start-Process -FilePath $py -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$port") `
    -WorkingDirectory (Join-Path $Root 'backend') -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $DataDir 'server.log') -RedirectStandardError (Join-Path $DataDir 'server-errors.log')

# ---- tray icon
$tray = New-Object Windows.Forms.NotifyIcon
$tray.Icon = New-Object Drawing.Icon (Join-Path $PSScriptRoot 'sanbula.ico')
$tray.Text = 'Sanbula - سنبلة'
$tray.Visible = $true
$menu = New-Object Windows.Forms.ContextMenuStrip
$open = $menu.Items.Add('فتح سنبلة  -  Open Sanbula')
$stop = $menu.Items.Add('إيقاف سنبلة  -  Stop Sanbula')
$tray.ContextMenuStrip = $menu
$tray.ShowBalloonTip(4000, 'Sanbula', "جاري تشغيل سنبلة…`nStarting Sanbula…", 'Info')

$ctx = New-Object Windows.Forms.ApplicationContext
$quit = {
    if (-not $server.HasExited) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
    $tray.Visible = $false; $tray.Dispose(); $ctx.ExitThread()
}
$open.Add_Click({ Start-Process $url })
$tray.Add_DoubleClick({ Start-Process $url })
$stop.Add_Click($quit)

# wait until the server answers, then open the browser; afterwards watch that it keeps running
$started = Get-Date
$ready = $false
$timer = New-Object Windows.Forms.Timer
$timer.Interval = 1000
$timer.Add_Tick({
    if ($server.HasExited) {
        $timer.Stop()
        $err = (Get-Content (Join-Path $DataDir 'server-errors.log') -Tail 8 -ErrorAction SilentlyContinue) -join "`n"
        [Windows.Forms.MessageBox]::Show("توقف سنبلة بشكل غير متوقع.`nSanbula stopped unexpectedly.`n`n$err", 'Sanbula', 'OK', 'Error') | Out-Null
        & $quit; return
    }
    if (-not $script:ready) {
        if ((Test-SanbulaPort $port) -eq 'sanbula') {
            $script:ready = $true
            $tray.ShowBalloonTip(5000, 'Sanbula', "سنبلة يعمل. لإيقافه: اضغط على الأيقونة بالزر الأيمن.`nSanbula is running. Right-click this icon to stop it.", 'Info')
            Start-Process $url
        } elseif (((Get-Date) - $started).TotalSeconds -gt 120) {
            $timer.Stop()
            [Windows.Forms.MessageBox]::Show("لم يبدأ سنبلة خلال دقيقتين.`nSanbula did not start within 2 minutes. See data\server-errors.log", 'Sanbula', 'OK', 'Error') | Out-Null
            & $quit
        }
    }
})
$timer.Start()
[Windows.Forms.Application]::Run($ctx)
