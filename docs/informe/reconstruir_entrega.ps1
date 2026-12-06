# Rehace las piezas de la entrega desde los datos medidos: figuras y trazabilidad, informe (Word y
# PDF), póster V2 (PPTX y PDF) y diapositivas (PPTX y PDF). Úselo después de una corrida nueva.
# Uso, desde la raíz del repositorio en PowerShell:
#   powershell -NoProfile -ExecutionPolicy Bypass -File docs\informe\reconstruir_entrega.ps1
param(
    [string]$Datos = '\\wsl.localhost\Ubuntu-24.04\home\asus_rog\NoiseASR\data',
    [string]$CommitDatos = '76beb6d',
    [string]$Python = 'C:\Python314\python.exe'
)
$ErrorActionPreference = 'Stop'
function Paso($nombre, [scriptblock]$accion) {
    Write-Output "== $nombre"
    & $accion
    if ($LASTEXITCODE -ne 0) { throw "Falló: $nombre (código $LASTEXITCODE)" }
}
Paso 'figuras y trazabilidad' { & $Python docs/informe/generar_figuras_preinforme.py --datos $Datos --commit-datos $CommitDatos }
Paso 'informe Word' { & $Python docs/informe/generar_preinforme.py --sobrescribir }
Paso 'informe PDF' { powershell -NoProfile -ExecutionPolicy Bypass -File docs\informe\revisar_word.ps1 -Pdf }
Paso 'póster V2' { & $Python docs/informe/generar_poster_v2.py --pdf }
Paso 'diapositivas' { & $Python docs/informe/generar_diapositivas.py --pdf }
Write-Output 'Listo: informe, póster V2 y diapositivas rehechos.'
