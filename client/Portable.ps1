Set-Location $PSScriptRoot
$python = ".\.runtime\Scripts\python.exe"
& $python -m unittest
if ($LASTEXITCODE) { throw "Tests failed" }
& $python -m PyInstaller --noconfirm --log-level WARN --distpath release180 --onedir --windowed --name "PC Guardian" --icon guardian.ico --version-file version.txt --add-data "config.json;." --add-data "guardian.ico;." --hidden-import pystray._win32 --collect-data customtkinter main.py
if ($LASTEXITCODE) { throw "Build failed" }

Copy-Item 'release180\PC Guardian\PC Guardian.exe' 'release180\PC Guardian\Yonetici.exe' -Force
