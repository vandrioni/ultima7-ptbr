# Gera C:\Games\Ultima\Instalar_Exult_PtBr.exe: instalador com a traducao embutida (instalador\Instalador.cs).
# Dentro do .exe vao:
#   pacote.zip         patch\* (os mesmos arquivos do u7pacote.ps1), exult\Exult_pt.exe, exult\data\ex_pt.flx, exult\Exult_pt.ico
#   exult_sha256.txt   impressao digital do Exult.exe 1.12.1 original (o Exult_pt.exe so funciona sobre ele)
# Rode depois de recompilar tudo (ver "Como reconstruir" no traducao.md).
# Uso: powershell -ExecutionPolicy Bypass -File u7instalador.ps1
$ErrorActionPreference = 'Stop'
$aqui  = Split-Path -Parent $MyInvocation.MyCommand.Path
$jogo  = Split-Path -Parent $aqui
$saida = 'C:\Games\Ultima\Instalar_Exult_PtBr.exe'
$tmp   = Join-Path $env:TEMP 'u7instalador'
$csc   = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$exultOrig = 'C:\Program Files\Exult\Exult.exe'
$ptDir = 'C:\Games\Ultima\Exult_pt'

$arquivos = 'usecode','fonts.vga','textmsg.txt','mainshp.flx','endshape.flx','gumps.vga','pointers.shp','endgame.dat'
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Force $tmp | Out-Null

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zipArq = Join-Path $tmp 'pacote.zip'
$fs = [System.IO.File]::Create($zipArq)
$zip = New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create)
function Poe($origem, $nome) {
  if (-not (Test-Path $origem)) { throw "falta $origem" }
  [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $origem, $nome, [System.IO.Compression.CompressionLevel]::Optimal)
}
foreach ($a in $arquivos) { Poe (Join-Path $jogo "patch\$a") "patch/$a" }
Poe (Join-Path $ptDir 'Exult_pt.exe') 'exult/Exult_pt.exe'
Poe (Join-Path $ptDir 'data\ex_pt.flx') 'exult/data/ex_pt.flx'
Poe (Join-Path $ptDir 'Exult_pt.ico') 'exult/Exult_pt.ico'
# Exult 1.12.1 para a instalacao completa (sem o Exult.exe original, o desinstalador e os efeitos sonoros do Serpent Isle;
# o exult_si.flx vai junto: o Exult confere o checksum dele ao abrir)
$exultDir = Split-Path -Parent $exultOrig
$fora = 'Exult.exe','sqsfxsi.flx','jmsisfx.flx','readme_sqsfxsi.txt','readme_jmsisfx.txt'
$nBase = 0
Get-ChildItem $exultDir -Recurse -File | ForEach-Object {
  if ($fora -contains $_.Name -or $_.Name -like 'unins*') { return }
  $rel = $_.FullName.Substring($exultDir.Length + 1).Replace('\', '/')
  Poe $_.FullName "base/$rel"; $nBase++
}
# Musica digital e efeitos sonoros do Black Gate: sao componentes opcionais do instalador do Exult ("downloads").
# Se o Exult foi instalado sem eles, vem da copia guardada em Exult_pt.old.
$extras = 'C:\Games\Ultima\Exult_pt.old\data'
$opcionais = @('sqsfxbg.flx','readme_sqsfxbg.txt','jmsfx.flx','readme_jmsfx.txt','README_audiopack.txt')
$nExtra = 0
foreach ($o in $opcionais) {
  if (-not (Test-Path (Join-Path $exultDir "data\$o")) -and (Test-Path (Join-Path $extras $o))) { Poe (Join-Path $extras $o) "base/data/$o"; $nExtra++ }
}
if (-not (Test-Path (Join-Path $exultDir 'data\music')) -and (Test-Path (Join-Path $extras 'music'))) {
  Get-ChildItem (Join-Path $extras 'music') -File | ForEach-Object { Poe $_.FullName "base/data/music/$($_.Name)"; $nExtra++ }
}
if (-not (Test-Path (Join-Path $exultDir 'data\sqsfxbg.flx')) -and -not (Test-Path (Join-Path $extras 'sqsfxbg.flx'))) { Write-Warning 'sem os efeitos sonoros digitais (sqsfxbg.flx)' }
if ($nExtra) { "pacote: $nExtra arquivos de musica/efeitos vieram de $extras" }
# GPL: o Exult_pt.exe e o Exult modificado; vai junto o script que faz as alteracoes e os textos dele
Poe (Join-Path $aqui 'u7exe.mjs') 'exult/codigo_das_alteracoes/u7exe.mjs'
foreach ($t in 'opcoes_pt.txt','mensagens_pt.txt','frases_pt.txt','creditos_pt.txt') { Poe (Join-Path $aqui "exult\$t") "exult/codigo_das_alteracoes/exult/$t" }
$gpl = Join-Path $tmp 'LEIA-ME.txt'
[System.IO.File]::WriteAllText($gpl, @'
Exult_pt.exe e o Exult 1.12.1 (https://exult.info), software livre sob a licenca GNU GPL
versao 2 (veja COPYING.txt), com textos em portugues e correcoes feitas direto no executavel.

Codigo-fonte do Exult 1.12.1: https://github.com/exult/exult (tag v1.12.1).
As alteracoes sao feitas pelo script u7exe.mjs (Node.js), incluido aqui junto com os textos
que ele usa: ele parte do Exult.exe 1.12.1 original e grava o Exult_pt.exe e o data\ex_pt.flx.

Traducao: Vinoni
'@, (New-Object System.Text.UTF8Encoding($false)))
Poe $gpl 'exult/codigo_das_alteracoes/LEIA-ME.txt'
$zip.Dispose(); $fs.Dispose()
"pacote: $nBase arquivos do Exult base"

$hash = (Get-FileHash $exultOrig -Algorithm SHA256).Hash.ToLower()
[System.IO.File]::WriteAllText((Join-Path $tmp 'exult_sha256.txt'), $hash)

# imagem grande da ankh para a coluna da janela: o quadro de 256 px do .ico ja e um PNG; tira os bytes dele
$ico = [System.IO.File]::ReadAllBytes((Join-Path $ptDir 'Exult_pt.ico'))
$png = $null
for ($k = 0; $k -lt [BitConverter]::ToUInt16($ico, 4); $k++) {
  $d = 6 + 16 * $k
  if ($ico[$d] -eq 0) { $png = $ico[([BitConverter]::ToUInt32($ico, $d + 12))..([BitConverter]::ToUInt32($ico, $d + 12) + [BitConverter]::ToUInt32($ico, $d + 8) - 1)] }
}
if (-not $png -or $png[1] -ne 0x50) { throw 'quadro de 256 px (PNG) nao achado no Exult_pt.ico' }
[System.IO.File]::WriteAllBytes((Join-Path $tmp 'icone.png'), [byte[]]$png)

# manifesto: instalador e desinstalador pedem administrador (Program Files, menu Iniciar de todos, registro)
$manifesto = Join-Path $tmp 'admin.manifest'
[System.IO.File]::WriteAllText($manifesto, @'
<?xml version="1.0" encoding="utf-8"?>
<assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1">
  <assemblyIdentity version="1.0.0.0" name="ExultPtBr.Instalador"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v2">
    <security><requestedPrivileges xmlns="urn:schemas-microsoft-com:asm.v3">
      <requestedExecutionLevel level="requireAdministrator" uiAccess="false"/>
    </requestedPrivileges></security>
  </trustInfo>
</assembly>
'@)
$comum = @('/nologo', '/codepage:65001', '/target:winexe', '/optimize+', "/win32icon:$(Join-Path $ptDir 'Exult_pt.ico')", "/win32manifest:$manifesto",
  "/resource:$(Join-Path $tmp 'icone.png'),icone.png",
  '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll')
# 1. Desinstalar.exe: o mesmo codigo, so com a parte de desinstalar, sem o pacote
$desinst = Join-Path $tmp 'desinstalar.exe'
& $csc @comum /define:DESINSTALADOR "/out:$desinst" (Join-Path $aqui 'instalador\Instalador.cs')
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o desinstalador' }
# 2. instalador, com o pacote e o desinstalador dentro
& $csc @comum "/out:$saida" "/resource:$zipArq,pacote.zip" "/resource:$(Join-Path $tmp 'exult_sha256.txt'),exult_sha256.txt" `
  "/resource:$desinst,desinstalar.exe" (Join-Path $aqui 'instalador\Instalador.cs')
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o instalador' }
Remove-Item $tmp -Recurse -Force
"instalador gerado: $saida ({0:N0} bytes)" -f (Get-Item $saida).Length
