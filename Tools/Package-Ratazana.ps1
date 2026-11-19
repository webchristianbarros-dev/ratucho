<#
  RATAZANA — gera o executável do jogo para testar fora do editor.
  Uso:  powershell -ExecutionPolicy Bypass -File Tools\Package-Ratazana.ps1
  Saída: Packaged\Windows\Ratazana.exe  (+ atalho "RATAZANA" na Área de Trabalho)
  Reexecutar depois de mudanças: só recompila/recozinha o que mudou (-iterate).
#>
param([string]$Config = "Development")
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$uat = "C:\Users\Chris\Epic Games\UE_5.8\Engine\Build\BatchFiles\RunUAT.bat"
$out = Join-Path $root "Packaged"
& $uat BuildCookRun "-project=$root\Ratucho.uproject" -noP4 -platform=Win64 "-clientconfig=$Config" -build -cook -iterate -stage -pak -iostore -archive "-archivedirectory=$out" -prereqs -utf8output -nocompileeditor
if ($LASTEXITCODE -ne 0) { throw "BuildCookRun falhou ($LASTEXITCODE)" }
$win = Join-Path $out "Windows"
# o lançador leva o nome do jogo (o caminho interno continua Ratucho/Binaries, o lançador acha sozinho)
if (Test-Path "$win\Ratucho.exe") { Copy-Item "$win\Ratucho.exe" "$win\Ratazana.exe" -Force; Remove-Item "$win\Ratucho.exe" -Force }
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "RATAZANA.lnk"))
$lnk.TargetPath = "$win\Ratazana.exe"; $lnk.WorkingDirectory = $win; $lnk.IconLocation = "$root\Build\Windows\Application.ico"; $lnk.Save()
Write-Output "PRONTO: $win\Ratazana.exe"
