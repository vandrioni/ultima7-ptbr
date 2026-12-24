// Instalador do Relit PtBr: Britannia Relit com a interface em portugues, a traducao do Ultima VII
// (The Black Gate + Forge of Virtue e Serpent Isle + The Silver Seed) e, opcional, a dublagem.
// Vem embutido no .exe o recurso "pacote.zip" (gerado pelo u7instalador_relit.ps1):
//   relit/     o Relit PtBr completo (Exult.exe, DLLs, data com os mapas do F3, codigo das alteracoes)
//   patch_bg/  traducao do Black Gate (vai para <pasta do jogo>\patch)
//   patch_si/  traducao do Serpent Isle (vai para <pasta do jogo>\patch)
// A dublagem fica fora do .exe, em Dublagem_BG.zip e Dublagem_SI.zip na mesma pasta do instalador:
//   voice/...  falas (vao para <Relit>\data\voice\blackgate ou serpentisle, onde o Relit procura)
//   patch/...  falas do proprio jogo dubladas (Guardiao, serpentes), para <pasta do jogo>\patch
// Instala como um programa normal do Windows (pede administrador): pasta escolhida, Desinstalar.exe,
// "Aplicativos instalados", menu Iniciar, atalho na area de trabalho e o exult.cfg (%LOCALAPPDATA%\Exult).
// Compilado com /define:DESINSTALADOR e sem o pacote vira o Desinstalar.exe; com /define:TESTE instala
// sem registro nem atalhos, pela linha de comando: /teste <destino> <bg> <si> <exult.cfg>.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Security.Cryptography;
using System.Reflection;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

#if DESINSTALADOR
[assembly: AssemblyTitle("Desinstalar Relit PtBr")]
#else
[assembly: AssemblyTitle("Instalador Relit PtBr")]
#endif
[assembly: AssemblyProduct("Relit PtBr - Ultima VII em portugues, dublado (Vinoni)")]
[assembly: AssemblyVersion("2.0.0.0")]

static class Programa {
	[STAThread]
	static void Main(string[] args) {
		Application.EnableVisualStyles();
		Application.SetCompatibleTextRenderingDefault(false);
		Application.Run(new Janela(args));
	}
}

class Janela : Form {
	const string NOME = "Relit PtBr", VERSAO = "2.1";
	const string CHAVE = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\RelitPtBr";
	static readonly string PADRAO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), NOME);
	static string CFG = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Exult", "exult.cfg");
	static readonly string ATALHO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), NOME + ".lnk");
	static readonly string MENU = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms), NOME);
	static readonly string AO_LADO = Path.GetDirectoryName(Application.ExecutablePath);

	TextBox txtBG = new TextBox(), txtSI = new TextBox(), txtDestino = new TextBox(), log = new TextBox();
	CheckBox chkDubBG = new CheckBox(), chkDubSI = new CheckBox(), chkLegenda = new CheckBox(), chkAtalho = new CheckBox();
	Button btInstalar = new Button(), btDesinstalar = new Button();
	bool teste;

	public Janela(string[] args) {
		Text = NOME + " - Ultima VII em português";
		try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
		ClientSize = new Size(620, 590);
		FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
		StartPosition = FormStartPosition.CenterScreen;
		Font = new Font("Segoe UI", 9f);

		var titulo = new Label { Text = "Ultima VII: The Black Gate + Forge of Virtue e Serpent Isle + The Silver Seed\nBritannia Relit em português, tradução e dublagem - Vinoni v" + VERSAO, Location = new Point(14, 10), Size = new Size(590, 40), Font = new Font("Segoe UI", 10f, FontStyle.Bold) };
		Controls.Add(titulo);
		Controls.Add(new Label { Text = "Deixe em branco a pasta do jogo que você não tem.", Location = new Point(14, 56), Size = new Size(590, 20) });

		Linha("Pasta do Black Gate (a que tem a pasta STATIC):", txtBG, 80);
		Linha("Pasta do Serpent Isle (a que tem a pasta STATIC):", txtSI, 134);
		Linha("Instalar o Relit PtBr em:", txtDestino, 188);

		Opcao(chkDubBG, "Dublagem do Black Gate", "Dublagem_BG.zip", 238);
		Opcao(chkDubSI, "Dublagem do Serpent Isle", "Dublagem_SI.zip", 260);
		chkLegenda.Text = "Ligar voz + legenda (as falas faladas também aparecem escritas)";
		chkLegenda.Location = new Point(14, 282); chkLegenda.Size = new Size(590, 22); chkLegenda.Checked = true;
		chkAtalho.Text = "Criar o atalho \"" + NOME + "\" na área de trabalho";
		chkAtalho.Location = new Point(14, 304); chkAtalho.Size = new Size(590, 22); chkAtalho.Checked = true;
		Controls.Add(chkLegenda); Controls.Add(chkAtalho);

		btInstalar.Text = "Instalar"; btInstalar.Location = new Point(14, 334); btInstalar.Size = new Size(120, 30);
		btDesinstalar.Text = "Desinstalar"; btDesinstalar.Location = new Point(144, 334); btDesinstalar.Size = new Size(120, 30);
		var btSair = new Button { Text = "Sair", Location = new Point(484, 334), Size = new Size(120, 30) };
		btInstalar.Click += (s, e) => Executar(Instalar);
		btDesinstalar.Click += (s, e) => Executar(Desinstalar);
		btSair.Click += (s, e) => Close();
		Controls.Add(btInstalar); Controls.Add(btDesinstalar); Controls.Add(btSair);

		log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical;
		log.Location = new Point(14, 374); log.Size = new Size(590, 202); log.BackColor = SystemColors.Window;
		Controls.Add(log);
		ColunaEsquerda();

		string instalado = PastaInstalada();
		txtBG.Text = AcharJogo("blackgate");
		txtSI.Text = AcharJogo("serpentisle");
		txtDestino.Text = instalado ?? PADRAO;
#if DESINSTALADOR
		foreach (Control c in Controls) if (c != log && c != btSair && !(c is Panel) && c != titulo) c.Enabled = false;
		Shown += (s, e) => { Executar(Desinstalar); };
#else
#if TESTE
		if (args.Length == 5 && args[0] == "/teste") {
			teste = true; txtDestino.Text = args[1]; txtBG.Text = args[2]; txtSI.Text = args[3]; CFG = args[4];
			Shown += (s, e) => {
				Executar(Instalar);
				File.WriteAllText(Path.Combine(args[1], "teste_log.txt"), log.Text, Encoding.UTF8);
				Close();
			};
		}
#endif
		Escrever("Confira as pastas dos jogos e clique em Instalar.");
		Escrever("O " + NOME + " é o Britannia Relit (britannia-relit.pages.dev), feito sobre o Exult (exult.info),");
		Escrever("com a interface, a tradução e a dublagem em português. Não é preciso ter o Exult instalado.");
		Escrever("");
		Escrever("A dublagem fica em Dublagem_BG.zip e Dublagem_SI.zip. Se estiverem na mesma pasta deste instalador,");
		Escrever("ele usa esses arquivos; se não, baixa do GitHub na hora de instalar (precisa de internet):");
		Escrever("  " + AO_LADO);
		Escrever("  " + DublagemInfo.PAGINA);
		if (instalado != null) Escrever("O " + NOME + " já está instalado em " + instalado + ". Instalar de novo atualiza os arquivos.");
#endif
	}

	// Opcao de dublagem: usa o .zip ao lado do instalador ou, se nao houver, baixa do GitHub.
	void Opcao(CheckBox c, string texto, string zip, int y) {
		bool tem = File.Exists(Path.Combine(AO_LADO, zip));
		c.Text = texto + (tem ? " (" + Tamanho(Path.Combine(AO_LADO, zip)) + ")" : " (" + DublagemInfo.Tamanho(zip) / 1048576 + " MB, baixar do GitHub)");
		c.Location = new Point(14, y); c.Size = new Size(590, 22);
		c.Checked = c.Enabled = true;
		Controls.Add(c);
	}

	static string Tamanho(string arq) { return (new FileInfo(arq).Length / 1048576) + " MB"; }

	// Coluna da esquerda: ankh nas cores do Brasil, nome e e-mail de contato.
	void ColunaEsquerda() {
		const int L = 176, W = L - 8;
		ClientSize = new Size(ClientSize.Width + L, ClientSize.Height);
		foreach (Control c in Controls) c.Left += L;
		var lado = new Panel { Location = new Point(0, 0), Size = new Size(W, ClientSize.Height), BackColor = Color.FromArgb(16, 32, 64) };
		var img = new PictureBox { SizeMode = PictureBoxSizeMode.Zoom, Location = new Point(14, 28), Size = new Size(W - 28, W - 28), BackColor = Color.Transparent };
		try { img.Image = Image.FromStream(Recurso("icone.png")); } catch { }
		var nome = new Label { Text = NOME, ForeColor = Color.White, Font = new Font("Segoe UI", 13f, FontStyle.Bold), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, W + 6), Size = new Size(W, 30) };
		var sub = new Label { Text = "Ultima VII\nem português\ncom dublagem\nversão " + VERSAO, ForeColor = Color.FromArgb(190, 205, 230), TextAlign = ContentAlignment.TopCenter, Location = new Point(0, W + 38), Size = new Size(W, 74) };
		var contato = new Label { Text = "Contato", ForeColor = Color.FromArgb(190, 205, 230), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, ClientSize.Height - 58), Size = new Size(W, 20) };
		var email = new LinkLabel { Text = "vinicius@andrioni.com.br", Font = new Font("Segoe UI", 8.25f), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, ClientSize.Height - 38), Size = new Size(W, 20),
			LinkColor = Color.FromArgb(255, 210, 0), ActiveLinkColor = Color.White, VisitedLinkColor = Color.FromArgb(255, 210, 0), LinkBehavior = LinkBehavior.HoverUnderline };
		email.LinkClicked += (s, e) => { try { Process.Start("mailto:vinicius@andrioni.com.br"); } catch { } };
		// Creditos: o Relit PtBr e o Britannia Relit, feito sobre o Exult.
		int yc = ClientSize.Height - 178;
		var feito = new Label { Text = "Feito com", ForeColor = Color.FromArgb(190, 205, 230), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, yc), Size = new Size(W, 18) };
		lado.Controls.Add(feito);
		yc += 22;
		foreach (var c in new[] { new[] { "Britannia Relit", "https://britannia-relit.pages.dev", "britannia-relit.pages.dev" }, new[] { "Exult", "https://exult.info", "exult.info" } }) {
			lado.Controls.Add(new Label { Text = c[0], ForeColor = Color.White, Font = new Font("Segoe UI", 9f, FontStyle.Bold), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, yc), Size = new Size(W, 18) });
			var site = new LinkLabel { Text = c[2], Font = new Font("Segoe UI", 8.25f), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, yc + 18), Size = new Size(W, 18),
				LinkColor = Color.FromArgb(255, 210, 0), ActiveLinkColor = Color.White, VisitedLinkColor = Color.FromArgb(255, 210, 0), LinkBehavior = LinkBehavior.HoverUnderline, Tag = c[1] };
			site.LinkClicked += (s2, e2) => { try { Process.Start((string)((LinkLabel)s2).Tag); } catch { } };
			lado.Controls.Add(site);
			yc += 42;
		}
		lado.Controls.Add(img); lado.Controls.Add(nome); lado.Controls.Add(sub); lado.Controls.Add(contato); lado.Controls.Add(email);
		Controls.Add(lado);
	}

	void Linha(string rotulo, TextBox caixa, int y) {
		Controls.Add(new Label { Text = rotulo, Location = new Point(14, y), Size = new Size(590, 18) });
		caixa.Location = new Point(14, y + 20); caixa.Size = new Size(490, 23);
		var bt = new Button { Text = "Procurar...", Location = new Point(510, y + 19), Size = new Size(94, 25) };
		bt.Click += (s, e) => {
			using (var d = new FolderBrowserDialog { SelectedPath = caixa.Text, Description = rotulo }) if (d.ShowDialog(this) == DialogResult.OK) caixa.Text = d.SelectedPath;
		};
		Controls.Add(caixa); Controls.Add(bt);
	}

	void Escrever(string s) { log.AppendText(s + Environment.NewLine); log.Refresh(); Application.DoEvents(); }

	// Caixa de pergunta com botoes "Sim" e "Nao" (a MessageBox do Windows usa o idioma do sistema).
	bool Pergunta(string texto, int altura = 48, int largura = 340) {
		using (var f = new Form { Text = NOME, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, ShowInTaskbar = false, StartPosition = FormStartPosition.CenterParent, ClientSize = new Size(largura, altura + 62), Font = Font }) {
			f.Controls.Add(new Label { Text = texto, Location = new Point(14, 12), Size = new Size(largura - 28, altura) });
			var sim = new Button { Text = "Sim", DialogResult = DialogResult.Yes, Location = new Point(largura - 184, altura + 22), Size = new Size(80, 28) };
			var nao = new Button { Text = "Não", DialogResult = DialogResult.No, Location = new Point(largura - 94, altura + 22), Size = new Size(80, 28) };
			f.Controls.Add(sim); f.Controls.Add(nao); f.AcceptButton = sim; f.CancelButton = nao;
			return f.ShowDialog(this) == DialogResult.Yes;
		}
	}

	void Executar(Action acao) {
		btInstalar.Enabled = btDesinstalar.Enabled = false; UseWaitCursor = true;
		try { acao(); }
		catch (Exception ex) { Escrever("ERRO: " + ex.Message); if (!teste) MessageBox.Show(this, ex.Message, "Erro", MessageBoxButtons.OK, MessageBoxIcon.Error); }
		finally {
			UseWaitCursor = false;
#if !DESINSTALADOR
			btInstalar.Enabled = btDesinstalar.Enabled = true;
#endif
		}
	}

	// ---------- pastas ----------
	static string PastaInstalada() {
		try {
			using (var k = Registry.LocalMachine.OpenSubKey(CHAVE)) {
				var v = k == null ? null : k.GetValue("InstallLocation") as string;
				if (!string.IsNullOrEmpty(v) && Directory.Exists(v)) return v.TrimEnd('\\');
			}
		} catch { }
#if DESINSTALADOR
		return Path.GetDirectoryName(Application.ExecutablePath);
#else
		return null;
#endif
	}

	static string AcharJogo(string jogo) {
		try {
			if (File.Exists(CFG)) {
				string t = File.ReadAllText(CFG);
				int a = t.IndexOf("<" + jogo + ">"), b = a < 0 ? -1 : t.IndexOf("</" + jogo + ">", a);
				if (a >= 0 && b > a) {
					string bloco = t.Substring(a, b - a);
					int p = bloco.IndexOf("<path>"), q = bloco.IndexOf("</path>");
					if (p >= 0 && q > p) return bloco.Substring(p + 6, q - p - 6).Trim();
				}
			}
		} catch { }
		return "";
	}

	static bool EhBG(string pasta) { return File.Exists(Path.Combine(pasta, "STATIC", "USECODE")) && File.Exists(Path.Combine(pasta, "STATIC", "ENDGAME.DAT")); }
	static bool EhSI(string pasta) { return File.Exists(Path.Combine(pasta, "STATIC", "USECODE")) && File.Exists(Path.Combine(pasta, "STATIC", "SISPEECH.SPC")); }

	static Stream Recurso(string nome) {
		var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(nome);
		if (s == null) throw new Exception("recurso " + nome + " não encontrado no instalador");
		return s;
	}

	static void Atalho(string arq, string alvo, string pasta, string icone, string descricao) {
		Directory.CreateDirectory(Path.GetDirectoryName(arq));
		var tipo = Type.GetTypeFromProgID("WScript.Shell");
		object shell = Activator.CreateInstance(tipo);
		object lnk = tipo.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { arq });
		var tl = lnk.GetType();
		tl.InvokeMember("TargetPath", BindingFlags.SetProperty, null, lnk, new object[] { alvo });
		tl.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, lnk, new object[] { pasta });
		tl.InvokeMember("IconLocation", BindingFlags.SetProperty, null, lnk, new object[] { icone + ",0" });
		tl.InvokeMember("Description", BindingFlags.SetProperty, null, lnk, new object[] { descricao });
		tl.InvokeMember("Save", BindingFlags.InvokeMethod, null, lnk, null);
	}

	// ---------- exult.cfg ----------
	// Poe <valor> em config/<caminho...>, criando as marcas que faltarem. O exult.cfg e um XML simples do Exult.
	static string Definir(string cfg, string valor, params string[] caminho) {
		int ini = cfg.IndexOf("<config>"), fim = cfg.LastIndexOf("</config>");
		if (ini < 0 || fim < 0) { cfg = "<config>\r\n</config>\r\n"; ini = 0; fim = cfg.IndexOf("</config>"); }
		ini += "<config>".Length;
		string recuo = "  ";
		for (int i = 0; i < caminho.Length; i++) {
			string tag = caminho[i], abre = "<" + tag + ">", fecha = "</" + tag + ">";
			int a = cfg.IndexOf(abre, ini), b = a < 0 || a > fim ? -1 : cfg.IndexOf(fecha, a);
			if (a < 0 || a > fim || b < 0 || b > fim) {
				// cria o resto do caminho aqui dentro
				string novo = "";
				for (int j = caminho.Length - 1; j >= i; j--) {
					string r = new string(' ', 2 * (j + 1));
					novo = j == caminho.Length - 1 ? r + "<" + caminho[j] + ">" + valor + "</" + caminho[j] + ">"
						: r + "<" + caminho[j] + ">\r\n" + novo + "\r\n" + r + "</" + caminho[j] + ">";
				}
				int antes = cfg.LastIndexOf('\n', fim) + 1;
				return cfg.Insert(antes, novo + "\r\n");
			}
			if (i == caminho.Length - 1) return cfg.Substring(0, a + abre.Length) + valor + cfg.Substring(b);
			ini = a + abre.Length; fim = b; recuo += "  ";
		}
		return cfg;
	}

	void ConfigurarExult(string bg, string si, bool legenda, string vozBG, string vozSI) {
		string t = File.Exists(CFG) ? File.ReadAllText(CFG) : "<config>\r\n</config>\r\n", novo = t;
		if (bg != "") { novo = Definir(novo, bg, "disk", "game", "blackgate", "path"); Escrever("Pasta do Black Gate na configuração: " + bg); }
		if (si != "") { novo = Definir(novo, si, "disk", "game", "serpentisle", "path"); Escrever("Pasta do Serpent Isle na configuração: " + si); }
		if (legenda) { novo = Definir(novo, "yes", "audio", "speech", "enabled"); novo = Definir(novo, "yes", "audio", "speech", "with_subs"); Escrever("Voz + legenda ligado."); }
		if (vozBG != null || vozSI != null) novo = Definir(novo, "yes", "audio", "speech", "voiceover");
		if (vozBG != null) { novo = Definir(novo, vozBG, "audio", "speech", "voiceover_path"); Escrever("Dublagem do Black Gate ligada: " + vozBG); }
		if (vozSI != null) { novo = Definir(novo, vozSI, "disk", "game", "serpentisle", "voiceover_path"); Escrever("Dublagem do Serpent Isle ligada: " + vozSI); }
		if (novo != t) {
			Directory.CreateDirectory(Path.GetDirectoryName(CFG));
			if (File.Exists(CFG) && !File.Exists(CFG + ".antes_relit_ptbr")) { File.Copy(CFG, CFG + ".antes_relit_ptbr"); Escrever("(cópia da configuração anterior em exult.cfg.antes_relit_ptbr)"); }
			File.WriteAllText(CFG, novo);
		}
	}

#if !DESINSTALADOR
	// ---------- instalar ----------
	void Instalar() {
		log.Clear();
		string bg = txtBG.Text.Trim().TrimEnd('\\'), si = txtSI.Text.Trim().TrimEnd('\\'), destino = txtDestino.Text.Trim().TrimEnd('\\');
		if (bg == "" && si == "") throw new Exception("Escolha a pasta do Black Gate, a do Serpent Isle ou as duas.");
		if (bg != "" && !EhBG(bg))
			throw new Exception(EhSI(bg) ? "A pasta do Black Gate é do Serpent Isle. Troque as pastas de lugar."
				: "A pasta do Black Gate não parece ser do Ultima VII: The Black Gate (falta STATIC\\USECODE ou STATIC\\ENDGAME.DAT).");
		if (si != "" && !EhSI(si))
			throw new Exception(EhBG(si) ? "A pasta do Serpent Isle é do Black Gate. Troque as pastas de lugar."
				: "A pasta do Serpent Isle não parece ser do Ultima VII Parte 2 (falta STATIC\\USECODE ou STATIC\\SISPEECH.SPC).");
		if (destino == "") throw new Exception("Escolha a pasta onde instalar o " + NOME + ".");
		if (bg != "" && destino.Equals(bg, StringComparison.OrdinalIgnoreCase) || si != "" && destino.Equals(si, StringComparison.OrdinalIgnoreCase))
			throw new Exception("Escolha para o " + NOME + " uma pasta diferente da pasta do jogo.");

		string regAntigo = Path.Combine(destino, "instalacao.txt");
		var anteriores = File.Exists(regAntigo) ? File.ReadAllLines(regAntigo) : new string[0];
		var jaNossos = new HashSet<string>(anteriores.Where(l => l.StartsWith("patch=")).Select(l => l.Substring(6)), StringComparer.OrdinalIgnoreCase);
		var registro = new List<string>();
		registro.AddRange(anteriores.Where(l => l.StartsWith("backup=")).Distinct());
		// arquivos de dublagem postos antes no patch continuam registrados (para a desinstalacao)
		registro.AddRange(anteriores.Where(l => l.StartsWith("patch=") && File.Exists(l.Substring(6))));

		Directory.CreateDirectory(destino);
		using (var zip = new ZipArchive(Recurso("pacote.zip"), ZipArchiveMode.Read)) {
			// 1. traducao na pasta patch de cada jogo
			if (bg != "") Copiar(zip.Entries, "patch_bg/", Path.Combine(bg, "patch"), "Black Gate", jaNossos, registro);
			if (si != "") Copiar(zip.Entries, "patch_si/", Path.Combine(si, "patch"), "Serpent Isle", jaNossos, registro);
			// 2. o Relit PtBr completo
			Escrever("Copiando o " + NOME + " (com os mapas do F3, isso leva um tempo)...");
			int c = Extrair(zip.Entries.Where(x => x.FullName.StartsWith("relit/") && x.Name != ""), "relit/", destino);
			Escrever(NOME + " instalado em " + destino + " (" + c + " arquivos).");
			using (var s = Recurso("desinstalar.exe")) using (var f = File.Create(Path.Combine(destino, "Desinstalar.exe"))) s.CopyTo(f);
		}

		// 3. dublagem (opcional, dos .zip ao lado do instalador)
		string vozBG = null, vozSI = null;
		if (bg != "" && chkDubBG.Checked) vozBG = Dublagem("Dublagem_BG.zip", "blackgate", bg, "Black Gate", destino, jaNossos, registro);
		if (si != "" && chkDubSI.Checked) vozSI = Dublagem("Dublagem_SI.zip", "serpentisle", si, "Serpent Isle", destino, jaNossos, registro);

		// 4. configuracao: pastas dos jogos, voz + legenda e a dublagem
		ConfigurarExult(bg, si, chkLegenda.Checked, vozBG, vozSI);

		string exe = Path.Combine(destino, "Exult.exe");
		if (!teste) {
			// 5. menu Iniciar e area de trabalho
			Atalho(Path.Combine(MENU, NOME + ".lnk"), exe, destino, exe, "Ultima VII em português, dublado (Britannia Relit)");
			Atalho(Path.Combine(MENU, "Desinstalar " + NOME + ".lnk"), Path.Combine(destino, "Desinstalar.exe"), destino, exe, "Remove o Relit PtBr e a tradução");
			Escrever("Menu Iniciar: pasta \"" + NOME + "\".");
			if (chkAtalho.Checked) {
				Atalho(ATALHO, exe, destino, exe, "Ultima VII em português, dublado (Britannia Relit)");
				registro.Add("atalho=" + ATALHO);
				Escrever("Atalho \"" + NOME + "\" criado na área de trabalho.");
			}
			// 6. "Aplicativos instalados" do Windows
			long kb = Directory.GetFiles(destino, "*", SearchOption.AllDirectories).Sum(f => new FileInfo(f).Length) / 1024;
			using (var k = Registry.LocalMachine.CreateSubKey(CHAVE)) {
				k.SetValue("DisplayName", NOME + " - Ultima VII em português");
				k.SetValue("DisplayVersion", VERSAO);
				k.SetValue("Publisher", "Vinoni");
				k.SetValue("DisplayIcon", exe);
				k.SetValue("InstallLocation", destino);
				k.SetValue("UninstallString", "\"" + Path.Combine(destino, "Desinstalar.exe") + "\"");
				k.SetValue("HelpLink", "mailto:vinicius@andrioni.com.br");
				k.SetValue("InstallDate", DateTime.Now.ToString("yyyyMMdd"));
				k.SetValue("EstimatedSize", (int)kb, RegistryValueKind.DWord);
				k.SetValue("NoModify", 1, RegistryValueKind.DWord);
				k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
			}
			Escrever("Registrado em \"Aplicativos instalados\" do Windows.");
		}

		File.WriteAllLines(Path.Combine(destino, "instalacao.txt"), registro.Distinct(), Encoding.UTF8);
		Escrever("");
		Escrever("Pronto! Abra pelo atalho \"" + NOME + "\" e escolha Forge of Virtue ou Serpent Isle.");
		Escrever("Os saves continuam os mesmos do Exult.");
		string aviso = falhas.Count > 0 ? "\n\nA dublagem de " + string.Join(" e ", falhas) + " não pôde ser baixada; veja o registro na janela." : "";
		if (!teste) MessageBox.Show(this, "Instalação concluída." + aviso + "\n\nAbra pelo atalho \"" + NOME + "\".", NOME, MessageBoxButtons.OK, falhas.Count > 0 ? MessageBoxIcon.Warning : MessageBoxIcon.Information);
	}

	// Extrai as entradas (sem o prefixo) para a pasta, mostrando o andamento.
	int Extrair(IEnumerable<ZipArchiveEntry> entradas, string prefixo, string pasta) {
		var lista = entradas.ToList(); int c = 0;
		foreach (var e in lista) {
			string alvo = Path.Combine(pasta, e.FullName.Substring(prefixo.Length).Replace('/', '\\'));
			Directory.CreateDirectory(Path.GetDirectoryName(alvo));
			e.ExtractToFile(alvo, true); c++;
			if (c % 500 == 0) Escrever("  " + c + " de " + lista.Count + " arquivos...");
		}
		return c;
	}

	// Copia arquivos para a pasta patch de um jogo, guardando antes os que ja existiam (e nao sao desta instalacao).
	void Copiar(IEnumerable<ZipArchiveEntry> entradas, string prefixo, string patch, string nome, HashSet<string> jaNossos, List<string> registro) {
		Directory.CreateDirectory(patch);
		string backup = Path.Combine(patch, "_antes_relit_ptbr_" + DateTime.Now.ToString("yyyyMMdd_HHmmss"));
		int n = 0, guardados = 0;
		foreach (var e in entradas.Where(x => x.FullName.StartsWith(prefixo) && x.Name != "")) {
			string alvo = Path.Combine(patch, e.Name);
			if (File.Exists(alvo) && !jaNossos.Contains(alvo)) {
				Directory.CreateDirectory(backup);
				File.Copy(alvo, Path.Combine(backup, e.Name), true); guardados++;
			}
			e.ExtractToFile(alvo, true); n++;
			registro.Add("patch=" + alvo);
		}
		if (guardados > 0) { registro.Add("backup=" + backup); Escrever(nome + ": " + guardados + " arquivo(s) que já existiam em patch foram guardados em " + backup); }
		if (n > 0) Escrever(nome + ": " + n + " arquivos copiados para " + patch);
	}

	// Dublagem de um jogo: falas para <Relit>\data\voice\<jogo>, falas do proprio jogo para <jogo>\patch.
	string Dublagem(string arqZip, string titulo, string jogo, string nome, string destino, HashSet<string> jaNossos, List<string> registro) {
		string caminho = Path.Combine(AO_LADO, arqZip), baixado = null;
		if (!File.Exists(caminho)) {
			baixado = caminho = Path.Combine(Path.GetTempPath(), "RelitPtBr_" + arqZip);
			try { Baixar(DublagemInfo.Url(arqZip), caminho, DublagemInfo.Tamanho(arqZip), DublagemInfo.Sha256(arqZip), nome); }
			catch (Exception ex) {
				try { File.Delete(caminho); } catch { }
				Escrever("ERRO ao baixar a dublagem do " + nome + ": " + ex.Message);
				Escrever("A dublagem do " + nome + " não foi instalada. Rode o instalador de novo para tentar outra vez, ou baixe");
				Escrever(arqZip + " de " + DublagemInfo.PAGINA + " e deixe ao lado do instalador.");
				falhas.Add(nome);
				return null;
			}
		}
		try {
			Escrever("Instalando a dublagem do " + nome + "...");
			string vozes = Path.Combine(destino, "data", "voice", titulo);
			using (var zip = ZipFile.OpenRead(caminho)) {
				int c = Extrair(zip.Entries.Where(x => x.FullName.StartsWith("voice/") && x.Name != ""), "voice/", vozes);
				Escrever(nome + ": " + c + " falas dubladas em " + vozes);
				Copiar(zip.Entries, "patch/", Path.Combine(jogo, "patch"), nome + " (dublagem)", jaNossos, registro);
			}
			return vozes;
		} finally {
			if (baixado != null) try { File.Delete(baixado); } catch { }
		}
	}

	List<string> falhas = new List<string>();

	// Baixa um arquivo grande mostrando o andamento e confere tamanho e SHA-256 (gravados no instalador).
	void Baixar(string url, string arq, long tamanho, string sha, string nome) {
		Escrever("Baixando a dublagem do " + nome + " (" + tamanho / 1048576 + " MB) de " + url);
		ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072;    // TLS 1.2 (o GitHub exige)
		var req = (HttpWebRequest)WebRequest.Create(url);
		req.UserAgent = "RelitPtBr-Instalador/" + VERSAO; req.AllowAutoRedirect = true; req.Timeout = 60000; req.ReadWriteTimeout = 120000;
		long total = 0; int ultimo = -1; var t0 = DateTime.Now; string calc;
		using (var resp = req.GetResponse()) using (var s = resp.GetResponseStream()) using (var f = File.Create(arq)) using (var h = SHA256.Create()) {
			var buf = new byte[1 << 20]; int n;
			while ((n = s.Read(buf, 0, buf.Length)) > 0) {
				f.Write(buf, 0, n); h.TransformBlock(buf, 0, n, null, 0); total += n;
				int pct = (int)(total * 100 / Math.Max(1, tamanho));
				if (pct / 5 != ultimo) {
					ultimo = pct / 5;
					double seg = Math.Max(1, (DateTime.Now - t0).TotalSeconds);
					Escrever(string.Format("  {0}% ({1} de {2} MB, {3:0.0} MB/s)", pct, total / 1048576, tamanho / 1048576, total / 1048576.0 / seg));
				} else Application.DoEvents();
			}
			h.TransformFinalBlock(new byte[0], 0, 0);
			calc = BitConverter.ToString(h.Hash).Replace("-", "").ToLowerInvariant();
		}
		if (total != tamanho) throw new Exception("o download veio incompleto (" + total + " de " + tamanho + " bytes)");
		if (calc != sha) throw new Exception("o arquivo baixado não confere (SHA-256 diferente)");
		Escrever("Download conferido.");
	}
#else
	void Instalar() { }
#endif

	// ---------- desinstalar ----------
	void Desinstalar() {
		log.Clear();
		string destino = txtDestino.Text.Trim().TrimEnd('\\');
		string reg = Path.Combine(destino, "instalacao.txt");
		if (!File.Exists(reg)) { Escrever("Nada para desinstalar (não achei " + reg + ")."); return; }
		if (!Pergunta("Remover o " + NOME + ", a tradução e a dublagem dos jogos?\nOs saves não são apagados.")) { Escrever("Nada foi removido."); return; }
		var linhas = File.ReadAllLines(reg);
		var backups = linhas.Where(l => l.StartsWith("backup=")).Select(l => l.Substring(7)).ToList();
		int n = 0, devolvidos = 0;
		foreach (var l in linhas.Where(x => x.StartsWith("patch="))) {
			string arq = l.Substring(6);
			if (File.Exists(arq)) { File.Delete(arq); n++; }
			string pasta = Path.GetDirectoryName(arq);
			foreach (var b in backups.Where(x => Path.GetDirectoryName(x).Equals(pasta, StringComparison.OrdinalIgnoreCase)).Reverse()) {
				string antes = Path.Combine(b, Path.GetFileName(arq));
				if (File.Exists(antes)) { File.Copy(antes, arq, true); devolvidos++; break; }
			}
		}
		Escrever(n + " arquivos da tradução removidos das pastas patch" + (devolvidos > 0 ? " (" + devolvidos + " que existiam antes foram devolvidos)" : "") + ".");
		foreach (var l in linhas.Where(x => x.StartsWith("atalho="))) if (File.Exists(l.Substring(7))) File.Delete(l.Substring(7));
		if (File.Exists(ATALHO)) File.Delete(ATALHO);
		if (Directory.Exists(MENU)) Directory.Delete(MENU, true);
		Escrever("Atalhos removidos.");
		try { Registry.LocalMachine.DeleteSubKeyTree(CHAVE, false); } catch { }
		bool dentro = Application.ExecutablePath.StartsWith(destino + "\\", StringComparison.OrdinalIgnoreCase);
		foreach (var arq in Directory.GetFiles(destino, "*", SearchOption.AllDirectories))
			if (!arq.Equals(Application.ExecutablePath, StringComparison.OrdinalIgnoreCase)) try { File.Delete(arq); } catch { }
		if (dentro) Process.Start(new ProcessStartInfo("cmd.exe", "/c ping 127.0.0.1 -n 3 >nul & rmdir /s /q \"" + destino + "\"") { CreateNoWindow = true, UseShellExecute = false });
		else try { Directory.Delete(destino, true); } catch { }
		Escrever(NOME + " removido de " + destino);
		if (File.Exists(CFG + ".antes_relit_ptbr")) Escrever("A configuração foi mantida (cópia anterior em exult.cfg.antes_relit_ptbr).");
		Escrever("Desinstalado.");
		MessageBox.Show(this, NOME + " desinstalado.", NOME, MessageBoxButtons.OK, MessageBoxIcon.Information);
#if DESINSTALADOR
		Close();
#endif
	}
}
