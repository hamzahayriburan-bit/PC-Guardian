$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Push-Location src-tauri
try {
    cargo test --release --locked
    if ($LASTEXITCODE) { throw "Tests failed" }
    cargo build --release --locked
    if ($LASTEXITCODE) { throw "Build failed" }
} finally { Pop-Location }
$version = (Get-Content src-tauri/config.json -Raw | ConvertFrom-Json).version
if ((Get-Item src-tauri/target/release/guardian.exe).VersionInfo.ProductVersion -ne $version) { throw "EXE and config versions differ" }
$folder = Join-Path $PSScriptRoot "dist/PC Guardian"
New-Item -ItemType Directory -Force "$folder/_internal" | Out-Null
Copy-Item src-tauri/config.json "$folder/_internal/config.json"
Copy-Item src-tauri/target/release/WebView2Loader.dll $folder
Copy-Item KURULUM.txt $folder
foreach ($name in "Yonetici.exe","PC Guardian.exe") {
    Copy-Item src-tauri/target/release/guardian.exe "$folder/$name"
    $process = Start-Process -FilePath "$folder/$name" -WindowStyle Hidden -ArgumentList "--self-test" -PassThru
    if (!$process.WaitForExit(30000) -or $process.ExitCode -ne 0) { throw "$name startup test failed" }
}
Compress-Archive -LiteralPath $folder -DestinationPath "PCGuardian-$version.zip" -Force
