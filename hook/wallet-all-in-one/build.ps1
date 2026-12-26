# Author: 烁云辉霞
$ErrorActionPreference = 'Stop'
& python (Join-Path $PSScriptRoot '..\..\tools\prepare_combined_hook.py')
if ($LASTEXITCODE -ne 0) { throw 'Combined source preparation failed' }
& (Join-Path $PSScriptRoot '..\account-framework-compat\build.ps1') -ProjectDirectory $PSScriptRoot -OutputName 'wallet-compat.apk'
