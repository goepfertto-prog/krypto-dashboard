# PowerShell Skript zur Registrierung des wöchentlichen Aktien-Updates
# Läuft im Hintergrund, startet jeden Montag um 08:00 Uhr
$Action = New-ScheduledTaskAction -Execute "C:\Users\goepf\AppData\Local\Programs\Python\Python312\python.exe" -Argument "-X utf8 -I skripte\update.py daten\holdings.json trader-skill daten\data_neu.json daten\data.json"
$Action2 = New-ScheduledTaskAction -Execute "C:\Users\goepf\AppData\Local\Programs\Python\Python312\python.exe" -Argument "-X utf8 -I skripte\export.py daten\data_neu.json daten_neu"
$Trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 08:00
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 7)
$Description = "Wöchentlicher Aktien- und Daten-Update (Yahoo, SEC, News) + Export für Dashboard"
Register-ScheduledTask -TaskName "OmnirouteAktienUpdate" -Action $Action -Action $Action2 -Trigger $Trigger -Settings $Settings -Description $Description -Force
Write-Output "Task 'OmnirouteAktienUpdate' erfolgreich registriert! Läuft jeden Montag um 08:00."