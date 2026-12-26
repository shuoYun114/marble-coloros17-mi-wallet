# Author: 烁云辉霞
# Tests installation identity and UID isolation; it does not assert card support.
param([switch]$InstallOriginal)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$apk = Join-Path $root 'baseline\com.miui.tsmclient\MITSMClient.apk'
$expectedHash = 'b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2'
if ((Get-FileHash -LiteralPath $apk -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedHash) {
    throw 'Unexpected local TSM APK; installation was not attempted'
}
if ($InstallOriginal) {
    $installOutput = & adb install --no-incremental -r $apk 2>&1
    $installOutput | ForEach-Object { Write-Output "$_" }
    if ($LASTEXITCODE -ne 0) { throw 'FAIL: original TSM installation failed' }
}
$uidLine = ((& adb shell pm list packages -U com.miui.tsmclient) -join '').Trim()
if ($uidLine -notmatch '^package:com\.miui\.tsmclient uid:(\d+)$') { throw 'FAIL: missing installed TSM UID' }
$tsmUid = [int]$Matches[1]
if ($tsmUid -lt 10000) { throw "FAIL: TSM does not have an ordinary application UID ($tsmUid)" }
$nfc = ((& adb shell pm list packages -U com.android.nfc) -join "`n")
if ($nfc -notmatch '(?m)^package:com\.android\.nfc uid:1027\s*$') { throw 'FAIL: NFC package UID changed' }
$path = ((& adb shell pm path com.miui.tsmclient) -join '').Trim() -replace '^package:', ''
$remoteHash = ((& adb shell "sha256sum '$path'") -join '').Split(' ')[0]
if ($remoteHash -ne $expectedHash) { throw 'FAIL: installed TSM differs from the pinned original APK' }
Write-Output "PASS: original TSM installed with UID $tsmUid; NFC retains UID 1027; APK digest matches"
