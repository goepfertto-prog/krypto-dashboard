# PowerShell Skript zur Registrierung als Windows Task (läuft im Hintergrund, startet bei Systemstart)
$Action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c cd /d C:\Users\goepf\Desktop\Omniroute-Test && start_signal_scanner.bat"
$Trigger = New-ScheduledTaskTrigger -AtStartup
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 365)
Register-ScheduledTask -TaskName "OmnirouteSignalScanner" -Action $Action -Trigger $Trigger -Settings $Settings -Description "Dauerhafter Trading Signal Scanner mit automatischem Watchdog" -Force
Write-Output "Task erfolgreich registriert!"
