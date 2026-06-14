# Build the MarkItDown Windows app and a one-click installer.
# Output: gui\dist\MarkItDown\MarkItDown.exe,
#         gui\dist\MarkItDown-Setup-<version>.exe (installer),
#         gui\dist\MarkItDown-<version>-windows-portable.zip (portable)
#
# Usage (PowerShell):  .\gui\build_windows.ps1
#
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Definition   # gui\
$Repo = Split-Path -Parent $Here
$Extras = "pptx,docx,xlsx,xls,pdf,outlook,audio-transcription,youtube-transcription"
Set-Location $Here

Write-Host "==> 1/6  Creo l'ambiente virtuale"
if (Test-Path build\venv) { Remove-Item -Recurse -Force build\venv }
python -m venv build\venv
& build\venv\Scripts\python.exe -m pip install --upgrade pip wheel | Out-Null

$py = "build\venv\Scripts\python.exe"

Write-Host "==> 2/6  Installo MarkItDown (set offline) e gli strumenti di build"
& $py -m pip install "$Repo\packages\markitdown[$Extras]"
& $py -m pip install -r requirements.txt

Write-Host "==> 3/6  Genero le icone"
& $py packaging\make_icons.py

Write-Host "==> 4/6  Compilo l'app con PyInstaller"
if (Test-Path dist\MarkItDown) { Remove-Item -Recurse -Force dist\MarkItDown }
& $py -m PyInstaller --noconfirm --clean --workpath build\pyi --distpath dist packaging\markitdown_gui.spec

$Version = (& $py -c "import markitdown; print(markitdown.__version__)").Trim()

Write-Host "==> 5/6  Creo l'installer con Inno Setup"
$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($iscc) {
    & $iscc "/DMyAppVersion=$Version" packaging\installer_windows.iss
} else {
    Write-Warning "Inno Setup non trovato. Installa da https://jrsoftware.org/isdl.php"
    Write-Warning "Salto la creazione dell'installer (creo comunque lo ZIP portatile)."
}

Write-Host "==> 6/6  Creo lo ZIP portatile"
$zip = "dist\MarkItDown-$Version-windows-portable.zip"
if (Test-Path $zip) { Remove-Item -Force $zip }
Compress-Archive -Path dist\MarkItDown\* -DestinationPath $zip

Write-Host ""
Write-Host "OK! File pronti in gui\dist :"
Write-Host "   MarkItDown-Setup-$Version.exe          <-- invia questo file (installer)"
Write-Host "   MarkItDown-$Version-windows-portable.zip  (alternativa portatile)"
