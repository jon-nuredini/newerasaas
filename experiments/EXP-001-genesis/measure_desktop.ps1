$exe = Join-Path $PSScriptRoot '.cargo-target\release\exp-001-genesis.exe'
for ($i = 1; $i -le 5; $i++) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $process = Start-Process -FilePath $exe -PassThru
    do { Start-Sleep -Milliseconds 100; $process.Refresh() } until ($process.MainWindowHandle -ne 0 -or $process.HasExited -or $clock.Elapsed.TotalSeconds -gt 20)
    $startup = [math]::Round($clock.Elapsed.TotalMilliseconds)
    if ($process.HasExited -or $process.MainWindowHandle -eq 0) { Write-Output "sample=$i startup=failed"; continue }
    Start-Sleep -Seconds 2
    $process.Refresh()
    $memory = $process.WorkingSet64
    $closed = $process.CloseMainWindow()
    $exited = $process.WaitForExit(5000)
    Write-Output "sample=$i window_ms=$startup app_working_set_bytes=$memory close_requested=$closed exited=$exited"
}
