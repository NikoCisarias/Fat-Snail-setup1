# Crea un acceso directo con el ícono del caracol que abre el launcher (sin ventana negra de consola).
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pyw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $pyw) {
    Write-Host "No encontré Python. Instalalo desde python.org tildando 'Add Python to PATH' y volvé a ejecutar esto."
    pause
    exit
}
$desk = [Environment]::GetFolderPath('Desktop')
$s = (New-Object -ComObject WScript.Shell).CreateShortcut("$desk\Fat Snail Launcher.lnk")
$s.TargetPath = $pyw
$s.Arguments = "`"$dir\launcher.py`""
$s.WorkingDirectory = $dir
$s.IconLocation = "$dir\assets\icon.ico"
$s.Save()
Write-Host "Listo: acceso directo creado en el escritorio."
pause
