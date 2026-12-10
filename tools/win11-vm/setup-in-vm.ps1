# Runs inside the giskard-win11 VM (elevated). Writes a status report to C:\giskard-status.txt
$log = "C:\giskard-status.txt"
"== $(Get-Date)" | Out-File $log
cscript //nologo C:\Windows\System32\slmgr.vbs /ato 2>&1 | Out-File $log -Append
cscript //nologo C:\Windows\System32\slmgr.vbs /xpr 2>&1 | Out-File $log -Append
Get-WindowsCapability -Online -Name OpenSSH.Server* | Add-WindowsCapability -Online | Out-Null
Set-Service sshd -StartupType Automatic; Start-Service sshd
New-NetFirewallRule -Name sshd -DisplayName sshd -Protocol TCP -LocalPort 22 -Action Allow -ErrorAction SilentlyContinue | Out-Null
"sshd: $((Get-Service sshd).Status)" | Out-File $log -Append
Get-WindowsOptionalFeature -Online -FeatureName Containers-DisposableClientVM,Microsoft-Hyper-V | ForEach-Object { "$($_.FeatureName): $($_.State)" } | Out-File $log -Append
"wsb: $((Get-Command wsb -ErrorAction SilentlyContinue).Source)" | Out-File $log -Append
"DONE" | Out-File $log -Append
