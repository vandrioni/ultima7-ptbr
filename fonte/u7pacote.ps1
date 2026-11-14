# Monta o pacote da traducao para instalar em outra copia do jogo.
# Gera C:\Games\Ultima\Ultima7_PTBR.zip com:
#   patch\           arquivos que o Exult carrega por cima do jogo (falas, fontes, telas, avisos)
#   Exult_pt.exe     opcional: Exult 1.12.1 com a tela de salvar em portugues
#   LEIA-ME.txt      como instalar
# Rode depois de recompilar tudo (ver "Como reconstruir" no traducao.md).
# Uso: powershell -ExecutionPolicy Bypass -File u7pacote.ps1
$ErrorActionPreference = 'Stop'
$aqui   = Split-Path -Parent $MyInvocation.MyCommand.Path
$jogo   = Split-Path -Parent $aqui
$saida  = 'C:\Games\Ultima\Ultima7_PTBR.zip'
$tmp    = Join-Path $env:TEMP 'u7pacote'

$arquivos = 'usecode','fonts.vga','textmsg.txt','mainshp.flx','endshape.flx','gumps.vga','pointers.shp','endgame.dat'
$exe = 'C:\Games\Ultima\Exult_pt\Exult_pt.exe'

if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Force (Join-Path $tmp 'patch') | Out-Null
foreach ($a in $arquivos) {
  $origem = Join-Path $jogo "patch\$a"
  if (-not (Test-Path $origem)) { throw "falta $origem" }
  Copy-Item $origem (Join-Path $tmp 'patch')
}
# a dublagem arquivada nao entra: se existir patch\introsnd.dat, avisa e deixa de fora
if (Test-Path (Join-Path $jogo 'patch\introsnd.dat')) { Write-Warning 'patch\introsnd.dat existe e ficou de fora do pacote' }
if (Test-Path $exe) {
  Copy-Item $exe $tmp
  New-Item -ItemType Directory -Force (Join-Path $tmp 'data') | Out-Null
  Copy-Item 'C:\Games\Ultima\Exult_pt\data\ex_pt.flx' (Join-Path $tmp 'data')  # creditos e frases do Exult
} else { Write-Warning "sem $exe; o pacote sai sem as telas do Exult traduzidas" }

$leiame = @'
Ultima VII: The Black Gate + Forge of Virtue - traducao para portugues (Brasil)
Traducao: Vinoni

Requisitos
- Ultima VII: The Black Gate com Forge of Virtue (versao em ingles).
- Exult 1.12.1 (https://exult.info). Versoes diferentes podem funcionar,
  mas o Exult_pt.exe so funciona na 1.12.1.

Instalacao
1. Feche o Exult.
2. Copie a pasta "patch" deste pacote para dentro da pasta do jogo,
   a mesma que tem a pasta STATIC. Se ja existir uma pasta patch, substitua os arquivos.
3. Abra o Exult e comece ou continue o jogo. Saves antigos funcionam.

Opcional: telas do Exult em portugues (tela inicial, creditos, frases, salvar)
- Copie Exult_pt.exe e a pasta data deste pacote para a pasta onde o Exult esta instalado
  (normalmente C:\Program Files\Exult; o Windows pode pedir permissao de administrador)
  e abra o jogo pelo Exult_pt.exe. A pasta data so acrescenta o arquivo ex_pt.flx;
  o Exult.exe original continua funcionando.

Opcional: inventario no estilo classico do Black Gate
- Com o Exult fechado, abra %LOCALAPPDATA%\Exult\exult.cfg no Bloco de Notas
  e troque <bg_paperdolls>yes</bg_paperdolls> por <bg_paperdolls>no</bg_paperdolls>.

O que e traduzido
- Todas as falas, livros, placas e mensagens; nomes de itens; introducao e menu;
  telas de inventario e atributos; grimorio; avisos do cursor;
  legenda nas falas faladas do Guardiao.
- A senha de Trinsic continua "Blackbird", em ingles.
- As perguntas de geografia do Finnigan mostram a resposta entre parenteses.

Para desinstalar
- Apague os arquivos deste pacote da pasta patch (e o Exult_pt.exe, se copiou).

Estes arquivos contem dados do jogo original: use-os apenas com sua propria copia do jogo.
'@
Set-Content -Path (Join-Path $tmp 'LEIA-ME.txt') -Value $leiame -Encoding UTF8

if (Test-Path $saida) { Remove-Item $saida -Force }
# ZipFile grava os caminhos com "/" (o Compress-Archive do PowerShell 5 usa "\", que outros programas leem errado)
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::Open($saida, 'Create')
try {
  foreach ($f in Get-ChildItem $tmp -Recurse -File) {
    $nome = $f.FullName.Substring($tmp.Length + 1).Replace('\', '/')
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $nome, 'Optimal') | Out-Null
  }
} finally { $zip.Dispose() }
Remove-Item $tmp -Recurse -Force
$tam = (Get-Item $saida).Length
Write-Output ("pacote gerado: {0} ({1:N0} bytes)" -f $saida, $tam)
