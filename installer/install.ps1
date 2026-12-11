# Sanbula installer window: installs Python (if needed) and the libraries, creates shortcuts, then opens Sanbula.
# Started by "Install Sanbula.bat". Nothing here needs administrator rights: everything goes in the user's profile / this folder.
# -Auto: start installing at once and close the window when done (exit code 0 = success).
param([switch]$Auto)
. (Join-Path $PSScriptRoot 'common.ps1')
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$PyVersion = '3.13.9'
$PyUrl = "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-amd64.exe"
$Coral = [Drawing.Color]::FromArgb(240, 88, 60)
$Font = New-Object Drawing.Font('Segoe UI', 10)

# ---------------------------------------------------------------- window
$form = New-Object Windows.Forms.Form
$form.Text = 'Sanbula - سنبلة'
$form.Size = New-Object Drawing.Size(620, 520)
$form.StartPosition = 'CenterScreen'
$form.FormBorderStyle = 'FixedDialog'
$form.MaximizeBox = $false
$form.Font = $Font
$form.BackColor = [Drawing.Color]::White
$ico = Join-Path $PSScriptRoot 'sanbula.ico'
if (Test-Path $ico) { $form.Icon = New-Object Drawing.Icon($ico) }

$title = New-Object Windows.Forms.Label
$title.Text = "تثبيت سنبلة`r`nInstall Sanbula"
$title.Font = New-Object Drawing.Font('Segoe UI', 15, [Drawing.FontStyle]::Bold)
$title.ForeColor = $Coral
$title.SetBounds(20, 15, 570, 60)
$title.TextAlign = 'MiddleCenter'

$intro = New-Object Windows.Forms.Label
$intro.Text = "سيقوم البرنامج بتجهيز كل ما يحتاجه سنبلة على هذا الجهاز. يحتاج اتصالاً بالإنترنت وقد يستغرق 5 إلى 15 دقيقة.`r`nThis prepares everything Sanbula needs on this PC. It needs internet and can take 5-15 minutes."
$intro.SetBounds(20, 80, 570, 60)
$intro.TextAlign = 'MiddleCenter'

$status = New-Object Windows.Forms.Label
$status.Text = 'اضغط «تثبيت» للبدء  -  Click Install to start'
$status.Font = New-Object Drawing.Font('Segoe UI', 10, [Drawing.FontStyle]::Bold)
$status.SetBounds(20, 150, 570, 45)
$status.TextAlign = 'MiddleCenter'

$bar = New-Object Windows.Forms.ProgressBar
$bar.SetBounds(20, 200, 570, 22)
$bar.Maximum = 100

$log = New-Object Windows.Forms.TextBox
$log.Multiline = $true
$log.ScrollBars = 'Vertical'
$log.ReadOnly = $true
$log.Font = New-Object Drawing.Font('Consolas', 8.5)
$log.SetBounds(20, 235, 570, 170)
$log.BackColor = [Drawing.Color]::FromArgb(255, 246, 243)

$btn = New-Object Windows.Forms.Button
$btn.Text = 'تثبيت  -  Install'
$btn.SetBounds(200, 420, 210, 42)
$btn.BackColor = $Coral
$btn.ForeColor = [Drawing.Color]::White
$btn.FlatStyle = 'Flat'
$btn.Font = New-Object Drawing.Font('Segoe UI', 11, [Drawing.FontStyle]::Bold)

$form.Controls.AddRange(@($title, $intro, $status, $bar, $log, $btn))

function Say([string]$ar, [string]$en, [int]$pct) {
    $status.Text = "$ar`r`n$en"
    if ($pct -ge 0) { $bar.Value = [Math]::Min($pct, 100) }
    Log "== $en"
}
$LogFile = Join-Path $Root 'install-log.txt'  # kept for support: send this file if the install fails
function Log([string]$line) {
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
    $log.AppendText($line + "`r`n")
    [Windows.Forms.Application]::DoEvents()
}

# Runs a program without freezing the window; its output goes to the log box. Returns the exit code.
function Run([string]$exe, [string[]]$argList, [string]$cwd = $Root) {
    $out = [IO.Path]::GetTempFileName(); $err = [IO.Path]::GetTempFileName()
    $quoted = $argList | ForEach-Object { if ($_ -match '\s') { '"' + $_ + '"' } else { $_ } }
    Log ("> " + (Split-Path $exe -Leaf) + ' ' + ($quoted -join ' '))
    $p = Start-Process -FilePath $exe -ArgumentList $quoted -WorkingDirectory $cwd -NoNewWindow -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle  # PS 5.1 quirk: without reading the handle now, ExitCode is empty after the process ends
    $seen = 0
    while (-not $p.HasExited) {
        Start-Sleep -Milliseconds 300
        $lines = @(Get-Content $out -ErrorAction SilentlyContinue)
        for ($i = $seen; $i -lt $lines.Count; $i++) { Log $lines[$i] }
        $seen = $lines.Count
        [Windows.Forms.Application]::DoEvents()
    }
    $p.WaitForExit()
    $lines = @(Get-Content $out -ErrorAction SilentlyContinue)
    for ($i = $seen; $i -lt $lines.Count; $i++) { Log $lines[$i] }
    $code = [int]$p.ExitCode
    if ($code -ne 0) { Log "(exit code $code)"; Get-Content $err -ErrorAction SilentlyContinue | Select-Object -Last 15 | ForEach-Object { Log $_ } }
    Remove-Item $out, $err -ErrorAction SilentlyContinue
    return $code
}

# A Python 3.11+ (64-bit) already on this PC? Returns its python.exe or $null.
function Find-Python {
    $check = 'import sys,struct; print(sys.executable if sys.version_info >= (3, 11) and struct.calcsize(chr(80)) == 8 else str())'  # no double quotes: PS 5.1 mangles them in native arguments
    $cands = @()
    if (Get-Command py -ErrorAction SilentlyContinue) { $cands += , @('py', '-3.13'); $cands += , @('py', '-3.12'); $cands += , @('py', '-3') }
    Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe" -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $cands += , @($_.FullName) }
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { $cands += , @($cmd.Source) }
    foreach ($c in $cands) {
        try {
            $exe = $c[0]; $rest = @($c | Select-Object -Skip 1)
            $r = (& $exe @rest -c $check 2>$null | Select-Object -First 1)
            if ($r -and (Test-Path $r.Trim())) { return $r.Trim() }
        } catch { }
    }
    return $null
}

function Install-Python {
    Say 'تنزيل Python من الموقع الرسمي…' 'Downloading Python from python.org…' 8
    $setup = Join-Path $env:TEMP "python-$PyVersion-amd64.exe"
    $wc = New-Object Net.WebClient
    $task = $wc.DownloadFileTaskAsync($PyUrl, $setup)
    while (-not $task.IsCompleted) { Start-Sleep -Milliseconds 300; [Windows.Forms.Application]::DoEvents() }
    if ($task.IsFaulted) { throw "Download failed: $($task.Exception.InnerException.Message)" }
    $sig = Get-AuthenticodeSignature $setup
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        throw 'The downloaded Python installer is not signed by the Python Software Foundation. Stopped for safety.'
    }
    Say 'تثبيت Python…' 'Installing Python…' 15
    $code = Run $setup @('/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_launcher=0', 'Include_test=0', 'Shortcuts=0')
    Remove-Item $setup -ErrorAction SilentlyContinue
    if ($code -ne 0) { throw "Python setup failed (code $code)" }
}

function New-Shortcut([string]$path) {
    $ws = New-Object -ComObject WScript.Shell
    $s = $ws.CreateShortcut($path)
    $s.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    $s.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Root\installer\start.ps1`""
    $s.WorkingDirectory = $Root
    $s.IconLocation = "$Root\installer\sanbula.ico"
    $s.WindowStyle = 7
    $s.Description = 'Sanbula - Alwafra Bakery data analyst'
    $s.Save()
}

function Install-All {
    if (-not (Test-Path (Join-Path $Root 'frontend\dist\index.html'))) {
        throw 'The folder frontend\dist is missing. Download the full project again (Code > Download ZIP) and extract all of it.'
    }
    Say 'البحث عن Python على الجهاز…' 'Looking for Python…' 3
    $py = Find-Python
    if (-not $py) { Install-Python; $py = Find-Python }
    if (-not $py) { throw 'Python could not be found after installing it. Restart the PC and run the installer again.' }
    Log "Python: $py"

    Say 'تجهيز بيئة سنبلة…' 'Creating the Sanbula environment…' 25
    $venv = Join-Path $Root '.venv'
    $vpy = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path $vpy)) {
        if ((Run $py @('-m', 'venv', $venv)) -ne 0) { throw 'Could not create the Python environment.' }
    }
    Say 'تنزيل وتثبيت المكتبات (هذه أطول خطوة)…' 'Downloading and installing libraries (the longest step)…' 35
    $null = Run $vpy @('-m', 'pip', 'install', '--upgrade', 'pip', '--disable-pip-version-check')
    $req = Join-Path $Root 'requirements.txt'
    $code = Run $vpy @('-m', 'pip', 'install', '-r', $req, '--disable-pip-version-check')
    $runner = $vpy
    Say 'التحقق من المكتبات…' 'Checking the libraries…' 80
    if ($code -ne 0 -or (Run $vpy @('-c', 'import pandas, duckdb, fastapi, uvicorn, openpyxl, plotly; print(1)')) -ne 0) {
        # some PCs block programs inside new folders (application control): fall back to the main Python
        Log 'The environment did not work; installing for the user instead.'
        if ((Run $py @('-m', 'pip', 'install', '--user', '-r', $req, '--disable-pip-version-check')) -ne 0) { throw 'Installing the libraries failed. Check the internet connection and try again.' }
        if ((Run $py @('-c', 'import pandas, duckdb, fastapi, uvicorn, openpyxl, plotly; print(1)')) -ne 0) { throw 'The libraries were installed but cannot be loaded.' }
        $runner = $py
    }
    Set-Content -Path $PyFile -Value $runner -Encoding ASCII
    New-Item -ItemType Directory -Force $DataDir | Out-Null

    Say 'إنشاء اختصار على سطح المكتب…' 'Creating desktop and Start menu shortcuts…' 92
    New-Shortcut (Join-Path ([Environment]::GetFolderPath('Desktop')) 'Sanbula.lnk')
    New-Shortcut (Join-Path ([Environment]::GetFolderPath('Programs')) 'Sanbula.lnk')
    Say 'تم التثبيت بنجاح! اضغط «فتح سنبلة».' 'Installed! Click "Open Sanbula".' 100
}

$state = 'ready'
$btn.Add_Click({
    if ($state -eq 'done') {
        Start-Process "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -ArgumentList "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Root\installer\start.ps1`"" -WindowStyle Hidden
        $form.Close(); return
    }
    $btn.Enabled = $false
    try {
        Install-All
        $script:state = 'done'
        $btn.Text = 'فتح سنبلة  -  Open Sanbula'
    } catch {
        Log ('ERROR: ' + $_.Exception.Message)
        $status.Text = "حدثت مشكلة. التفاصيل بالأسفل، أعد المحاولة بعد حلها.`r`nSomething went wrong (details below). Fix it and try again."
        $status.ForeColor = $Coral
        $btn.Text = 'إعادة المحاولة  -  Retry'
    }
    $btn.Enabled = $true
})

if ($Auto) {
    $form.Add_Shown({
        $btn.PerformClick()
        $script:exitCode = if ($state -eq 'done') { 0 } else { 1 }
        $form.Close()
    })
}
$exitCode = 0
[void]$form.ShowDialog()
exit $exitCode
