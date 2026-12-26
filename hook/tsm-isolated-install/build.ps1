# Author: 烁云辉霞
$ErrorActionPreference = 'Stop'
$sourceBuild = Join-Path $PSScriptRoot '..\account-framework-compat\build.ps1'
# Reuse the local toolchain recipe with this module's root and output name.
& $sourceBuild -ProjectDirectory $PSScriptRoot -OutputName 'tsm-isolated-install.apk'
