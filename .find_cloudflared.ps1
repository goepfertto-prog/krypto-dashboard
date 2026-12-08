$paths = @(
  'C:\Program Files\cloudflared\cloudflared.exe',
  'C:\Program Files (x86)\cloudflared\cloudflared.exe',
  "$env:LOCALAPPDATA\Microsoft\WinGet\Links\cloudflared.exe",
  "$env:ProgramFiles\cloudflared\cloudflared.exe"
)
foreach ($p in $paths) {
  if (Test-Path $p) { Write-Output "FOUND: $p" }
}
$cmd = Get-Command cloudflared -ErrorAction SilentlyContinue
if ($cmd) { Write-Output "ONPATH: $($cmd.Source)" } else { Write-Output "NOT_ON_PATH" }
$win = Get-ChildItem -Path "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Directory -Filter '*cloudflared*' -ErrorAction SilentlyContinue
foreach ($d in $win) {
  Get-ChildItem -Path $d.FullName -Recurse -Filter 'cloudflared.exe' -ErrorAction SilentlyContinue | ForEach-Object { Write-Output "WINGET: $($_.FullName)" }
}
