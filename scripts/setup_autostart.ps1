# Super Trader Engine - Windows Task Scheduler Setup
# Run as Administrator

$TaskName = "SuperTraderEngine"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BatchFile = Join-Path $ProjectDir "start_engine.bat"

Write-Host ""
Write-Host "================================================================================"
Write-Host "Setting up Super Trader Engine for Windows Auto-Start"
Write-Host "================================================================================"
Write-Host ""

# Check admin privileges
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator")

if (-not $isAdmin) {
    Write-Host "ERROR: This script must be run as Administrator"
    Write-Host ""
    Write-Host "Please do one of the following:"
    Write-Host "1. Right-click this file and select 'Run with PowerShell' as Administrator"
    Write-Host "2. Run from PowerShell as Admin: Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process; & 'setup_autostart.ps1'"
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
Write-Host "Removing existing task (if any)..."
$existingTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existingTask) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "  Existing task removed"
}

Write-Host ""
Write-Host "Creating new Windows Task..."

# Create trigger (at startup)
$trigger = New-ScheduledTaskTrigger -AtStartup

# Create action (run batch file)
$action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$BatchFile`""

# Create settings (allow task to run on demand, don't stop if running long)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RunOnlyIfNetworkAvailable:$false

# Create principal (run as SYSTEM)
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest

# Register the task
try {
    $task = Register-ScheduledTask -TaskName $TaskName `
        -Trigger $trigger `
        -Action $action `
        -Settings $settings `
        -Principal $principal `
        -Description "Super Trader Engine - Auto-start with Windows" `
        -Force

    Write-Host ""
    Write-Host "================================================================================"
    Write-Host "SUCCESS: Task created!"
    Write-Host "================================================================================"
    Write-Host ""
    Write-Host "The Super Trader Engine will now:"
    Write-Host "  - Start automatically when Windows boots"
    Write-Host "  - Run with auto-restart on crash"
    Write-Host "  - Log all activity to engine_start.log"
    Write-Host ""
    Write-Host "You can verify the task in:"
    Write-Host "  Task Scheduler > Task Scheduler Library > SuperTraderEngine"
    Write-Host ""
    Write-Host "Or manually trigger it with:"
    Write-Host "  schtasks /run /tn SuperTraderEngine"
    Write-Host ""

    # Verify task was created
    $verifyTask = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($verifyTask) {
        Write-Host "Task Status: $($verifyTask.State)"
    }

} catch {
    Write-Host ""
    Write-Host "ERROR: Failed to create task"
    Write-Host "Error: $_"
    Write-Host ""
}

Read-Host "Press Enter to exit"
