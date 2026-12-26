# Author: 烁云辉霞
# The provider inherits the default unknown-method call, returning null without reading settings.
param([string]$Adb = 'D:\dev_tools\android-sdk\platform-tools\adb.exe')
$ErrorActionPreference = 'Stop'
$state = ((& $Adb get-state 2>&1) -join '').Trim()
if ($LASTEXITCODE -ne 0 -or $state -ne 'device') { throw 'ADB device unavailable' }
$result = (& $Adb shell su -c 'content call --uri content://com.xiaomi.micloudsdk.provider.MiCloudSettingsProvider --method __syhx_resource_probe__' 2>&1) -join "`n"
if ($LASTEXITCODE -ne 0 -or $result.Trim() -notmatch '^Result:\s*null$') {
    throw 'FAIL: MiCloud SDK provider could not start; inspect targeted crash/resource diagnostics'
}
$providerPid = ((& $Adb shell pidof com.xiaomi.micloud.sdk) -join '').Trim()
if (!$providerPid) { throw 'FAIL: MiCloud SDK process exited after provider startup' }
Start-Sleep -Seconds 3
$afterPid = ((& $Adb shell pidof com.xiaomi.micloud.sdk) -join '').Trim()
if ($afterPid -ne $providerPid) { throw 'FAIL: MiCloud SDK provider process exited or restarted' }
Write-Output 'PASS: original MiCloud SDK provider default call completed and process remained stable'
Write-Output 'This does not verify account authorization, card issuance, or NFC transactions.'
