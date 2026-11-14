# Gera C:\Games\Ultima\Exult_pt\Exult_pt.ico: o ankh prateado do icone do Exult (traducao\exult\ankh_exult_512.png,
# tirado dos recursos do Exult.exe) recolorido com as cores do Brasil, mantendo o brilho e a sombra originais:
# alca azul, braco amarelo, haste verde. Varios tamanhos num .ico (PNG dentro).
# Uso: powershell -ExecutionPolicy Bypass -File u7icone.ps1
Add-Type -AssemblyName System.Drawing
$aqui = Split-Path -Parent $MyInvocation.MyCommand.Path
$fonte = Join-Path $aqui 'exult\ankh_exult_512.png'
$saida = 'C:\Games\Ultima\Exult_pt\Exult_pt.ico'
$tamanhos = 256, 64, 48, 32, 16

Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System; using System.Drawing; using System.Drawing.Imaging; using System.Runtime.InteropServices;
public static class Recolorir {
  // faixas verticais (fracao da altura): ate y1 = alca, ate y2 = braco, resto = haste
  public static Bitmap Brasil(Bitmap src, double y1, double y2) {
    var b = new Bitmap(src.Width, src.Height, PixelFormat.Format32bppArgb);
    using (var g = Graphics.FromImage(b)) g.DrawImage(src, 0, 0, src.Width, src.Height);
    var r = new Rectangle(0, 0, b.Width, b.Height);
    var d = b.LockBits(r, ImageLockMode.ReadWrite, PixelFormat.Format32bppArgb);
    var px = new byte[d.Stride * b.Height]; Marshal.Copy(d.Scan0, px, 0, px.Length);
    int[] azul = {0, 39, 118}, amarelo = {255, 210, 0}, verde = {0, 156, 59};
    for (int y = 0; y < b.Height; y++) {
      double fy = (double)y / b.Height; int[] c = fy < y1 ? azul : fy < y2 ? amarelo : verde;
      for (int x = 0; x < b.Width; x++) {
        int i = y * d.Stride + x * 4; if (px[i + 3] == 0) continue;
        double lum = (0.114 * px[i] + 0.587 * px[i + 1] + 0.299 * px[i + 2]) / 255.0;
        // tom da cor com o brilho do metal: sombras escurecem, reflexos clareiam para o branco
        double k = 0.35 + 0.9 * lum, w = Math.Max(0, lum - 0.8) * 2.5;
        for (int ch = 0; ch < 3; ch++) {
          double v = c[2 - ch] * k; v = v + (255 - v) * w;
          px[i + ch] = (byte)Math.Max(0, Math.Min(255, v));
        }
      }
    }
    Marshal.Copy(px, 0, d.Scan0, px.Length); b.UnlockBits(d); return b;
  }
}
'@

$orig = [Drawing.Bitmap]::FromFile($fonte)
$cor = [Recolorir]::Brasil($orig, 0.40, 0.535)
$pngs = @()
foreach ($t in $tamanhos) {
  $bmp = New-Object Drawing.Bitmap $t, $t
  $g = [Drawing.Graphics]::FromImage($bmp); $g.InterpolationMode = 'HighQualityBicubic'; $g.PixelOffsetMode = 'HighQuality'
  $g.DrawImage($cor, 0, 0, $t, $t); $g.Dispose()
  $ms = New-Object IO.MemoryStream; $bmp.Save($ms, [Drawing.Imaging.ImageFormat]::Png); $pngs += ,($ms.ToArray()); $bmp.Dispose()
}
$fs = New-Object IO.MemoryStream; $w = New-Object IO.BinaryWriter $fs
$w.Write([UInt16]0); $w.Write([UInt16]1); $w.Write([UInt16]$tamanhos.Count)
$pos = 6 + 16 * $tamanhos.Count
for ($i = 0; $i -lt $tamanhos.Count; $i++) {
  $t = $tamanhos[$i]; $b = if ($t -ge 256) { 0 } else { $t }
  $w.Write([byte]$b); $w.Write([byte]$b); $w.Write([byte]0); $w.Write([byte]0)
  $w.Write([UInt16]1); $w.Write([UInt16]32); $w.Write([UInt32]$pngs[$i].Length); $w.Write([UInt32]$pos)
  $pos += $pngs[$i].Length
}
foreach ($p in $pngs) { $w.Write($p) }
[IO.File]::WriteAllBytes($saida, $fs.ToArray())
if ($args -contains '-previa') { [IO.File]::WriteAllBytes([IO.Path]::ChangeExtension($saida, '.png'), $pngs[0]) }
Write-Output "icone gerado: $saida"
