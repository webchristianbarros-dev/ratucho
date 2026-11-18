# Ratucho — pipeline completo de conteúdo (feche o editor deste projeto antes).
#   1) compila o C++   2) importa texturas/FBX   3) materiais   4) regera L_Cozinha
param([switch]$SkipCode, [switch]$SkipFbx)
$ErrorActionPreference = "Continue"
$ue   = "C:\Users\Chris\Epic Games\UE_5.8"
$proj = "C:\Users\Chris\Documents\GitHub\ratucho\Ratucho.uproject"
$cmd  = "$ue\Engine\Binaries\Win64\UnrealEditor-Cmd.exe"
$tools = Split-Path $MyInvocation.MyCommand.Path
function Run-Py($script, $marker) {
  $out = & $cmd $proj -run=pythonscript -script="$tools\$script" -unattended -nop4 -nosplash -stdout -FullStdOutLogOutput 2>&1
  $ok = $out | Select-String $marker
  $err = $out | Select-String 'LogPython: Error'
  if ($ok) { "OK   $script" } else { "FALHA $script"; $err | Select -First 8 | % { "     $_" } }
}
if (-not $SkipCode) {
  $b = & "$ue\Engine\Build\BatchFiles\Build.bat" RatuchoEditor Win64 Development "-Project=$proj" -WaitMutex -NoHotReloadFromIDE 2>&1
  $b | Select-String 'error|Result:' | Select -First 15 | % { "     $_" }
}
if ($SkipFbx) { $env:RATUCHO_IMPORT_ONLY = "__none__" } else { $env:RATUCHO_IMPORT_ONLY = "" }
Run-Py "import_art.py" "RATUCHO_IMPORT_DONE"
$env:RATUCHO_IMPORT_ONLY = ""
Run-Py "setup_materials.py" "RATUCHO_MAT_DONE"
$env:RATUCHO_REBUILD = "1"
Run-Py "build_levels.py" "RATUCHO_BUILD_DONE"
