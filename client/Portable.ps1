Set-Location $PSScriptRoot
$python = ".\.runtime\Scripts\python.exe"
& $python -m unittest
if ($LASTEXITCODE) { throw "Tests failed" }
& $python -m PyInstaller --noconfirm --log-level WARN --distpath release201 --onedir --windowed --name "PC Guardian" --icon guardian.ico --version-file version.txt --add-data "config.json;." --add-data "guardian.ico;." --hidden-import pystray._win32 --add-data "stitch;stitch" --add-binary ".runtime/Lib/site-packages/webview/lib/Microsoft.Web.WebView2.*.dll;webview/lib" --add-binary ".runtime/Lib/site-packages/webview/lib/runtimes/win-x64/native/WebView2Loader.dll;webview/lib/runtimes/win-x64/native" --collect-all pythonnet --collect-all clr_loader --collect-data customtkinter main.py
if ($LASTEXITCODE) { throw "Build failed" }

Copy-Item 'release201\PC Guardian\PC Guardian.exe' 'release201\PC Guardian\Yonetici.exe' -Force
