// Instalador da traducao do Ultima VII: The Black Gate + Forge of Virtue para o Exult 1.12.1.
// Os arquivos vem embutidos no proprio .exe (recurso "pacote.zip", gerado pelo u7instalador.ps1).
// Instala como um programa normal do Windows (pede administrador):
// - Exult PtBr em C:\Program Files\Exult PtBr (ou outra pasta escolhida), com Desinstalar.exe;
// - entrada em "Aplicativos instalados" do Windows, menu Iniciar e atalho na area de trabalho;
// - patch\* na pasta do jogo (guarda antes os arquivos que ja existiam com o mesmo nome);
// - exult.cfg (fica em %LOCALAPPDATA%\Exult, como no Exult): pasta do Black Gate e voz + legenda.
// Dois modos:
// - "so traduzir" (ja tem o Exult 1.12.1): o Exult PtBr e montado copiando o Exult instalado;
// - "completo" (nao tem o Exult): o Exult 1.12.1 vem dentro do instalador (pasta base/ do pacote, sem os
//   efeitos sonoros do Serpent Isle), com a licenca GPL e o codigo das alteracoes do Exult_pt.exe.
// O mesmo codigo, compilado com /define:DESINSTALADOR e sem o pacote, vira o Desinstalar.exe.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;
using Microsoft.Win32;

#if DESINSTALADOR
[assembly: AssemblyTitle("Desinstalar Exult PtBr")]
#else
[assembly: AssemblyTitle("Instalador Exult PtBr")]
#endif
[assembly: AssemblyProduct("Exult PtBr - Ultima VII em portugues (Vinoni)")]
[assembly: AssemblyVersion("1.0.0.0")]

static class Programa {
	[STAThread]
	static void Main() {
		Application.EnableVisualStyles();
		Application.SetCompatibleTextRenderingDefault(false);
		Application.Run(new Janela());
	}
}

class Janela : Form {
	const string NOME = "Exult PtBr", VERSAO = "1.0";
	const string CHAVE = @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\ExultPtBr";
	static readonly string PADRAO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), NOME);
	static readonly string ANTIGA = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", NOME);
	static readonly string CFG = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Exult", "exult.cfg");
	static readonly string ATALHO = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), NOME + ".lnk");
	static readonly string MENU = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms), NOME);

	TextBox txtJogo = new TextBox(), txtExult = new TextBox(), txtDestino = new TextBox(), log = new TextBox();
	CheckBox chkLegenda = new CheckBox(), chkAtalho = new CheckBox();
	Button btInstalar = new Button(), btDesinstalar = new Button();
	RadioButton rbSo = new RadioButton(), rbCompleto = new RadioButton();
	Label lblExult = new Label();
	Button btExult;

	public Janela() {
		Text = NOME + " - Ultima VII em português";
		try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { }
		ClientSize = new Size(620, 546);
		FormBorderStyle = FormBorderStyle.FixedDialog; MaximizeBox = false;
		StartPosition = FormStartPosition.CenterScreen;
		Font = new Font("Segoe UI", 9f);

		var titulo = new Label { Text = "Ultima VII: The Black Gate + Forge of Virtue\nTradução para o português do Brasil - Vinoni v" + VERSAO, Location = new Point(14, 10), Size = new Size(590, 40), Font = new Font("Segoe UI", 10f, FontStyle.Bold) };
		Controls.Add(titulo);

		rbSo.Text = "Já tenho o Exult 1.12.1 instalado: só traduzir";
		rbSo.Location = new Point(14, 56); rbSo.Size = new Size(590, 22);
		rbCompleto.Text = "Não tenho o Exult: instalação completa (Exult PtBr já incluído)";
		rbCompleto.Location = new Point(14, 78); rbCompleto.Size = new Size(590, 22);
		Controls.Add(rbSo); Controls.Add(rbCompleto);

		Linha("Pasta do jogo (a que tem a pasta STATIC):", txtJogo, 108);
		btExult = Linha("Pasta do Exult 1.12.1 instalado:", txtExult, 162, lblExult);
		Linha("Instalar o Exult PtBr em:", txtDestino, 216);

		chkLegenda.Text = "Ligar voz + legenda no Exult (as falas do Guardião aparecem escritas)";
		chkLegenda.Location = new Point(14, 270); chkLegenda.Size = new Size(590, 22); chkLegenda.Checked = true;
		chkAtalho.Text = "Criar o atalho \"" + NOME + "\" na área de trabalho";
		chkAtalho.Location = new Point(14, 294); chkAtalho.Size = new Size(590, 22); chkAtalho.Checked = true;
		Controls.Add(chkLegenda); Controls.Add(chkAtalho);

		btInstalar.Text = "Instalar"; btInstalar.Location = new Point(14, 326); btInstalar.Size = new Size(120, 30);
		btDesinstalar.Text = "Desinstalar"; btDesinstalar.Location = new Point(144, 326); btDesinstalar.Size = new Size(120, 30);
		var btSair = new Button { Text = "Sair", Location = new Point(484, 326), Size = new Size(120, 30) };
		btInstalar.Click += (s, e) => Executar(Instalar);
		btDesinstalar.Click += (s, e) => Executar(Desinstalar);
		btSair.Click += (s, e) => Close();
		Controls.Add(btInstalar); Controls.Add(btDesinstalar); Controls.Add(btSair);

		log.Multiline = true; log.ReadOnly = true; log.ScrollBars = ScrollBars.Vertical;
		log.Location = new Point(14, 366); log.Size = new Size(590, 166); log.BackColor = SystemColors.Window;
		Controls.Add(log);
		ColunaEsquerda();

		string instalado = PastaInstalada();
		txtJogo.Text = AcharJogo();
		txtExult.Text = AcharExult();
		txtDestino.Text = instalado ?? PADRAO;
#if DESINSTALADOR
		// Desinstalar.exe: so desinstala (chamado por "Aplicativos instalados" ou pelo menu Iniciar)
		foreach (Control c in Controls) if (c != log && c != btSair && !(c is Panel) && c != titulo) c.Enabled = false;
		Shown += (s, e) => { Executar(Desinstalar); };
#else
		// marca sozinho: com o Exult 1.12.1 no computador, "so traduzir"; sem ele, a instalacao completa
		bool tem = false;
		try { tem = txtExult.Text != "" && Hash(Path.Combine(txtExult.Text, "Exult.exe")) == HashExult(); } catch { }
		rbSo.Checked = tem; rbCompleto.Checked = !tem;
		rbSo.CheckedChanged += (s, e) => AtualizarModo(); AtualizarModo();
		Escrever(tem ? "Achei o Exult 1.12.1 neste computador." : "Não achei o Exult 1.12.1 neste computador: a instalação completa já traz o Exult.");
		Escrever("Confira as pastas e clique em Instalar.");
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

	void AtualizarModo() { txtExult.Enabled = btExult.Enabled = lblExult.Enabled = rbSo.Checked; }

	Button Linha(string rotulo, TextBox caixa, int y, Label lbl = null) {
		lbl = lbl ?? new Label();
		lbl.Text = rotulo; lbl.Location = new Point(14, y); lbl.Size = new Size(590, 18);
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
	bool Pergunta(string texto) {
		using (var f = new Form { Text = NOME, FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false, MinimizeBox = false, ShowInTaskbar = false, StartPosition = FormStartPosition.CenterParent, ClientSize = new Size(340, 110), Font = Font }) {
			f.Controls.Add(new Label { Text = texto, Location = new Point(14, 12), Size = new Size(312, 48) });
			var sim = new Button { Text = "Sim", DialogResult = DialogResult.Yes, Location = new Point(156, 70), Size = new Size(80, 28) };
			var nao = new Button { Text = "Não", DialogResult = DialogResult.No, Location = new Point(246, 70), Size = new Size(80, 28) };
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

	static string AcharJogo() {
		try {
			if (File.Exists(CFG)) {
				string t = File.ReadAllText(CFG);
				int a = t.IndexOf("<blackgate>"), b = a < 0 ? -1 : t.IndexOf("</blackgate>", a);
				if (a >= 0 && b > a) {
					string bloco = t.Substring(a, b - a);
					int p = bloco.IndexOf("<path>"), q = bloco.IndexOf("</path>");
					if (p >= 0 && q > p) return bloco.Substring(p + 6, q - p - 6).Trim();
				}
			}
		} catch { }
		return "";
	}

	static string AcharExult() {
		foreach (var raiz in new[] { Registry.LocalMachine, Registry.CurrentUser })
			foreach (var chave in new[] { @"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Exult_is1", @"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Exult_is1" })
				try {
					using (var k = raiz.OpenSubKey(chave)) {
						var v = k == null ? null : k.GetValue("InstallLocation") as string;
						if (!string.IsNullOrEmpty(v) && File.Exists(Path.Combine(v, "Exult.exe"))) return v.TrimEnd('\\');
					}
				} catch { }
		foreach (var p in new[] { @"C:\Program Files\Exult", @"C:\Program Files (x86)\Exult" })
			if (File.Exists(Path.Combine(p, "Exult.exe"))) return p;
		return "";
	}

	// ---------- recursos embutidos ----------
	static Stream Recurso(string nome) {
		var s = Assembly.GetExecutingAssembly().GetManifestResourceStream(nome);
		if (s == null) throw new Exception("recurso " + nome + " não encontrado no instalador");
		return s;
	}
	static string Hash(string arq) {
		using (var sha = SHA256.Create()) using (var f = File.OpenRead(arq))
			return BitConverter.ToString(sha.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
	}

	static string hashExult;
	static string HashExult() {
		if (hashExult == null) using (var r = new StreamReader(Recurso("exult_sha256.txt"))) hashExult = r.ReadToEnd().Trim();
		return hashExult;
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

	// O exult.cfg diz ao Exult onde esta o jogo. Quem nao tem o Exult ainda nao tem esse arquivo: cria um minimo
	// (o Exult completa o resto ao abrir). Quem tem: confere a pasta do Black Gate e liga voz + legenda.
	void ConfigurarExult(string jogo, bool legenda) {
		if (!File.Exists(CFG)) {
			Directory.CreateDirectory(Path.GetDirectoryName(CFG));
			var sb = new StringBuilder();
			sb.Append("<config>\r\n  <disk>\r\n    <game>\r\n      <blackgate>\r\n        <path>").Append(jogo).Append("</path>\r\n      </blackgate>\r\n    </game>\r\n  </disk>\r\n");
			if (legenda) sb.Append("  <audio>\r\n    <speech>\r\n      <enabled>yes</enabled>\r\n      <with_subs>yes</with_subs>\r\n    </speech>\r\n  </audio>\r\n");
			sb.Append("</config>\r\n");
			File.WriteAllText(CFG, sb.ToString());
			Escrever("Configuração do Exult criada (" + CFG + ") com a pasta do jogo" + (legenda ? " e voz + legenda." : "."));
			return;
		}
		string t = File.ReadAllText(CFG), novo = t;
		// pasta do Black Gate
		int a = novo.IndexOf("<blackgate>"), b = a < 0 ? -1 : novo.IndexOf("</blackgate>", a);
		if (a >= 0 && b > a) {
			string bloco = novo.Substring(a, b - a);
			int p = bloco.IndexOf("<path>"), q = bloco.IndexOf("</path>");
			string blocoNovo = (p >= 0 && q > p) ? bloco.Substring(0, p + 6) + jogo + bloco.Substring(q) : bloco.Replace("<blackgate>", "<blackgate>\r\n        <path>" + jogo + "</path>");
			if (blocoNovo != bloco) { novo = novo.Substring(0, a) + blocoNovo + novo.Substring(b); Escrever("Pasta do Black Gate no Exult: " + jogo); }
		} else {
			string bg = "      <blackgate>\r\n        <path>" + jogo + "</path>\r\n      </blackgate>\r\n";
			int g = novo.IndexOf("<game>");
			if (g >= 0) novo = novo.Insert(g + 6, "\r\n" + bg.TrimEnd('\r', '\n'));
			else {
				int d = novo.IndexOf("<disk>");
				if (d >= 0) novo = novo.Insert(d + 6, "\r\n    <game>\r\n" + bg + "    </game>");
				else novo = novo.Replace("<config>", "<config>\r\n  <disk>\r\n    <game>\r\n" + bg + "    </game>\r\n  </disk>");
			}
			Escrever("Pasta do Black Gate acrescentada na configuração do Exult: " + jogo);
		}
		// voz + legenda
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
			if (!File.Exists(CFG + ".antes_ptbr")) File.Copy(CFG, CFG + ".antes_ptbr");
			File.WriteAllText(CFG, novo);
			Escrever("(cópia da configuração anterior em exult.cfg.antes_ptbr)");
		}
	}

#if !DESINSTALADOR
	// ---------- instalar ----------
	void Instalar() {
		log.Clear();
		string jogo = txtJogo.Text.Trim().TrimEnd('\\'), exult = txtExult.Text.Trim().TrimEnd('\\'), destino = txtDestino.Text.Trim().TrimEnd('\\');
		if (!File.Exists(Path.Combine(jogo, "STATIC", "USECODE")) || !File.Exists(Path.Combine(jogo, "STATIC", "ENDGAME.DAT"))) {
			bool si = File.Exists(Path.Combine(jogo, "SERPENT.EXE")) || File.Exists(Path.Combine(jogo, "SERPENT.CFG"));
			throw new Exception(si ? "Essa pasta é do Ultima VII Parte 2 (Serpent Isle). Escolha a pasta do Black Gate."
				: "A pasta do jogo não parece ser do Ultima VII: The Black Gate (falta STATIC\\USECODE ou STATIC\\ENDGAME.DAT).");
		}
		if (destino == "") throw new Exception("Escolha a pasta onde instalar o " + NOME + ".");
		if (destino.Equals(exult, StringComparison.OrdinalIgnoreCase)) throw new Exception("Escolha para o " + NOME + " uma pasta diferente da do Exult original.");

		bool completo = rbCompleto.Checked, exultOk = completo;
		if (!completo) {
			if (File.Exists(Path.Combine(exult, "Exult.exe"))) {
				exultOk = Hash(Path.Combine(exult, "Exult.exe")) == HashExult();
				if (!exultOk) Escrever("Aviso: o Exult dessa pasta não é o 1.12.1; só o jogo será traduzido (as telas do Exult ficam em inglês). Para ter tudo em português, use a instalação completa.");
			} else Escrever("Aviso: Exult.exe não encontrado nessa pasta; só o jogo será traduzido. Para ter tudo em português, use a instalação completa.");
		}

		// instalacao anterior (para nao guardar como "antigos" os arquivos que ja sao desta traducao)
		string regAntigo = Path.Combine(destino, "instalacao.txt");
		if (!File.Exists(regAntigo) && File.Exists(Path.Combine(ANTIGA, "instalacao.txt"))) regAntigo = Path.Combine(ANTIGA, "instalacao.txt");
		var anteriores = File.Exists(regAntigo) ? File.ReadAllLines(regAntigo) : new string[0];
		var jaNossos = new HashSet<string>(anteriores.Where(l => l.StartsWith("patch=")).Select(l => l.Substring(6)), StringComparer.OrdinalIgnoreCase);
		string backupAntigo = anteriores.Where(l => l.StartsWith("backup=")).Select(l => l.Substring(7)).LastOrDefault();

		var registro = new List<string> { "jogo=" + jogo };
		string patch = Path.Combine(jogo, "patch");
		Directory.CreateDirectory(patch);
		string backup = Path.Combine(patch, "_antes_ptbr_" + DateTime.Now.ToString("yyyyMMdd_HHmmss"));

		Directory.CreateDirectory(destino);
		using (var zip = new ZipArchive(Recurso("pacote.zip"), ZipArchiveMode.Read)) {
			// 1. arquivos da traducao na pasta patch do jogo
			int n = 0, guardados = 0;
			foreach (var e in zip.Entries.Where(x => x.FullName.StartsWith("patch/") && x.Name != "")) {
				string alvo = Path.Combine(patch, e.Name);
				if (File.Exists(alvo) && !jaNossos.Contains(alvo)) {
					Directory.CreateDirectory(backup);
					File.Copy(alvo, Path.Combine(backup, e.Name), true); guardados++;
				}
				e.ExtractToFile(alvo, true); n++;
				registro.Add("patch=" + alvo);
			}
			if (guardados > 0) { registro.Add("backup=" + backup); Escrever(guardados + " arquivo(s) que já existiam em patch foram guardados em " + backup); }
			else if (backupAntigo != null) registro.Add("backup=" + backupAntigo);
			Escrever(n + " arquivos da tradução copiados para " + patch);

			// 2. Exult PtBr
			int c = 0;
			if (completo) {
				foreach (var e in zip.Entries.Where(x => x.FullName.StartsWith("base/") && x.Name != "")) {
					string alvo = Path.Combine(destino, e.FullName.Substring(5).Replace('/', '\\'));
					Directory.CreateDirectory(Path.GetDirectoryName(alvo));
					e.ExtractToFile(alvo, true); c++;
				}
				Escrever(NOME + " (Exult 1.12.1 completo) instalado em " + destino + " (" + c + " arquivos)");
			} else if (exultOk) {
				foreach (var arq in Directory.GetFiles(exult, "*", SearchOption.AllDirectories)) {
					string rel = arq.Substring(exult.Length).TrimStart('\\');
					string nomeArq = Path.GetFileName(rel);
					if (rel.Equals("Exult.exe", StringComparison.OrdinalIgnoreCase) || nomeArq.StartsWith("unins", StringComparison.OrdinalIgnoreCase)) continue;
					string alvo = Path.Combine(destino, rel);
					Directory.CreateDirectory(Path.GetDirectoryName(alvo));
					File.Copy(arq, alvo, true); c++;
				}
				Escrever(NOME + " criado em " + destino + " (" + c + " arquivos do Exult copiados; o Exult original não foi alterado)");
			}
			foreach (var e in zip.Entries.Where(x => x.FullName.StartsWith("exult/") && x.Name != "")) {
				if (!exultOk && e.Name != "Exult_pt.ico") continue;
				string alvo = Path.Combine(destino, e.FullName.Substring(6).Replace('/', '\\'));
				Directory.CreateDirectory(Path.GetDirectoryName(alvo));
				e.ExtractToFile(alvo, true);
			}
			// desinstalador
			using (var s = Recurso("desinstalar.exe")) using (var f = File.Create(Path.Combine(destino, "Desinstalar.exe"))) s.CopyTo(f);
		}

		// 3. configuracao do Exult: pasta do jogo e voz + legenda
		ConfigurarExult(jogo, chkLegenda.Checked);

		// 4. menu Iniciar e area de trabalho
		string icone = Path.Combine(destino, "Exult_pt.ico"), exe = Path.Combine(destino, "Exult_pt.exe");
		if (exultOk) Atalho(Path.Combine(MENU, NOME + ".lnk"), exe, destino, icone, "Ultima VII em português (Exult PtBr)");
		Atalho(Path.Combine(MENU, "Desinstalar " + NOME + ".lnk"), Path.Combine(destino, "Desinstalar.exe"), destino, icone, "Remove o Exult PtBr e a tradução");
		Escrever("Menu Iniciar: pasta \"" + NOME + "\".");
		if (chkAtalho.Checked && exultOk) {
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
		Escrever("Pronto! Abra pelo atalho \"" + NOME + "\" e escolha Forge of Virtue.");
		Escrever("Os saves continuam os mesmos do Exult normal.");
		MessageBox.Show(this, "Tradução instalada." + (exultOk ? "\n\nAbra pelo atalho \"" + NOME + "\"." : ""), NOME, MessageBoxButtons.OK, MessageBoxIcon.Information);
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
		if (!Pergunta("Remover o " + NOME + " e a tradução do jogo?\nOs saves não são apagados.")) { Escrever("Nada foi removido."); return; }
		var linhas = File.ReadAllLines(reg);
		string backup = linhas.Where(l => l.StartsWith("backup=")).Select(l => l.Substring(7)).LastOrDefault();
		int n = 0;
		foreach (var l in linhas.Where(x => x.StartsWith("patch="))) {
			string arq = l.Substring(6);
			if (File.Exists(arq)) { File.Delete(arq); n++; }
			if (backup != null && File.Exists(Path.Combine(backup, Path.GetFileName(arq)))) File.Copy(Path.Combine(backup, Path.GetFileName(arq)), arq, true);
		}
		Escrever(n + " arquivos da tradução removidos da pasta patch" + (backup != null ? " (os que existiam antes foram devolvidos)" : "") + ".");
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
