# Super Trader Engine - Watchdog Task Scheduler Setup
# Run as Administrator

$TaskName = "SuperTraderEngineWatchdog"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatchFile = Join-Path $ProjectDir "start_watchdog.bat"

Write-Host ""
Write-Host "================================================================================"
Write-Host "Setting up Super Trader Engine - Watchdog Service"
Write-Host "================================================================================"
Write-Host ""

# Check admin privileges
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")

if (-not $isAdmin) {
    Write-Host "ERROR: This script must be run as Administrator"
    Write-Host ""
    Write-Host "Please do one of the following:"
    Write-Host "1. Right-click this file and select 'Run with PowerShell' as Administrator"
    Write-Host "2. Run from PowerShell as Admin: Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process; & 'setup_watchdog.ps1'"
    Write-Host ""
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host "Project directory: $ProjectDir"
Write-Host "Batch file: $BatchFile"
Write-Host "Task name: $TaskName"
Write-Host ""

# Check if batch file exists
if (-not (Test-Path $BatchFile)) {
    Write-Host "ERROR: Batch file not found: $BatchFile"
    Read-Host "Press Enter to exit"
    exit 1
}

# Remove existing task if it exists
Write-Host "Removing existing watchdog task (if any)..."
$existingTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existingTask) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "  Existing task removed"
}

Write-Host ""
Write-Host "Creating new Watchdog Task..."

# Create trigger (at startup, then every 5 minutes)
$trigger = @(
    (New-ScheduledTaskTrigger -AtStartup),
    (New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 5))
)

# Create action (run batch file)
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatchFile`""

# Create settings
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RunOnlyIfNetworkAvailable:$false `
    -MultipleInstances IgnoreNew

# Create principal (run as SYSTEM)
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

# Register the task
try {
    $task = Register-ScheduledTask -TaskName $TaskName `
        -Trigger $trigger `
        -Action $action `
        -Settings $settings `
        -Principal $principal `
        -Description "Super Trader Engine Watchdog - Monitors engine health and sends alerts" `
        -Force

    Write-Host ""
    Write-Host "================================================================================"
    Write-Host "SUCCESS: Watchdog task created!"
    Write-Host "================================================================================"
    Write-Host ""
    Write-Host "The Super Trader Engine Watchdog will now:"
    Write-Host "  - Start automatically when Windows boots"
    Write-Host "  - Check engine health every 5 minutes"
    Write-Host "  - Send alerts via NTFY if engine goes down"
    Write-Host "  - Automatically restart the engine if needed"
    Write-Host ""
    Write-Host "Alert channel: https://ntfy.sh/trader-alerts"
    Write-Host ""
    Write-Host "You can verify the task in:"
    Write-Host "  Task Scheduler > Task Scheduler Library > SuperTraderEngineWatchdog"
    Write-Host ""
    Write-Host "Or manually trigger it with:"
    Write-Host "  schtasks /run /tn SuperTraderEngineWatchdog"
    Write-Host ""

    # Verify task was created
    $verifyTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($verifyTask) {
        Write-Host "Task Status: $($verifyTask.State)"
    }

} catch {
    Write-Host ""
    Write-Host "ERROR: Failed to create watchdog task"
    Write-Host "Error: $_"
    Write-Host ""
}

Read-Host "Press Enter to exit"
