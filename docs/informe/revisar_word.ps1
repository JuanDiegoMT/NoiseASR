param(
    [string]$Documento = (Join-Path $PSScriptRoot '..\Preinforme_Proyecto_Final_NoiseASR.docx'),
    [switch]$Pdf
)
# Actualiza los campos SEQ y el índice del preinforme en Word y, con -Pdf,
# exporta un PDF de revisión junto al documento. Requiere Word de escritorio.
$ErrorActionPreference = 'Stop'
$ruta = (Resolve-Path -LiteralPath $Documento).Path
$word = New-Object -ComObject Word.Application
$word.Visible = $false
$word.DisplayAlerts = 0
try {
    $doc = $word.Documents.Open($ruta, $false, $false, $false)
    try {
        $doc.ActiveWindow.View.Type = 3 # vista de impresión
        foreach ($campo in $doc.Fields) {
            if ($campo.Code.Text.TrimStart() -match '^SEQ\s') { [void]$campo.Update() }
        }
        foreach ($indice in $doc.TablesOfContents) { $indice.Update() }
        foreach ($id in @(-20, -21)) { # estilos TDC 1 y 2
            $estilo = $doc.Styles.Item($id)
            $estilo.Font.Name = 'Arial'
            $estilo.Font.Size = 12
            $estilo.ParagraphFormat.SpaceAfter = 4
        }
        $doc.Repaginate()
        foreach ($indice in $doc.TablesOfContents) { $indice.UpdatePageNumbers() }
        $doc.Save()
        if ($Pdf) {
            $salida = [System.IO.Path]::ChangeExtension($ruta, '.pdf')
            $doc.ExportAsFixedFormat($salida, 17)
        }
        [PSCustomObject]@{
            paginas = $doc.ComputeStatistics(2)
            ecuaciones = $doc.OMaths.Count
            figuras = $doc.InlineShapes.Count
            tablas = $doc.Tables.Count
        } | ConvertTo-Json -Compress
    } finally { $doc.Close(0) }
} finally { $word.Quit() }
