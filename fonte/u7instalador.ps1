# Gera C:\Games\Ultima\Instalar_Exult_PtBr.exe: instalador com a traducao embutida (instalador\Instalador.cs).
# Dentro do .exe vai pacote.zip com:
#   exult\      o Exult PtBr completo (C:\Games\Ultima\Exult_PtBr, montado pelo u7exultptbr.mjs)
#   patch_bg\   traducao do Black Gate + Forge of Virtue (patch\ desta pasta)
#   patch_si\   traducao do Serpent Isle + The Silver Seed (patch\ da pasta do Serpent Isle)
# Antes: compile o Exult no ramo ptbr (exult_src\compilar.sh) e rode node u7exultptbr.mjs.
# Uso: powershell -ExecutionPolicy Bypass -File u7instalador.ps1
$ErrorActionPreference = 'Stop'
$aqui  = Split-Path -Parent $MyInvocation.MyCommand.Path
$bg    = Split-Path -Parent $aqui
$si    = 'C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND'
$ptbr  = 'C:\Games\Ultima\Exult_PtBr'
$saida = 'C:\Games\Ultima\Instalar_Exult_PtBr.exe'
$tmp   = Join-Path $env:TEMP 'u7instalador'
$csc   = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'

$arqBG = 'usecode','fonts.vga','textmsg.txt','mainshp.flx','endshape.flx','gumps.vga','pointers.shp','endgame.dat'
$arqSI = 'usecode','fonts.vga','text.flx','mainshp.flx','gumps.vga','pointers.shp','intro.dat'
if (-not (Test-Path (Join-Path $ptbr 'Exult_pt.exe'))) { throw "falta $ptbr\Exult_pt.exe: rode antes node u7exultptbr.mjs" }
# a dublagem arquivada nao entra
if (Test-Path (Join-Path $bg 'patch\introsnd.dat')) { Write-Warning 'patch\introsnd.dat existe no Black Gate e ficou de fora' }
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
foreach ($a in $arqBG) { Poe (Join-Path $bg "patch\$a") "patch_bg/$a" }
foreach ($a in $arqSI) { Poe (Join-Path $si "patch\$a") "patch_si/$a" }
$nExult = 0
Get-ChildItem $ptbr -Recurse -File | Where-Object { $_.Name -notmatch '\.bak' } | ForEach-Object {
  $rel = $_.FullName.Substring($ptbr.Length + 1).Replace('\', '/')
  Poe $_.FullName "exult/$rel"; $nExult++
}
$zip.Dispose(); $fs.Dispose()
"pacote: $($arqBG.Count) arquivos do Black Gate, $($arqSI.Count) do Serpent Isle, $nExult do Exult PtBr"

# imagem grande da ankh para a coluna da janela: o quadro de 256 px do .ico ja e um PNG; tira os bytes dele
$icoArq = Join-Path $ptbr 'Exult_pt.ico'
$ico = [System.IO.File]::ReadAllBytes($icoArq)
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
  <assemblyIdentity version="2.1.0.0" name="ExultPtBr.Instalador"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v2">
    <security><requestedPrivileges xmlns="urn:schemas-microsoft-com:asm.v3">
      <requestedExecutionLevel level="requireAdministrator" uiAccess="false"/>
    </requestedPrivileges></security>
  </trustInfo>
</assembly>
'@)
$comum = @('/nologo', '/codepage:65001', '/target:winexe', '/optimize+', "/win32icon:$icoArq", "/win32manifest:$manifesto",
  "/resource:$(Join-Path $tmp 'icone.png'),icone.png",
  '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll')
# 1. Desinstalar.exe: o mesmo codigo, so com a parte de desinstalar, sem o pacote
$desinst = Join-Path $tmp 'desinstalar.exe'
& $csc @comum /define:DESINSTALADOR "/out:$desinst" (Join-Path $aqui 'instalador\Instalador.cs')
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o desinstalador' }
# 2. instalador, com o pacote e o desinstalador dentro
& $csc @comum "/out:$saida" "/resource:$zipArq,pacote.zip" "/resource:$desinst,desinstalar.exe" (Join-Path $aqui 'instalador\Instalador.cs')
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o instalador' }
Remove-Item $tmp -Recurse -Force
"instalador gerado: $saida ({0:N0} bytes)" -f (Get-Item $saida).Length
