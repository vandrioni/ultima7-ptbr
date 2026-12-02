// Instalador da traducao do Ultima VII (The Black Gate + Forge of Virtue e Serpent Isle + The Silver Seed)
// para portugues do Brasil, com o Exult PtBr (Exult 1.12.1 compilado com a interface em portugues).
// Os arquivos vem embutidos no proprio .exe (recurso "pacote.zip", gerado pelo u7instalador.ps1):
//   exult/     o Exult PtBr completo (Exult_pt.exe, DLLs, data, documentacao, codigo das alteracoes)
//   patch_bg/  traducao do Black Gate (vai para <pasta do jogo>\patch)
//   patch_si/  traducao do Serpent Isle (vai para <pasta do jogo>\patch)
// Instala como um programa normal do Windows (pede administrador):
// - Exult PtBr em C:\Program Files\Exult PtBr (ou outra pasta escolhida), com Desinstalar.exe;
// - entrada em "Aplicativos instalados" do Windows, menu Iniciar e atalho na area de trabalho;
// - patch\* na pasta de cada jogo escolhido (guarda antes os arquivos que ja existiam com o mesmo nome);
// - exult.cfg (fica em %LOCALAPPDATA%\Exult, como no Exult): pastas dos jogos e voz + legenda.
// O mesmo codigo, compilado com /define:DESINSTALADOR e sem o pacote, vira o Desinstalar.exe.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

#if DESINSTALADOR
[assembly: AssemblyTitle("Desinstalar Exult PtBr")]
#else
[assembly: AssemblyTitle("Instalador Exult PtBr")]
#endif
[assembly: AssemblyProduct("Exult PtBr - Ultima VII em portugues (Vinoni)")]
[assembly: AssemblyVersion("2.0.0.0")]

static class Programa {
	[STAThread]
	static void Main() {
		Application.EnableVisualStyles();
		Application.SetCompatibleTextRenderingDefault(false);
		Application.Run(new Janela());
	}
}

class Janela : Form {
	const string NOME = "Exult PtBr", VERSAO = "2.0";
	const string CHAVE = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\ExultPtBr";
	static readonly string PADRAO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), NOME);
	static readonly string ANTIGA = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", NOME);
	static readonly string CFG = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Exult", "exult.cfg");
	static readonly string ATALHO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), NOME + ".lnk");
	static readonly string MENU = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms), NOME);

	TextBox txtBG = new TextBox(), txtSI = new TextBox(), txtDestino = new TextBox(), log = new TextBox();
	CheckBox chkLegenda = new CheckBox(), chkAtalho = new CheckBox(), chkExult = new CheckBox();
	Button btInstalar = new Button(), btDesinstalar = new Button();

	public Janela() {
		Text = NOME + " - Ultima VII em português";
		try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
		ClientSize = new Size(620, 546);
		FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
		StartPosition = FormStartPosition.CenterScreen;
		Font = new Font("Segoe UI", 9f);

		var titulo = new Label { Text = "Ultima VII: The Black Gate + Forge of Virtue e Serpent Isle + The Silver Seed\nTradução para o português do Brasil - Vinoni v" + VERSAO, Location = new Point(14, 10), Size = new Size(590, 40), Font = new Font("Segoe UI", 10f, FontStyle.Bold) };
		Controls.Add(titulo);
		var aviso = new Label { Text = "Deixe em branco a pasta do jogo que você não tem.", Location = new Point(14, 56), Size = new Size(590, 20) };
		Controls.Add(aviso);

		Linha("Pasta do Black Gate (a que tem a pasta STATIC):", txtBG, 80);
		Linha("Pasta do Serpent Isle (a que tem a pasta STATIC):", txtSI, 134);
		Linha("Instalar o Exult PtBr em:", txtDestino, 188);

		chkExult.Text = "Instalar também o Exult PtBr (recomendado)";
		chkExult.Location = new Point(14, 238); chkExult.Size = new Size(590, 22); chkExult.Checked = true;
		chkExult.CheckedChanged += (s, e) => {
			// ao desmarcar, avisa o que se perde; se a pessoa desistir, volta a marcar
			if (!chkExult.Checked && !Pergunta("Sem o Exult PtBr, só a tradução dos jogos é instalada e você usa o seu Exult.\n\n" +
				"Você perde:\n" +
				"- as telas do próprio Exult em português (menu, opções, salvar e abrir, créditos);\n" +
				"- a legenda das serpentes junto com a voz: ela só aparece depois de um clique.\n\n" +
				"Instalar sem o Exult PtBr?", 170, 560)) {
				chkExult.Checked = true;
				return;
			}
			chkAtalho.Enabled = chkExult.Checked;
			Escrever(chkExult.Checked ? "O Exult PtBr será instalado." : "Só a tradução dos jogos será instalada (sem o Exult PtBr).");
		};
		Controls.Add(chkExult);

		chkLegenda.Text = "Ligar voz + legenda no Exult (as falas do Guardião e das serpentes aparecem escritas)";
		chkLegenda.Location = new Point(14, 260); chkLegenda.Size = new Size(590, 22); chkLegenda.Checked = true;
		chkAtalho.Text = "Criar o atalho \"" + NOME + "\" na área de trabalho";
		chkAtalho.Location = new Point(14, 282); chkAtalho.Size = new Size(590, 22); chkAtalho.Checked = true;
		Controls.Add(chkLegenda); Controls.Add(chkAtalho);

		btInstalar.Text = "Instalar"; btInstalar.Location = new Point(14, 310); btInstalar.Size = new Size(120, 30);
		btDesinstalar.Text = "Desinstalar"; btDesinstalar.Location = new Point(144, 310); btDesinstalar.Size = new Size(120, 30);
		var btSair = new Button { Text = "Sair", Location = new Point(484, 310), Size = new Size(120, 30) };
		btInstalar.Click += (s, e) => Executar(Instalar);
		btDesinstalar.Click += (s, e) => Executar(Desinstalar);
		btSair.Click += (s, e) => Close();
		Controls.Add(btInstalar); Controls.Add(btDesinstalar); Controls.Add(btSair);

		log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical;
		log.Location = new Point(14, 350); log.Size = new Size(590, 182); log.BackColor = SystemColors.Window;
		Controls.Add(log);
		ColunaEsquerda();

		string instalado = PastaInstalada();
		txtBG.Text = AcharJogo("blackgate");
		txtSI.Text = AcharJogo("serpentisle");
		txtDestino.Text = instalado ?? PADRAO;
#if DESINSTALADOR
		// Desinstalar.exe: so desinstala (chamado por "Aplicativos instalados" ou pelo menu Iniciar)
		foreach (Control c in Controls) if (c != log && c != btSair && !(c is Panel) && c != titulo) c.Enabled = false;
		Shown += (s, e) => { Executar(Desinstalar); };
#else
		Escrever("Confira as pastas dos jogos e clique em Instalar.");
		Escrever("O " + NOME + " já traz o Exult 1.12.1: não é preciso ter o Exult instalado.");
		Escrever("Quem já usa outro Exult pode desmarcar \"Instalar também o Exult PtBr\": aí só a tradução dos jogos é instalada,");
		Escrever("mas as telas do Exult ficam em inglês e a legenda das serpentes só aparece depois de um clique.");
		if (instalado != null) Escrever("O " + NOME + " já está instalado em " + instalado + ". Instalar de novo atualiza os arquivos.");
#endif
	}

	// Coluna da esquerda: ankh do Exult em portugues, nome e e-mail de contato. O resto da janela vai para a direita.
	void ColunaEsquerda() {
		const int L = 176, W = L - 8;
		ClientSize = new Size(ClientSize.Width + L, ClientSize.Height);
		foreach (Control c in Controls) c.Left += L;
		var lado = new Panel { Location = new Point(0, 0), Size = new Size(W, ClientSize.Height), BackColor = Color.FromArgb(16, 32, 64) };
		var img = new PictureBox { SizeMode = PictureBoxSizeMode.Zoom, Location = new Point(14, 28), Size = new Size(W - 28, W - 28), BackColor = Color.Transparent };
		try { img.Image = Image.FromStream(Recurso("icone.png")); } catch { }
		var nome = new Label { Text = NOME, ForeColor = Color.White, Font = new Font("Segoe UI", 13f, FontStyle.Bold), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, W + 6), Size = new Size(W, 30) };
		var sub = new Label { Text = "Ultima VII\nem português\nversão " + VERSAO, ForeColor = Color.FromArgb(190, 205, 230), TextAlign = ContentAlignment.TopCenter, Location = new Point(0, W + 38), Size = new Size(W, 56) };
		var contato = new Label { Text = "Contato", ForeColor = Color.FromArgb(190, 205, 230), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, ClientSize.Height - 58), Size = new Size(W, 20) };
		var email = new LinkLabel { Text = "vinicius@andrioni.com.br", Font = new Font("Segoe UI", 8.25f), TextAlign = ContentAlignment.MiddleCenter, Location = new Point(0, ClientSize.Height - 38), Size = new Size(W, 20),
			LinkColor = Color.FromArgb(255, 210, 0), ActiveLinkColor = Color.White, VisitedLinkColor = Color.FromArgb(255, 210, 0), LinkBehavior = LinkBehavior.HoverUnderline };
		email.LinkClicked += (s, e) => { try { Process.Start("mailto:vinicius@andrioni.com.br"); } catch { } };
		lado.Controls.Add(img); lado.Controls.Add(nome); lado.Controls.Add(sub); lado.Controls.Add(contato); lado.Controls.Add(email);
		Controls.Add(lado);
	}

	Button Linha(string rotulo, TextBox caixa, int y) {
		var lbl = new Label { Text = rotulo, Location = new Point(14, y), Size = new Size(590, 18) };
		Controls.Add(lbl);
		caixa.Location = new Point(14, y + 20); caixa.Size = new Size(490, 23);
		var bt = new Button { Text = "Procurar...", Location = new Point(510, y + 19), Size = new Size(94, 25) };
		bt.Click += (s, e) => {
			using (var d = new FolderBrowserDialog { SelectedPath = caixa.Text, Description = rotulo }) if (d.ShowDialog(this) == DialogResult.OK) caixa.Text = d.SelectedPath;
		};
		Controls.Add(caixa); Controls.Add(bt);
		return bt;
	}

	void Escrever(string s) { log.AppendText(s + Environment.NewLine); log.Refresh(); }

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
		catch (Exception ex) { Escrever("ERRO: " + ex.Message); MessageBox.Show(this, ex.Message, "Erro", MessageBoxButtons.OK, MessageBoxIcon.Error); }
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

	// Pasta de um jogo no exult.cfg (<blackgate> ou <serpentisle>).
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

	// ---------- recursos embutidos ----------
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
	// O exult.cfg diz ao Exult onde estao os jogos. Quem nao tem o Exult ainda nao tem esse arquivo: cria um minimo
	// (o Exult completa o resto ao abrir). Quem tem: confere as pastas dos jogos e liga voz + legenda.
	void ConfigurarExult(string bg, string si, bool legenda) {
		string t = File.Exists(CFG) ? File.ReadAllText(CFG) : "<config>\r\n</config>\r\n", novo = t;
		if (bg != "") novo = PastaDoJogo(novo, "blackgate", bg, "Black Gate");
		if (si != "") novo = PastaDoJogo(novo, "serpentisle", si, "Serpent Isle");
		if (legenda) {
			int s = novo.IndexOf("<speech>"), e = s < 0 ? -1 : novo.IndexOf("</speech>", s);
			if (s >= 0 && e > s) {
				string bloco = novo.Substring(s, e - s);
				int p = bloco.IndexOf("<with_subs>"), q = bloco.IndexOf("</with_subs>");
				string blocoNovo = (p >= 0 && q > p) ? bloco.Substring(0, p) + "<with_subs>yes" + bloco.Substring(q) : bloco.Replace("<speech>", "<speech>\r\n      <with_subs>yes</with_subs>");
				if (blocoNovo != bloco) { novo = novo.Substring(0, s) + blocoNovo + novo.Substring(e); Escrever("Voz + legenda ligado."); }
				else Escrever("Voz + legenda já estava ligado.");
			} else {
				int au = novo.IndexOf("<audio>");
				string sp = "\r\n    <speech>\r\n      <enabled>yes</enabled>\r\n      <with_subs>yes</with_subs>\r\n    </speech>";
				novo = au >= 0 ? novo.Insert(au + 7, sp) : novo.Replace("</config>", "  <audio>" + sp + "\r\n  </audio>\r\n</config>");
				Escrever("Voz + legenda ligado.");
			}
		}
		if (novo != t) {
			Directory.CreateDirectory(Path.GetDirectoryName(CFG));
			if (File.Exists(CFG) && !File.Exists(CFG + ".antes_ptbr")) { File.Copy(CFG, CFG + ".antes_ptbr"); Escrever("(cópia da configuração anterior em exult.cfg.antes_ptbr)"); }
			File.WriteAllText(CFG, novo);
		}
	}

	string PastaDoJogo(string cfg, string tag, string pasta, string nome) {
		int a = cfg.IndexOf("<" + tag + ">"), b = a < 0 ? -1 : cfg.IndexOf("</" + tag + ">", a);
		if (a >= 0 && b > a) {
			string bloco = cfg.Substring(a, b - a);
			int p = bloco.IndexOf("<path>"), q = bloco.IndexOf("</path>");
			string blocoNovo = (p >= 0 && q > p) ? bloco.Substring(0, p + 6) + pasta + bloco.Substring(q) : bloco.Replace("<" + tag + ">", "<" + tag + ">\r\n        <path>" + pasta + "</path>");
			if (blocoNovo != bloco) { Escrever("Pasta do " + nome + " no Exult: " + pasta); return cfg.Substring(0, a) + blocoNovo + cfg.Substring(b); }
			return cfg;
		}
		string jogo = "      <" + tag + ">\r\n        <path>" + pasta + "</path>\r\n      </" + tag + ">";
		Escrever("Pasta do " + nome + " acrescentada na configuração do Exult: " + pasta);
		int g = cfg.IndexOf("<game>");
		if (g >= 0) return cfg.Insert(g + 6, "\r\n" + jogo);
		int d = cfg.IndexOf("<disk>");
		if (d >= 0) return cfg.Insert(d + 6, "\r\n    <game>\r\n" + jogo + "\r\n    </game>");
		return cfg.Replace("<config>", "<config>\r\n  <disk>\r\n    <game>\r\n" + jogo + "\r\n    </game>\r\n  </disk>");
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

		// instalacao anterior (para nao guardar como "antigos" os arquivos que ja sao desta traducao)
		string regAntigo = Path.Combine(destino, "instalacao.txt");
		if (!File.Exists(regAntigo) && File.Exists(Path.Combine(ANTIGA, "instalacao.txt"))) regAntigo = Path.Combine(ANTIGA, "instalacao.txt");
		var anteriores = File.Exists(regAntigo) ? File.ReadAllLines(regAntigo) : new string[0];
		var jaNossos = new HashSet<string>(anteriores.Where(l => l.StartsWith("patch=")).Select(l => l.Substring(6)), StringComparer.OrdinalIgnoreCase);
		var registro = new List<string>();
		// backups de instalacoes anteriores continuam valendo para a desinstalacao
		registro.AddRange(anteriores.Where(l => l.StartsWith("backup=")).Distinct());

		bool comExult = chkExult.Checked;
		Directory.CreateDirectory(destino);
		using (var zip = new ZipArchive(Recurso("pacote.zip"), ZipArchiveMode.Read)) {
			// 1. traducao na pasta patch de cada jogo
			if (bg != "") Traduzir(zip, "patch_bg/", bg, "Black Gate", jaNossos, registro);
			if (si != "") Traduzir(zip, "patch_si/", si, "Serpent Isle", jaNossos, registro);

			// 2. Exult PtBr completo (ou so o icone, para o desinstalador, quando a pessoa usa outro Exult)
			int c = 0;
			foreach (var e in zip.Entries.Where(x => x.FullName.StartsWith("exult/") && x.Name != "")) {
				if (!comExult && e.Name != "Exult_pt.ico") continue;
				string alvo = Path.Combine(destino, e.FullName.Substring(6).Replace('/', '\\'));
				Directory.CreateDirectory(Path.GetDirectoryName(alvo));
				e.ExtractToFile(alvo, true); c++;
			}
			// arquivos do Exult PtBr antigo (executavel alterado, 1.0) que nao servem mais
			foreach (var velho in new[] { @"codigo_das_alteracoes\u7exe.mjs", @"data\exult.flx" }) {
				string p = Path.Combine(destino, velho);
				if (File.Exists(p)) try { File.Delete(p); } catch { }
			}
			string exultVelho = Path.Combine(destino, "codigo_das_alteracoes", "exult");
			if (Directory.Exists(exultVelho)) try { Directory.Delete(exultVelho, true); } catch { }
			if (comExult) Escrever(NOME + " instalado em " + destino + " (" + c + " arquivos)");
			else Escrever("Exult PtBr não instalado: só a tradução dos jogos (desinstalador em " + destino + ").");
			// desinstalador
			using (var s = Recurso("desinstalar.exe")) using (var f = File.Create(Path.Combine(destino, "Desinstalar.exe"))) s.CopyTo(f);
		}

		// 3. configuracao do Exult: pastas dos jogos e voz + legenda
		ConfigurarExult(bg, si, chkLegenda.Checked);

		// 4. menu Iniciar e area de trabalho
		string icone = Path.Combine(destino, "Exult_pt.ico"), exe = Path.Combine(destino, "Exult_pt.exe");
		if (comExult) Atalho(Path.Combine(MENU, NOME + ".lnk"), exe, destino, icone, "Ultima VII em português (Exult PtBr)");
		Atalho(Path.Combine(MENU, "Desinstalar " + NOME + ".lnk"), Path.Combine(destino, "Desinstalar.exe"), destino, icone, "Remove o Exult PtBr e a tradução");
		Escrever("Menu Iniciar: pasta \"" + NOME + "\".");
		if (comExult && chkAtalho.Checked) {
			Atalho(ATALHO, exe, destino, icone, "Ultima VII em português (Exult PtBr)");
			registro.Add("atalho=" + ATALHO);
			Escrever("Atalho \"" + NOME + "\" criado na área de trabalho.");
		}

		// 5. instalacao antiga (versao anterior do instalador, em AppData): sai, ja que agora fica em "destino"
		if (!ANTIGA.Equals(destino, StringComparison.OrdinalIgnoreCase) && File.Exists(Path.Combine(ANTIGA, "instalacao.txt"))) {
			foreach (var l in File.ReadAllLines(Path.Combine(ANTIGA, "instalacao.txt")).Where(x => x.StartsWith("atalho=")))
				if (File.Exists(l.Substring(7)) && !l.Substring(7).Equals(ATALHO, StringComparison.OrdinalIgnoreCase)) File.Delete(l.Substring(7));
			try { Directory.Delete(ANTIGA, true); Escrever("Instalação antiga removida de " + ANTIGA); } catch { }
		}

		// 6. "Aplicativos instalados" do Windows
		long kb = Directory.GetFiles(destino, "*", SearchOption.AllDirectories).Sum(f => new FileInfo(f).Length) / 1024;
		using (var k = Registry.LocalMachine.CreateSubKey(CHAVE)) {
			k.SetValue("DisplayName", NOME + " - Ultima VII em português");
			k.SetValue("DisplayVersion", VERSAO);
			k.SetValue("Publisher", "Vinoni");
			k.SetValue("DisplayIcon", icone);
			k.SetValue("InstallLocation", destino);
			k.SetValue("UninstallString", "\"" + Path.Combine(destino, "Desinstalar.exe") + "\"");
			k.SetValue("HelpLink", "mailto:vinicius@andrioni.com.br");
			k.SetValue("InstallDate", DateTime.Now.ToString("yyyyMMdd"));
			k.SetValue("EstimatedSize", (int)kb, RegistryValueKind.DWord);
			k.SetValue("NoModify", 1, RegistryValueKind.DWord);
			k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
		}
		Escrever("Registrado em \"Aplicativos instalados\" do Windows.");

		File.WriteAllLines(Path.Combine(destino, "instalacao.txt"), registro, Encoding.UTF8);
		Escrever("");
		Escrever(comExult ? "Pronto! Abra pelo atalho \"" + NOME + "\" e escolha Forge of Virtue ou Serpent Isle."
			: "Pronto! Abra o seu Exult e escolha Forge of Virtue ou Serpent Isle (as telas do Exult ficam em inglês).");
		Escrever("Os saves continuam os mesmos do Exult normal.");
		MessageBox.Show(this, "Tradução instalada." + (comExult ? "\n\nAbra pelo atalho \"" + NOME + "\"." : ""), NOME, MessageBoxButtons.OK, MessageBoxIcon.Information);
	}

	// Copia os arquivos de um jogo para <jogo>\patch, guardando antes os que ja existiam (e nao sao desta traducao).
	void Traduzir(ZipArchive zip, string prefixo, string jogo, string nome, HashSet<string> jaNossos, List<string> registro) {
		string patch = Path.Combine(jogo, "patch");
		Directory.CreateDirectory(patch);
		string backup = Path.Combine(patch, "_antes_ptbr_" + DateTime.Now.ToString("yyyyMMdd_HHmmss"));
		int n = 0, guardados = 0;
		foreach (var e in zip.Entries.Where(x => x.FullName.StartsWith(prefixo) && x.Name != "")) {
			string alvo = Path.Combine(patch, e.Name);
			if (File.Exists(alvo) && !jaNossos.Contains(alvo)) {
				Directory.CreateDirectory(backup);
				File.Copy(alvo, Path.Combine(backup, e.Name), true); guardados++;
			}
			e.ExtractToFile(alvo, true); n++;
			registro.Add("patch=" + alvo);
		}
		if (guardados > 0) { registro.Add("backup=" + backup); Escrever(nome + ": " + guardados + " arquivo(s) que já existiam em patch foram guardados em " + backup); }
		Escrever(nome + ": " + n + " arquivos da tradução copiados para " + patch);
	}
#else
	void Instalar() { }
#endif

	// ---------- desinstalar ----------
	void Desinstalar() {
		log.Clear();
		string destino = txtDestino.Text.Trim().TrimEnd('\\');
		string reg = Path.Combine(destino, "instalacao.txt");
		if (!File.Exists(reg) && File.Exists(Path.Combine(ANTIGA, "instalacao.txt"))) { destino = ANTIGA; reg = Path.Combine(ANTIGA, "instalacao.txt"); }
		if (!File.Exists(reg)) { Escrever("Nada para desinstalar (não achei " + reg + ")."); return; }
		if (!Pergunta("Remover o " + NOME + " e a tradução dos jogos?\nOs saves não são apagados.")) { Escrever("Nada foi removido."); return; }
		var linhas = File.ReadAllLines(reg);
		var backups = linhas.Where(l => l.StartsWith("backup=")).Select(l => l.Substring(7)).ToList();
		int n = 0, devolvidos = 0;
		foreach (var l in linhas.Where(x => x.StartsWith("patch="))) {
			string arq = l.Substring(6);
			if (File.Exists(arq)) { File.Delete(arq); n++; }
			// devolve o arquivo que existia antes, do backup da mesma pasta patch (o mais novo primeiro)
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
		// a pasta do programa: se este .exe esta dentro dela, apaga o resto agora e ela some logo depois que ele fechar
		bool dentro = Application.ExecutablePath.StartsWith(destino + "\\", StringComparison.OrdinalIgnoreCase);
		foreach (var arq in Directory.GetFiles(destino, "*", SearchOption.AllDirectories))
			if (!arq.Equals(Application.ExecutablePath, StringComparison.OrdinalIgnoreCase)) try { File.Delete(arq); } catch { }
		if (dentro) Process.Start(new ProcessStartInfo("cmd.exe", "/c ping 127.0.0.1 -n 3 >nul & rmdir /s /q \"" + destino + "\"") { CreateNoWindow = true, UseShellExecute = false });
		else try { Directory.Delete(destino, true); } catch { }
		Escrever(NOME + " removido de " + destino);
		if (File.Exists(CFG + ".antes_ptbr")) Escrever("A configuração do Exult foi mantida (cópia anterior em exult.cfg.antes_ptbr).");
		Escrever("Desinstalado.");
		MessageBox.Show(this, NOME + " desinstalado.", NOME, MessageBoxButtons.OK, MessageBoxIcon.Information);
#if DESINSTALADOR
		Close();
#endif
	}
}
