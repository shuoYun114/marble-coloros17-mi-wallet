# Author: 烁云辉霞
# Exercises the real app startup; success does not assert login or card support.
$ErrorActionPreference = 'Stop'
$stamp = ((& adb shell "date '+%m-%d %H:%M:%S.000'") -join '').Trim()
if ($LASTEXITCODE -ne 0) { throw 'ADB device unavailable' }
& adb shell am force-stop com.xiaomi.account | Out-Null
$launch = & adb shell am start -W -n com.xiaomi.account/.ui.AccountSettingsActivity
if ($LASTEXITCODE -ne 0 -or !($launch -match '^Status: ok$')) { throw 'Account activity launch failed' }
Start-Sleep -Seconds 3
$foreground = @()
for ($attempt = 0; $attempt -lt 7; $attempt++) {
    $activities = & adb shell dumpsys activity activities
    $foreground = @($activities | Select-String 'topResumedActivity=|mResumedActivity=')
    if (($foreground -join "`n") -match 'com\.xiaomi\.account/') { break }
    Start-Sleep -Seconds 1
}
$crashes = (& adb shell "logcat -b crash -d -T '$stamp'") -join "`n"
$appPid = ((& adb shell pidof com.xiaomi.account) -join '').Trim()
if ($crashes -match 'Process: com\.xiaomi\.account,') {
    $crashes -split "`n" | Select-String 'Process: com\.xiaomi\.account,|java\.lang\.|Caused by:|at com\.xiaomi\.account\.' | ForEach-Object { $_.Line }
    throw 'FAIL: Xiaomi Account crashed during startup'
}
if (!$appPid) { throw 'FAIL: Xiaomi Account process exited during startup' }
if (!(($foreground -join "`n") -match 'com\.xiaomi\.account/')) {
    $foreground | ForEach-Object { $_.Line.Trim() }
    throw 'FAIL: Xiaomi Account is not the resumed activity'
}
$foreground | ForEach-Object { $_.Line.Trim() }
Write-Output 'PASS: Xiaomi Account cold start, foreground activity, and no new account crash'
