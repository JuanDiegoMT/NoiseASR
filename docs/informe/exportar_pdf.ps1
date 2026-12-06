# Exporta una presentación de PowerPoint (póster o diapositivas) a PDF con calidad de impresión.
# Uso, desde la raíz del repositorio:
#   powershell -NoProfile -ExecutionPolicy Bypass -File docs\informe\exportar_pdf.ps1 -Archivo docs\Poster_NoiseASR_A1.pptx
# PowerPoint baja las imágenes a 200 ppp incluso con calidad de impresión; generar_poster.py --pdf
# vuelve a poner después las imágenes originales de 300 ppp.
param(
    [Parameter(Mandatory = $true)][string]$Archivo,
    [string]$Salida
)
$ErrorActionPreference = 'Stop'
$ruta = (Resolve-Path $Archivo).Path
if (-not $Salida) { $Salida = [IO.Path]::ChangeExtension($ruta, '.pdf') }
$Salida = [IO.Path]::GetFullPath($Salida)

# Enlace temprano con los ensamblados de interoperabilidad de Office: la llamada tardía desde
# PowerShell o VBScript a ExportAsFixedFormat falla con DISP_E_TYPEMISMATCH.
$pia = [Reflection.Assembly]::LoadWithPartialName('Microsoft.Office.Interop.PowerPoint')
$office = [Reflection.Assembly]::LoadWithPartialName('office')
if ($pia -and $office) {
    $codigo = @'
using PP = Microsoft.Office.Interop.PowerPoint;
public static class ExportadorPdf {
    public static void Imprimir(object presentacion, string ruta) {
        PP.Presentation p = (PP.Presentation)presentacion;
        p.ExportAsFixedFormat(ruta, PP.PpFixedFormatType.ppFixedFormatTypePDF,
                              PP.PpFixedFormatIntent.ppFixedFormatIntentPrint);
    }
}
'@
    Add-Type -TypeDefinition $codigo -ReferencedAssemblies $pia.Location, $office.Location
}

$pp = New-Object -ComObject PowerPoint.Application
try {
    # Open(FileName, ReadOnly, Untitled, WithWindow): solo lectura y sin ventana.
    $pres = $pp.Presentations.Open($ruta, -1, 0, 0)
    try {
        if ($pia -and $office) {
            [ExportadorPdf]::Imprimir($pres, $Salida)
            Write-Output "Exportado con calidad de impresion"
        }
        else {
            $pres.SaveAs($Salida, 32)  # ppSaveAsPDF
            Write-Output "Sin ensamblados de interoperabilidad: exportado con SaveAs"
        }
    }
    finally {
        $pres.Close()
    }
}
finally {
    $pp.Quit()
    [void][Runtime.InteropServices.Marshal]::ReleaseComObject($pp)
}
Write-Output "PDF: $Salida"
