# Author: 烁云辉霞
param(
    [string]$BuildTools = 'D:\dev_tools\android-sdk\build-tools\34.0.0',
    [string]$AndroidJar = 'D:\dev_tools\android-sdk\platforms\android-34\android.jar',
    [string]$ProjectDirectory = $PSScriptRoot,
    [string]$OutputName = 'account-framework-compat.apk'
)
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath($ProjectDirectory)
$root = Split-Path (Split-Path $project -Parent) -Parent
$api = Join-Path $root 'hook\tsm-shared-uid-compat\app\libs\xposed-api-82.jar'
$framework = Join-Path $root 'extracted\system_ext_a\framework\miui-framework.jar'
$cloudSdk = Join-Path $root 'baseline\com.xiaomi.micloud.sdk\RtMiCloudSDK.apk'
$build = Join-Path $project 'build'
$classes = Join-Path $build 'classes'
$dex = Join-Path $build 'dex'
$unsigned = Join-Path $build 'unsigned.apk'
$aligned = Join-Path $build 'aligned.apk'
$signed = Join-Path $project $OutputName
foreach ($directory in @($classes, $dex)) {
    $absolute = [IO.Path]::GetFullPath($directory)
    $buildPrefix = [IO.Path]::GetFullPath($build) + [IO.Path]::DirectorySeparatorChar
    if (!$absolute.StartsWith($buildPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw 'Build cleanup target outside module build directory'
    }
    if (Test-Path -LiteralPath $absolute) { Remove-Item -LiteralPath $absolute -Recurse -Force }
}
New-Item -ItemType Directory -Force -Path $classes,$dex | Out-Null
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Build command failed: $LASTEXITCODE" } }
$sources = @(Get-ChildItem (Join-Path $project 'src') -Recurse -Filter '*.java' | ForEach-Object FullName)
$sources += @(Get-ChildItem (Join-Path $root 'hook\common\src') -Recurse -Filter '*.java' | ForEach-Object FullName)
& javac -encoding UTF-8 --release 8 -classpath "$AndroidJar;$api" -d $classes @sources
Check-Exit
$compiled = @(Get-ChildItem $classes -Recurse -Filter '*.class' | ForEach-Object FullName)
& "$BuildTools\d8.bat" --min-api 29 --lib $AndroidJar --classpath $api --output $dex @compiled
Check-Exit
& "$BuildTools\aapt.exe" package -f -M "$project\AndroidManifest.xml" -S "$project\res" -A "$project\assets" -I $AndroidJar -F $unsigned
Check-Exit
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.IO.Compression
$apk = [IO.Compression.ZipFile]::Open($unsigned, [IO.Compression.ZipArchiveMode]::Update)
$rom = [IO.Compression.ZipFile]::OpenRead($framework)
$sdk = [IO.Compression.ZipFile]::OpenRead($cloudSdk)
try {
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($apk, "$dex\classes.dex", 'classes.dex') | Out-Null
    $entry = $rom.GetEntry('classes.dex')
    if ($null -eq $entry) { throw 'Original framework has no classes.dex' }
    $patchedFramework = Join-Path $build 'framework-compat.dex'
    & python (Join-Path $root 'tools\patch_framework_hex.py') $framework $patchedFramework
    Check-Exit
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($apk, $patchedFramework, 'classes2.dex') | Out-Null
    $sdkDex = $sdk.GetEntry('classes.dex')
    if ($null -eq $sdkDex) { throw 'Original MiCloud SDK has no classes.dex' }
    $inputStream = $sdkDex.Open()
    $outputStream = $apk.CreateEntry('classes3.dex').Open()
    try { $inputStream.CopyTo($outputStream) } finally { $inputStream.Dispose(); $outputStream.Dispose() }
} finally { $sdk.Dispose(); $rom.Dispose(); $apk.Dispose() }
& "$BuildTools\zipalign.exe" -f 4 $unsigned $aligned
Check-Exit
$key = Join-Path $project 'local-build.p12'
if (!(Test-Path -LiteralPath $key)) {
    & keytool -genkeypair -keystore $key -storetype PKCS12 -storepass local-build-only -alias syhx -keyalg RSA -keysize 2048 -validity 3650 -dname 'CN=烁云辉霞'
    Check-Exit
}
& "$BuildTools\apksigner.bat" sign --ks $key --ks-key-alias syhx --ks-pass pass:local-build-only --out $signed $aligned
Check-Exit
& "$BuildTools\apksigner.bat" verify --verbose $signed
Check-Exit
Write-Output $signed
