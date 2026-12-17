# Analyse a video from the command line, without the web interface.
#
#   .\analyse.ps1                      asks for everything
#   .\analyse.ps1 C:\videos\match.mp4  asks for the rest
#   .\analyse.ps1 --help               every option
#
# Run .\setup.ps1 once before.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = "$root\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    Write-Host "NitoMatch is not installed yet: run .\setup.ps1 first." -ForegroundColor Red
    exit 1
}
# the engine is found through PYTHONPATH so that the paths you type stay relative to the
# folder you are in
$env:PYTHONPATH = "$root\backend"
& $py -m nitomatch.cli @args
exit $LASTEXITCODE
