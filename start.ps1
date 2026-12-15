# NitoMatch (Windows): the normal entry point. Starts the built web app on 0.0.0.0:8000,
# allows the iPhone through the firewall, and shows the address to open on the phone.
# For the Vite development server with hot reload, use start-dev.ps1 instead.
$lan = Join-Path $PSScriptRoot 'start-lan.ps1'
& $lan @args
exit $LASTEXITCODE
