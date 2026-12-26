# Monta o pacote da traducao para instalar a mao (sem o instalador).
# Gera C:\Games\Ultima\Ultima7_PTBR.zip com:
#   Black Gate\patch\     traducao do Black Gate + Forge of Virtue
#   Serpent Isle\patch\   traducao do Serpent Isle + The Silver Seed
#   Exult PtBr\           Exult 1.12.1 com a interface em portugues (C:\Games\Ultima\Exult_PtBr, do u7exultptbr.mjs)
#   LEIA-ME.txt           como instalar
# Antes: compile o Exult no ramo ptbr (exult_src\compilar.sh) e rode node u7exultptbr.mjs.
# Uso: powershell -ExecutionPolicy Bypass -File u7pacote.ps1
$ErrorActionPreference = 'Stop'
$aqui  = Split-Path -Parent $MyInvocation.MyCommand.Path
$bg    = Split-Path -Parent $aqui
$si    = 'C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND'
$ptbr  = 'C:\Games\Ultima\Exult_PtBr'
$saida = 'C:\Games\Ultima\Ultima7_PTBR.zip'

$arqBG = 'usecode','fonts.vga','textmsg.txt','mainshp.flx','endshape.flx','gumps.vga','pointers.shp','endgame.dat'
$arqSI = 'usecode','fonts.vga','text.flx','mainshp.flx','gumps.vga','pointers.shp','intro.dat'
if (-not (Test-Path (Join-Path $ptbr 'Exult_pt.exe'))) { throw "falta $ptbr\Exult_pt.exe: rode antes node u7exultptbr.mjs" }
if (Test-Path (Join-Path $bg 'patch\introsnd.dat')) { Write-Warning 'patch\introsnd.dat existe no Black Gate e ficou de fora' }

$leiame = @'
Ultima VII em portugues (Brasil) - versao 2.1
The Black Gate + Forge of Virtue e Serpent Isle + The Silver Seed
Traducao: Vinoni - contato: vinicius@andrioni.com.br

O jeito mais simples e o Instalar_Exult_PtBr.exe. Este pacote e para instalar a mao.

Requisitos
- O jogo original em ingles (por exemplo, a versao do GOG): Black Gate com Forge of Virtue
  e/ou Serpent Isle com The Silver Seed. Os jogos nao estao incluidos.
- Windows 10 ou 11. Nao precisa ter o Exult: ele vem neste pacote (pasta "Exult PtBr").

Instalacao
1. Feche o Exult.
2. Copie a pasta "patch" de "Black Gate" para dentro da pasta do Black Gate (a que tem a pasta STATIC).
   Faca o mesmo com a pasta "patch" de "Serpent Isle", dentro da pasta do Serpent Isle.
   Se ja existir uma pasta patch, substitua os arquivos.
3. Copie a pasta "Exult PtBr" para onde quiser (por exemplo C:\Jogos\Exult PtBr) e abra o Exult_pt.exe.
   Se o Exult ainda nao souber onde estao os jogos, ele pede; ou configure em
   %LOCALAPPDATA%\Exult\exult.cfg (<blackgate><path>...</path> e <serpentisle><path>...</path>).
4. Nas opcoes de audio do Exult, use "Voz + legendas" para ver escritas as falas do Guardiao e das serpentes.
   Saves antigos funcionam.

Opcional: inventario no estilo classico do Black Gate
- Com o Exult fechado, abra %LOCALAPPDATA%\Exult\exult.cfg no Bloco de Notas
  e troque <bg_paperdolls>yes</bg_paperdolls> por <bg_paperdolls>no</bg_paperdolls>.

O que e traduzido
- Todas as falas, livros, placas e mensagens; nomes de itens; introducao, menus e final;
  telas de inventario e atributos; grimorio; avisos do cursor; creditos.
- Legenda nas falas com voz do Guardiao e das serpentes (a voz continua em ingles).
- As telas do proprio Exult (menu, opcoes, salvar/abrir), no Exult PtBr.
- A senha de Trinsic continua "Blackbird", em ingles.

O Exult PtBr e o Exult 1.12.1 (software livre, GPL versao 2) com alteracoes no codigo-fonte;
as alteracoes estao em "Exult PtBr\codigo_das_alteracoes".

Para desinstalar
- Apague os arquivos deste pacote das pastas patch dos jogos e a pasta "Exult PtBr".

Estes arquivos contem dados do jogo original: use-os apenas com sua propria copia do jogo.
'@

if (Test-Path $saida) { Remove-Item $saida -Force }
# ZipFile grava os caminhos com "/" (o Compress-Archive do PowerShell 5 usa "\", que outros programas leem errado)
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
$zip = [IO.Compression.ZipFile]::Open($saida, 'Create')
try {
  foreach ($a in $arqBG) { [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, (Join-Path $bg "patch\$a"), "Black Gate/patch/$a", 'Optimal') | Out-Null }
  foreach ($a in $arqSI) { [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, (Join-Path $si "patch\$a"), "Serpent Isle/patch/$a", 'Optimal') | Out-Null }
  foreach ($f in Get-ChildItem $ptbr -Recurse -File | Where-Object { $_.Name -notmatch '\.bak' }) {
    $nome = 'Exult PtBr/' + $f.FullName.Substring($ptbr.Length + 1).Replace('\', '/')
    [IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $f.FullName, $nome, 'Optimal') | Out-Null
  }
  $e = $zip.CreateEntry('LEIA-ME.txt')
  $w = New-Object IO.StreamWriter($e.Open(), (New-Object Text.UTF8Encoding($true)))
  $w.Write($leiame.Replace("`r`n", "`n").Replace("`n", "`r`n")); $w.Dispose()
} finally { $zip.Dispose() }
Write-Output ("pacote gerado: {0} ({1:N0} bytes)" -f $saida, (Get-Item $saida).Length)
