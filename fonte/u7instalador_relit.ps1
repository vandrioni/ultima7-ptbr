# Gera o instalador do Relit PtBr em C:\Games\Ultima\Instalador_Relit_PtBr:
#   Instalar_Relit_PtBr.exe  instalador (instalador_relit\InstaladorRelit.cs) com pacote.zip dentro:
#                            relit\ (C:\Games\Ultima\Relit_PtBr inteiro, com os mapas do F3, e o codigo das
#                            alteracoes do Relit para a GPL), patch_bg\ e patch_si\ (traducao dos dois jogos)
#   Dublagem_BG.zip          voice\ (voz_pt\pacote_blackgate) + patch\u7speech.spc e patch\introsnd.dat
#   Dublagem_SI.zip          voice\ (voz_pt\pacote_serpentisle) + patch\sispeech.spc
#   LEIA-ME.txt
#   teste\Instalar_teste.exe o mesmo instalador sem pedir administrador, so para conferir (instala sem
#                            registro nem atalhos: /teste <destino> <bg> <si> <exult.cfg>)
# -SemMapaSI deixa de fora data\mapa_si (o mapa do F3 do Serpent Isle tirado do site Zelphuria).
# A dublagem esta publicada na release relit-2.1 do GitHub (vandrioni/ultima7-ptbr); o instalador baixa de la quando
# os .zip nao estao ao lado dele e confere tamanho e SHA-256, que vem dos .zip desta pasta. Por isso os .zip so sao
# refeitos com -RefazerDublagem, e depois disso eles precisam ser enviados de novo para a release.
# Antes: compile o Relit (relit_src\compilar_ptbr.sh) e instale em C:\Games\Ultima\Relit_PtBr.
# Uso: powershell -ExecutionPolicy Bypass -File u7instalador_relit.ps1 [-SemMapaSI]
param([switch]$SemMapaSI, [switch]$RefazerDublagem)
$RELEASE = 'https://github.com/vandrioni/ultima7-ptbr/releases'
$TAG = 'relit-2.1'
$ErrorActionPreference = 'Stop'
$aqui  = Split-Path -Parent $MyInvocation.MyCommand.Path
$bg    = Split-Path -Parent $aqui
$si    = 'C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND'
$relit = 'C:\Games\Ultima\Relit_PtBr'
$src   = 'C:\Games\Ultima\relit_src'
$voz   = 'C:\Games\Ultima\voz_pt'
$saida = 'C:\Games\Ultima\Instalador_Relit_PtBr'
$tmp   = Join-Path $env:TEMP 'u7instalador_relit'
$csc   = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
$ico   = Join-Path $src 'win32\exult.ico'

$arqBG = 'usecode','fonts.vga','fonts_original.vga','textmsg.txt','exultmsg.txt','mainshp.flx','endshape.flx','gumps.vga','pointers.shp','endgame.dat','magias.txt'
$arqSI = 'usecode','fonts.vga','fonts_original.vga','text.flx','mainshp.flx','gumps.vga','pointers.shp','intro.dat','magias.txt'
$dubBG = 'u7speech.spc','introsnd.dat'
$dubSI = 'sispeech.spc'
if (-not (Test-Path (Join-Path $relit 'Exult.exe'))) { throw "falta $relit\Exult.exe" }
if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
New-Item -ItemType Directory -Force $tmp, $saida, (Join-Path $saida 'teste') | Out-Null

Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$semComprimir = '.png','.ogg','.zip','.mp3','.flac'
function NovoZip($arq) { $fs = [System.IO.File]::Create($arq); return New-Object System.IO.Compression.ZipArchive($fs, [System.IO.Compression.ZipArchiveMode]::Create) }
function Poe($zip, $origem, $nome) {
  if (-not (Test-Path $origem)) { throw "falta $origem" }
  $nivel = if ($semComprimir -contains [System.IO.Path]::GetExtension($origem).ToLower()) { [System.IO.Compression.CompressionLevel]::NoCompression } else { [System.IO.Compression.CompressionLevel]::Optimal }
  [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile($zip, $origem, $nome, $nivel)
}

# 1. pacote principal
$zip = NovoZip (Join-Path $tmp 'pacote.zip')
foreach ($a in $arqBG) { Poe $zip (Join-Path $bg "patch\$a") "patch_bg/$a" }
foreach ($a in $arqSI) { Poe $zip (Join-Path $si "patch\$a") "patch_si/$a" }
$n = 0
Get-ChildItem $relit -Recurse -File | ForEach-Object {
  $rel = $_.FullName.Substring($relit.Length + 1).Replace('\', '/')
  if ($rel -like 'data/voice/*') { return }
  if ($SemMapaSI -and $rel -like 'data/mapa_si/*') { return }
  if ($rel -match '^(stdout|stderr).*\.txt$') { return }
  Poe $zip $_.FullName "relit/$rel"; $n++
}
# codigo das alteracoes (GPL): diferenca do ramo ptbr para a versao 0.3.2 do Britannia Relit
$patchGpl = Join-Path $tmp 'relit_ptbr.patch'
cmd /c "git -C `"$src`" diff --binary v0.3.2 ptbr -- > `"$patchGpl`""
if ((Get-Item $patchGpl).Length -lt 1000) { throw 'git diff do Relit veio vazio' }
Poe $zip $patchGpl 'relit/codigo_das_alteracoes/relit_ptbr.patch'
$leiaGpl = Join-Path $tmp 'LEIA-ME_codigo.txt'
[System.IO.File]::WriteAllText($leiaGpl, "Relit PtBr: Britannia Relit 0.3.2 (https://github.com/britannia-relit/britannia-relit, GPL v2)`r`ncom as alteracoes desta traducao. relit_ptbr.patch tem todas elas (git diff v0.3.2..ptbr).`r`n", [System.Text.Encoding]::UTF8)
Poe $zip $leiaGpl 'relit/codigo_das_alteracoes/LEIA-ME.txt'
$zip.Dispose()
"pacote: $($arqBG.Count) arquivos do Black Gate, $($arqSI.Count) do Serpent Isle, $n do Relit PtBr" + $(if ($SemMapaSI) { ' (sem o mapa do SI)' } else { '' })

# 2. dublagem: so .ogg (o built.json do pacote do BG nao e usado); sem as falas mortas da 094e
#    (rostos 31/47/52/61/62/65: vozes antigas de comentarios que so o companheiro sorteado diz)
function Dublagem($arqZip, $pacote, $patchJogo, $nomes) {
  $z = NovoZip $arqZip; $c = 0
  Get-ChildItem $pacote -File -Filter *.ogg | Where-Object { $_.Name -notmatch '^094e_.*@(31|47|52|61|62|65)\.ogg$' } | ForEach-Object { Poe $z $_.FullName "voice/$($_.Name)"; $c++ }
  foreach ($a in $nomes) { Poe $z (Join-Path $patchJogo "patch\$a") "patch/$a" }
  $z.Dispose()
  "{0}: {1} falas + {2} ({3:N0} MB)" -f (Split-Path -Leaf $arqZip), $c, ($nomes -join ', '), ((Get-Item $arqZip).Length / 1MB)
}
$zBG = Join-Path $saida 'Dublagem_BG.zip'; $zSI = Join-Path $saida 'Dublagem_SI.zip'
if ($RefazerDublagem -or -not (Test-Path $zBG) -or -not (Test-Path $zSI)) {
  Dublagem $zBG (Join-Path $voz 'pacote_blackgate') $bg $dubBG
  Dublagem $zSI (Join-Path $voz 'pacote_serpentisle') $si $dubSI
  Write-Warning "dublagem refeita: envie os dois .zip de novo para a release $TAG (gh release upload $TAG ... --clobber)"
} else { 'dublagem: mantidos os .zip publicados (use -RefazerDublagem para refazer)' }
# tamanho e SHA-256 de cada .zip, para o instalador conferir o download
$info = Join-Path $tmp 'DublagemInfo.cs'
$hBG = (Get-FileHash $zBG -Algorithm SHA256).Hash.ToLower(); $hSI = (Get-FileHash $zSI -Algorithm SHA256).Hash.ToLower()
[System.IO.File]::WriteAllText($info, @"
static class DublagemInfo {
	public const string PAGINA = "$RELEASE/tag/$TAG";
	public static string Url(string zip) { return "$RELEASE/download/$TAG/" + zip; }
	public static long Tamanho(string zip) { return zip == "Dublagem_BG.zip" ? $((Get-Item $zBG).Length)L : $((Get-Item $zSI).Length)L; }
	public static string Sha256(string zip) { return zip == "Dublagem_BG.zip" ? "$hBG" : "$hSI"; }
}
"@)

# 3. imagem grande do ankh para a coluna da janela: o quadro de 256 px do .ico e um PNG
$b = [System.IO.File]::ReadAllBytes($ico); $png = $null
for ($k = 0; $k -lt [BitConverter]::ToUInt16($b, 4); $k++) {
  $d = 6 + 16 * $k
  if ($b[$d] -eq 0) { $o = [BitConverter]::ToUInt32($b, $d + 12); $png = $b[$o..($o + [BitConverter]::ToUInt32($b, $d + 8) - 1)]; break }
}
if (-not $png -or $png[1] -ne 0x50) { throw 'quadro de 256 px (PNG) nao achado no icone' }
[System.IO.File]::WriteAllBytes((Join-Path $tmp 'icone.png'), [byte[]]$png)

# 4. compilar
$manifesto = Join-Path $tmp 'admin.manifest'
[System.IO.File]::WriteAllText($manifesto, @'
<?xml version="1.0" encoding="utf-8"?>
<assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1">
  <assemblyIdentity version="2.0.0.0" name="RelitPtBr.Instalador"/>
  <trustInfo xmlns="urn:schemas-microsoft-com:asm.v2">
    <security><requestedPrivileges xmlns="urn:schemas-microsoft-com:asm.v3">
      <requestedExecutionLevel level="requireAdministrator" uiAccess="false"/>
    </requestedPrivileges></security>
  </trustInfo>
</assembly>
'@)
$cs = Join-Path $aqui 'instalador_relit\InstaladorRelit.cs'
$comum = @('/nologo', '/codepage:65001', '/target:winexe', '/optimize+', "/win32icon:$ico",
  "/resource:$(Join-Path $tmp 'icone.png'),icone.png",
  '/r:System.IO.Compression.dll', '/r:System.IO.Compression.FileSystem.dll', '/r:System.Windows.Forms.dll', '/r:System.Drawing.dll')
$desinst = Join-Path $tmp 'desinstalar.exe'
& $csc @comum "/win32manifest:$manifesto" /define:DESINSTALADOR "/out:$desinst" $cs $info
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o desinstalador' }
$recursos = @("/resource:$(Join-Path $tmp 'pacote.zip'),pacote.zip", "/resource:$desinst,desinstalar.exe")
& $csc @comum "/win32manifest:$manifesto" @recursos "/out:$(Join-Path $saida 'Instalar_Relit_PtBr.exe')" $cs $info
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o instalador' }
& $csc @comum /define:TESTE @recursos "/out:$(Join-Path $saida 'teste\Instalar_teste.exe')" $cs $info
if ($LASTEXITCODE -ne 0) { throw 'erro ao compilar o instalador de teste' }

[System.IO.File]::WriteAllText((Join-Path $saida 'LEIA-ME.txt'), @'
Relit PtBr - Ultima VII em português, com dublagem (Vinoni)

Feito com o Britannia Relit 0.3.2 (https://britannia-relit.pages.dev, código em
https://github.com/britannia-relit/britannia-relit), que por sua vez é feito sobre o
Exult (https://exult.info). Os dois são software livre (GNU GPL v2); as alterações
desta versão estão em <pasta instalada>\codigo_das_alteracoes.

O que o Relit PtBr traz, além do Britannia Relit (iluminação, clima, mar e céu, sons e vozes):
- Dublagem em português dos dois jogos: conversas, companheiros, Guardião, serpentes e introdução;
  voz + legenda (as falas faladas aparecem escritas, sem clique).
- Barra de magias rápidas: teclas 1, 2 e 3 (ou clique) lançam; com o grimório aberto, marque a magia
  e aperte 1, 2 ou 3 para guardá-la. Os inventários do grupo passaram para Ctrl+1 a Ctrl+8.
- Chaveiro: botão abaixo da barra ou tecla 4, com uma porta ou baú trancado, testa todas as chaves
  do grupo (no Serpent Isle também o chaveiro do jogo; sem chave certa, a gazua).
- Pausa do grupo: botão ao lado de cada rosto manda o companheiro esperar ou voltar; no rosto do
  Avatar, o grupo todo. Shift+clique no rosto faz o mesmo. A tecla H mostra a ajuda.
- Mapa do F3 com zoom (roda do mouse ou setas; botão direito arrasta), mapas detalhados dos dois
  jogos e nomes dos lugares em português (no Serpent Isle, também o Caminho Sombrio).
- Menus, opções, salvar/abrir e créditos em português, com acentos; ankh e ícone nas cores do Brasil.
  Também as telas novas do Relit 0.3: combate tático (painel de ordens e mensagens), tela CRT e
  movimento das criaturas. O editor de mundo (World Builder) continua em inglês.
- Correções: rosto do Guardião preso na tela, legendas repetidas, e telhados, pedras e plantas de novo com
  a luz certa (o Relit os reconhecia pelo nome em inglês). Outras que achamos
  (travamento quando uma magia que explode abre uma conversa, tela vermelha presa na conversa, queda
  com companheiro fora do mapa, venezianas do Serpent Isle, chuva dentro de casa e na bola de cristal,
  fundo cinza do Guardião) já vêm corrigidas no Relit 0.3.2.

1. Deixe estes arquivos juntos na mesma pasta (a dublagem precisa ficar ao lado do instalador):
     Instalar_Relit_PtBr.exe   o jogo (Britannia Relit em português), os mapas do F3 e a tradução
     Dublagem_BG.zip           dublagem do Black Gate (opcional)
     Dublagem_SI.zip           dublagem do Serpent Isle (opcional)
2. Rode Instalar_Relit_PtBr.exe, confira as pastas do Black Gate e do Serpent Isle (as que têm a pasta STATIC)
   e marque a dublagem de cada jogo. Sem os .zip ao lado, o instalador baixa a dublagem do GitHub
   (https://github.com/vandrioni/ultima7-ptbr/releases/tag/relit-2.1; precisa de internet).
3. Abra pelo atalho "Relit PtBr".

Os saves e a configuração ficam em %LOCALAPPDATA%\Exult, como no Exult.
Para remover: "Aplicativos instalados" do Windows ou o menu Iniciar, pasta "Relit PtBr".
Contato: vinicius@andrioni.com.br
'@, (New-Object System.Text.UTF8Encoding $true))
Remove-Item $tmp -Recurse -Force
Get-ChildItem $saida -Recurse -File | ForEach-Object { "{0,-40} {1,10:N0} MB" -f $_.FullName.Substring($saida.Length + 1), ($_.Length / 1MB) }
