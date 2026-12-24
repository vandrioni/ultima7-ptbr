// u7intro - traduz a introducao do Ultima VII (MAINSHP.FLX):
//   - Adiciona os 24 glifos acentuados Latin-1 nas fontes [3] (GUARDIAN_FONT) e [9] (MENU_FONT)
//   - Traduz os bitmaps do menu inicial e da criacao do Avatar
//   - Traduz as 14 linhas de legenda da fala do Guardiao na entrada [13]
//   - Traduz o texto de fuga pelo Portal Negro na entrada [21]
//
//   u7intro build   <MAINSHP.FLX> <saida_mainshp.flx>
//   u7intro preview <mainshp.flx> <INTROPAL.DAT> <saida.png>
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Text;

class Glyph {
	public Dictionary<long, byte> Px = new Dictionary<long, byte>();
	public static long K(int x, int y) { return ((long)y << 32) ^ (uint)x; }
	public static int X(long k) { return (int)(uint)k; }
	public static int Y(long k) { return (int)(k >> 32); }
	public int XLeft, XRight, YAbove, YBelow;
	public Glyph Clone() {
		var g = new Glyph { XLeft = XLeft, XRight = XRight, YAbove = YAbove, YBelow = YBelow };
		foreach (var kv in Px) g.Px[kv.Key] = kv.Value;
		return g;
	}
	public int MinX { get { return Px.Count == 0 ? 0 : Px.Keys.Min(k => X(k)); } }
	public int MaxX { get { return Px.Count == 0 ? 0 : Px.Keys.Max(k => X(k)); } }
	public int MinY { get { return Px.Count == 0 ? 0 : Px.Keys.Min(k => Y(k)); } }
	public int MaxY { get { return Px.Count == 0 ? 0 : Px.Keys.Max(k => Y(k)); } }
}

static class Intro {
	static readonly Encoding Latin1 = Encoding.GetEncoding(28591);

	static List<byte[]> ReadFlex(string path, out byte[] header) {
		byte[] b = File.ReadAllBytes(path);
		int n = (int)BitConverter.ToUInt32(b, 0x54);
		header = b.Take(0x80).ToArray();
		var list = new List<byte[]>();
		for (int i = 0; i < n; i++) {
			int o = (int)BitConverter.ToUInt32(b, 0x80 + 8 * i);
			int l = (int)BitConverter.ToUInt32(b, 0x84 + 8 * i);
			list.Add(l == 0 ? new byte[0] : b.Skip(o).Take(l).ToArray());
		}
		return list;
	}

	static List<Glyph> ReadShape(byte[] s) {
		var frames = new List<Glyph>();
		if (s.Length == 0) return frames;
		int first = (int)BitConverter.ToUInt32(s, 4);
		int count = (first - 4) / 4;
		for (int f = 0; f < count; f++) {
			int p = (int)BitConverter.ToUInt32(s, 4 + 4 * f);
			var g = new Glyph();
			g.XRight = BitConverter.ToInt16(s, p); g.XLeft = BitConverter.ToInt16(s, p + 2);
			g.YAbove = BitConverter.ToInt16(s, p + 4); g.YBelow = BitConverter.ToInt16(s, p + 6);
			p += 8;
			while (true) {
				int sl = BitConverter.ToUInt16(s, p); p += 2;
				if (sl == 0) break;
				bool enc = (sl & 1) != 0; sl >>= 1;
				int x = BitConverter.ToInt16(s, p), y = BitConverter.ToInt16(s, p + 2); p += 4;
				if (!enc) {
					for (int i = 0; i < sl; i++) g.Px[Glyph.K(x + i, y)] = s[p++];
				} else {
					int done = 0;
					while (done < sl) {
						int c = s[p++]; bool rep = (c & 1) != 0; c >>= 1;
						if (rep) { byte v = s[p++]; for (int i = 0; i < c; i++) g.Px[Glyph.K(x + done + i, y)] = v; }
						else for (int i = 0; i < c; i++) g.Px[Glyph.K(x + done + i, y)] = s[p++];
						done += c;
					}
				}
			}
			frames.Add(g);
		}
		return frames;
	}

	static byte[] WriteFrame(Glyph g) {
		var ms = new MemoryStream();
		var w = new BinaryWriter(ms);
		if (g.Px.Count > 0) {
			g.XLeft = Math.Max(g.XLeft, -g.MinX); g.XRight = Math.Max(g.XRight, g.MaxX);
			g.YAbove = Math.Max(g.YAbove, -g.MinY); g.YBelow = Math.Max(g.YBelow, g.MaxY);
		}
		w.Write((short)g.XRight); w.Write((short)g.XLeft); w.Write((short)g.YAbove); w.Write((short)g.YBelow);
		foreach (var line in g.Px.Keys.GroupBy(k => Glyph.Y(k)).OrderBy(h => h.Key)) {
			var xs = line.Select(k => Glyph.X(k)).OrderBy(x => x).ToList();
			int i = 0;
			while (i < xs.Count) {
				int j = i;
				while (j + 1 < xs.Count && xs[j + 1] == xs[j] + 1) j++;
				int len = j - i + 1;
				w.Write((ushort)(len << 1));
				w.Write((short)xs[i]); w.Write((short)line.Key);
				for (int k = i; k <= j; k++) w.Write(g.Px[Glyph.K(xs[k], line.Key)]);
				i = j + 1;
			}
		}
		w.Write((ushort)0);
		return ms.ToArray();
	}

	static byte[] WriteShape(List<Glyph> frames) {
		var datas = frames.Select(WriteFrame).ToList();
		int hdr = 4 + 4 * frames.Count;
		var ms = new MemoryStream();
		var w = new BinaryWriter(ms);
		w.Write((uint)(hdr + datas.Sum(d => d.Length)));
		int o = hdr;
		foreach (var d in datas) { w.Write((uint)o); o += d.Length; }
		foreach (var d in datas) w.Write(d);
		return ms.ToArray();
	}

	enum Acc { Agudo, Grave, Circunflexo, Til, Cedilha }

	static readonly object[][] Tabela = {
		new object[]{0xE1,'a',Acc.Agudo}, new object[]{0xE0,'a',Acc.Grave}, new object[]{0xE2,'a',Acc.Circunflexo}, new object[]{0xE3,'a',Acc.Til},
		new object[]{0xE9,'e',Acc.Agudo}, new object[]{0xEA,'e',Acc.Circunflexo}, new object[]{0xED,'i',Acc.Agudo},
		new object[]{0xF3,'o',Acc.Agudo}, new object[]{0xF4,'o',Acc.Circunflexo}, new object[]{0xF5,'o',Acc.Til},
		new object[]{0xFA,'u',Acc.Agudo}, new object[]{0xE7,'c',Acc.Cedilha},
		new object[]{0xC1,'A',Acc.Agudo}, new object[]{0xC0,'A',Acc.Grave}, new object[]{0xC2,'A',Acc.Circunflexo}, new object[]{0xC3,'A',Acc.Til},
		new object[]{0xC9,'E',Acc.Agudo}, new object[]{0xCA,'E',Acc.Circunflexo}, new object[]{0xCD,'I',Acc.Agudo},
		new object[]{0xD3,'O',Acc.Agudo}, new object[]{0xD4,'O',Acc.Circunflexo}, new object[]{0xD5,'O',Acc.Til},
		new object[]{0xDA,'U',Acc.Agudo}, new object[]{0xC7,'C',Acc.Cedilha},
	};

	static string[] Forma(Acc a) {
		switch (a) {
			case Acc.Agudo: return new[] { "..X", ".X." };
			case Acc.Grave: return new[] { "X..", ".X." };
			case Acc.Circunflexo: return new[] { ".X.", "X.X" };
			default: return new[] { ".X.X", "X.X." };
		}
	}

	static byte CorPrincipal(Glyph o, bool contorno) {
		return o.Px.Values.Where(v => !contorno || v != 0).GroupBy(v => v).OrderByDescending(h => h.Count()).First().Key;
	}

	static Glyph DropRows(Glyph g, int n) {
		int top = g.MinY, rows = g.MaxY - top + 1;
		var drop = new HashSet<int>();
		for (int i = 1; i <= n; i++) drop.Add(top + i * rows / (n + 1));
		var r = new Glyph { XLeft = g.XLeft, XRight = g.XRight, YAbove = g.YAbove, YBelow = g.YBelow };
		foreach (var kv in g.Px) {
			int y = Glyph.Y(kv.Key);
			if (drop.Contains(y)) continue;
			r.Px[Glyph.K(Glyph.X(kv.Key), y + drop.Count(d => d > y))] = kv.Value;
		}
		return r;
	}

	static void Marcar(Glyph g, int x, int y, byte cor, bool contorno, List<long> fg) {
		g.Px[Glyph.K(x, y)] = cor;
		if (contorno) fg.Add(Glyph.K(x, y));
	}

	static void Contorno(Glyph g, List<long> fg, int lim0, int lim1) {
		foreach (var k in fg)
			for (int dy = -1; dy <= 1; dy++)
				for (int dx = -1; dx <= 1; dx++) {
					int x = Glyph.X(k) + dx, y = Glyph.Y(k) + dy;
					if (y < lim0 || y > lim1) continue;
					long n = Glyph.K(x, y);
					if (!g.Px.ContainsKey(n)) g.Px[n] = 0;
				}
	}

	static Glyph Compor(List<Glyph> f, int fn, char baseCh, Acc acc) {
		bool ct = (fn == 3); // MAINSHP[3] tem contorno preto (0); MAINSHP[9] e metalica sem contorno
		Glyph o = f['o'];
		byte cor = CorPrincipal(o, ct);
		int A = f['E'].YAbove, B = f['E'].YBelow;
		Glyph g = f[baseCh].Clone();
		if (baseCh == 'i') {
			foreach (var k in g.Px.Keys.Where(k => Glyph.Y(k) < o.MinY).ToList()) g.Px.Remove(k);
		}
		Func<long, bool> corpo = k => !ct || g.Px[k] != 0;
		var fg = new List<long>();
		if (acc == Acc.Cedilha) {
			var cp = g.Px.Keys.Where(corpo).ToList();
			int cx = (cp.Min(k => Glyph.X(k)) + cp.Max(k => Glyph.X(k))) / 2, yb = cp.Max(k => Glyph.Y(k));
			if (ct) {
				Marcar(g, cx, yb + 1, cor, true, fg);
				Marcar(g, cx, yb + 2, cor, true, fg);
				Marcar(g, cx - 1, yb + 2, cor, true, fg);
				Contorno(g, fg, -A, B);
			} else {
				// Em MAINSHP[9], y=0 e a linha de sombra (0x84) e B=1.
				g.Px[Glyph.K(cx, 0)] = cor;
				g.Px[Glyph.K(cx, 1)] = cor;
				g.Px[Glyph.K(cx - 1, 1)] = 0x84;
			}
			return g;
		}
		bool maiuscula = g.MinY < o.MinY;
		if (maiuscula) g = DropRows(g, o.MinY - g.MinY);
		var cp2 = g.Px.Keys.Where(k => !ct || g.Px[k] != 0).ToList();
		int c = (cp2.Min(k => Glyph.X(k)) + cp2.Max(k => Glyph.X(k))) / 2;
		var sh = Forma(acc);
		int top = g.MinY - sh.Length;
		if (top < -A) throw new Exception("sem espaco para o acento na fonte " + fn + ": " + baseCh);
		int x0 = c - (sh[0].Length - 1) / 2;
		for (int r = 0; r < sh.Length; r++)
			for (int x = 0; x < sh[r].Length; x++)
				if (sh[r][x] == 'X') {
					byte cPx = (!ct && r == 0) ? (byte)0x88 : cor;
					Marcar(g, x0 + x, top + r, cPx, ct, fg);
				}
		if (ct) Contorno(g, fg, -A, B);
		return g;
	}

	static readonly string[] FalasGuardiao = {
		"Avatar!",
		"Sabe que Britannia adentrou",
		"uma nova era de iluminação.",
		"Sabe que enfim chegou a hora",
		"do verdadeiro Senhor de Britannia",
		"assumir o lugar à frente de seu povo!",
		"Sob minha tutela, Britannia florescerá,",
		"e todo o povo se regozijará",
		"e renderá homenagem ao seu novo Guardião!",
		"Sabe que também te ajoelharás ante mim, Avatar.",
		"Logo também reconhecerás minha autoridade,",
		"pois eu serei teu companheiro...",
		"teu provedor...",
		"e teu mestre!"
	};

	static readonly string[] TextoFugaPortalNegro = {
		"\\CTu corres pelo Portal Negro",
		"\\Ce és imediatamente transportado",
		"\\Cde volta ao teu lar seguro e estéril.",
		"",
		"",
		"\\CMas te perguntas como irás viver",
		"\\Ccom a culpa por abandonar Britannia",
		"\\Ce deixar seu destino nas mãos do",
		"\\CGuardião, que sem dúvida atravessou",
		"\\Co Portal Negro e assumiu o",
		"\\Ccontrole da terra com facilidade..."
	};


	// Each original menu letter is separated from its neighbors by empty columns.
	static Dictionary<char, Glyph> ReadMenuGlyphs(List<byte[]> flex) {
		var alphabet = new Dictionary<char, Glyph>();
		var originals = new Dictionary<int, string> {
			{4, "VIEWINTRODUCTION"}, {5, "STARTNEWGAME"}, {8, "JOURNEYONWARD"},
			{6, "VIEWCREDITS"}, {17, "VIEWQUOTES"}, {7, "RETURNTOMENU"},
			{10, "SEX:"}, {11, "FEMALE"}
		};
		foreach (var item in originals) {
			var source = ReadShape(flex[item.Key])[item.Key == 11 ? 1 : 0];
			var columns = source.Px.Keys.Select(Glyph.X).Distinct().OrderBy(x => x).ToList();
			int letter = 0;
			for (int a = 0; a < columns.Count;) {
				int b = a + 1;
				while (b < columns.Count && columns[b] == columns[b - 1] + 1) b++;
				if (letter >= item.Value.Length) throw new InvalidDataException("Menu shape " + item.Key);
				int left = columns[a], right = columns[b - 1];
				var glyph = new Glyph { XRight = right - left, YBelow = source.YBelow };
				foreach (var pixel in source.Px) {
					int x = Glyph.X(pixel.Key);
					if (x >= left && x <= right)
						glyph.Px[Glyph.K(x - left, Glyph.Y(pixel.Key))] = pixel.Value;
				}
				alphabet[item.Value[letter++]] = glyph;
				a = b;
			}
			if (letter != item.Value.Length) throw new InvalidDataException("Menu shape " + item.Key);
		}
		return alphabet;
	}

	static Glyph DrawMenuLabel(string label, Dictionary<char, Glyph> alphabet, bool selected) {
		bool high = label.IndexOfAny(new[] { 'Ã', 'Õ', 'É' }) >= 0;
		bool low = label.Contains("Ç");
		int top = high ? 2 : 0;
		var frame = new Glyph { YBelow = 7 + top + (low ? 2 : 0) };
		int x = 0;
		foreach (char ch in label) {
			if (ch == ' ') {
				x += 5;
				continue;
			}
			char letter = ch == 'Ã' ? 'A' : ch == 'Õ' ? 'O' : ch == 'É' ? 'E' : ch == 'Ç' ? 'C' : ch;
			var source = alphabet[letter];
			foreach (var pixel in source.Px)
				frame.Px[Glyph.K(x + Glyph.X(pixel.Key), top + Glyph.Y(pixel.Key))] = pixel.Value;
			int center = x + source.XRight / 2;
			if (ch == 'Ã' || ch == 'Õ') {
				frame.Px[Glyph.K(center - 1, 0)] = 135;
				frame.Px[Glyph.K(center, 0)] = 136;
				frame.Px[Glyph.K(center + 2, 0)] = 135;
				frame.Px[Glyph.K(center - 2, 1)] = 132;
				frame.Px[Glyph.K(center + 1, 1)] = 135;
			} else if (ch == 'É') {
				frame.Px[Glyph.K(center + 1, 0)] = 136;
				frame.Px[Glyph.K(center, 1)] = 135;
			} else if (ch == 'Ç') {
				frame.Px[Glyph.K(center, top + 8)] = 135;
				frame.Px[Glyph.K(center + 1, top + 8)] = 136;
				frame.Px[Glyph.K(center - 1, top + 9)] = 132;
				frame.Px[Glyph.K(center, top + 9)] = 135;
			}
			x += source.XRight + 2;
		}
		frame.XRight = x - 2;
		if (selected) {
			// The same palette mapping used by every original highlighted menu sprite.
			var colors = new byte[] { 131, 132, 132, 133, 133 };
			foreach (long key in frame.Px.Keys.ToList())
				frame.Px[key] = colors[frame.Px[key] - 132];
		}
		return frame;
	}

	static void TranslateMenu(List<byte[]> flex) {
		var alphabet = ReadMenuGlyphs(flex);
		var labels = new Dictionary<int, string> {
			{4, "VER INTRODUÇÃO"}, {5, "NOVO JOGO"}, {8, "CONTINUAR"},
			{6, "VER CRÉDITOS"}, {17, "VER CITAÇÕES"}, {18, "VER O FINAL"},
			{7, "VOLTAR AO MENU"}, {10, "SEXO:"}, {12, "NOME:"}
		};
		foreach (var item in labels)
			flex[item.Key] = WriteShape(new List<Glyph> {
				DrawMenuLabel(item.Value, alphabet, false), DrawMenuLabel(item.Value, alphabet, true)
			});
		flex[11] = WriteShape(new List<Glyph> {
			DrawMenuLabel("MASCULINO", alphabet, false), DrawMenuLabel("FEMININO", alphabet, false)
		});
	}

	static void Build(string mainshpIn, string mainshpOut) {
		byte[] hdr;
		var flex = ReadFlex(mainshpIn, out hdr);
		TranslateMenu(flex);

		foreach (int fn in new[] { 3, 9 }) {
			var f = ReadShape(flex[fn]);
			int A0 = f.Max(g => g.YAbove), B0 = f.Max(g => g.YBelow);
			while (f.Count < 256) f.Add(new Glyph());
			foreach (var t in Tabela) f[(int)t[0]] = Compor(f, fn, (char)t[1], (Acc)t[2]);
			flex[fn] = WriteShape(f);
			var novo = ReadShape(flex[fn]);
			int A1 = novo.Max(g => g.YAbove), B1 = novo.Max(g => g.YBelow);
			Console.WriteLine("MAINSHP[{0}]: {1} quadros, altura {2}+{3} -> {4}+{5}", fn, novo.Count, A0, B0, A1, B1);
			if (A1 != A0 || B1 != B0) throw new Exception("altura da fonte mudou em MAINSHP[" + fn + "]");
		}

		flex[13] = Latin1.GetBytes(string.Join("\r\n", FalasGuardiao) + "\r\n");
		Console.WriteLine("MAINSHP[13] (legendas da intro): {0} bytes ({1} linhas)", flex[13].Length, FalasGuardiao.Length);

		flex[21] = Latin1.GetBytes(string.Join("\r\n", TextoFugaPortalNegro) + "\r\n");
		Console.WriteLine("MAINSHP[21] (final Portal Negro): {0} bytes ({1} linhas)", flex[21].Length, TextoFugaPortalNegro.Length);

		using (var w = new BinaryWriter(File.Create(mainshpOut))) {
			w.Write(hdr);
			uint o = (uint)(0x80 + 8 * flex.Count);
			foreach (var e in flex) { w.Write(e.Length == 0 ? 0u : o); w.Write((uint)e.Length); o += (uint)e.Length; }
			foreach (var e in flex) w.Write(e);
		}
		Console.WriteLine("gravado {0}: {1} bytes", mainshpOut, new FileInfo(mainshpOut).Length);
	}

	// So acrescenta os acentos a uma fonte do MAINSHP.FLX, sem mexer no resto (usado no Serpent Isle, fonte 9).
	static void SoFonte(string mainshpIn, string mainshpOut, int fn) {
		byte[] hdr;
		var flex = ReadFlex(mainshpIn, out hdr);
		var f = ReadShape(flex[fn]);
		int A0 = f.Max(g => g.YAbove), B0 = f.Max(g => g.YBelow);
		while (f.Count < 256) f.Add(new Glyph());
		foreach (var t in Tabela) f[(int)t[0]] = Compor(f, fn, (char)t[1], (Acc)t[2]);
		flex[fn] = WriteShape(f);
		var novo = ReadShape(flex[fn]);
		int A1 = novo.Max(g => g.YAbove), B1 = novo.Max(g => g.YBelow);
		Console.WriteLine("MAINSHP[{0}]: {1} quadros, altura {2}+{3} -> {4}+{5}", fn, novo.Count, A0, B0, A1, B1);
		if (A1 != A0 || B1 != B0) throw new Exception("altura da fonte mudou em MAINSHP[" + fn + "]");
		using (var w = new BinaryWriter(File.Create(mainshpOut))) {
			w.Write(hdr);
			uint o = (uint)(0x80 + 8 * flex.Count);
			foreach (var e in flex) { w.Write(e.Length == 0 ? 0u : o); w.Write((uint)e.Length); o += (uint)e.Length; }
			foreach (var e in flex) w.Write(e);
		}
		Console.WriteLine("gravado {0}: {1} bytes", mainshpOut, new FileInfo(mainshpOut).Length);
	}

	static Color[] Palette(string palFlx) {
		byte[] h; var pals = ReadFlex(palFlx, out h);
		var c = new Color[256];
		for (int i = 0; i < 256; i++) {
			int r = pals[0][3 * i], g = pals[0][3 * i + 1], b = pals[0][3 * i + 2];
			c[i] = Color.FromArgb(Math.Min(255, r * 4), Math.Min(255, g * 4), Math.Min(255, b * 4));
		}
		return c;
	}

	static void Preview(string mainshp, string pal, string outp) {
		byte[] h; var flex = ReadFlex(mainshp, out h);
		var colors = Palette(pal);
		const int S = 3;
		int[] show = { 3, 9 };
		using (var bmp = new Bitmap(1400, 1200))
		using (var gr = Graphics.FromImage(bmp)) {
			gr.Clear(Color.FromArgb(32, 28, 44));
			int oy = 12;
			foreach (int fn in show) {
				var f = ReadShape(flex[fn]);
				int alt = f.Max(g => g.YAbove) + f.Max(g => g.YBelow) + 1;
				int hlead = fn == 3 ? -2 : 0;
				foreach (var t in FalasGuardiao) {
					int x = 14; int by = oy + f.Max(g => g.YAbove) * S;
					foreach (char ch in t) {
						if (ch >= f.Count) continue;
						var g = f[ch];
						if (ch == ' ') { x += (f['n'].XRight + 1) * S; continue; }
						foreach (var kv in g.Px)
							using (var b = new SolidBrush(colors[kv.Value]))
								gr.FillRectangle(b, x + (Glyph.X(kv.Key) + g.XLeft) * S, by + Glyph.Y(kv.Key) * S, S, S);
						x += (g.XLeft + g.XRight + 1 + hlead) * S;
					}
					oy += (alt + 2) * S;
				}
				oy += 20;
			}
			bmp.Save(outp, ImageFormat.Png);
		}
		Console.WriteLine("preview salvo em {0}", outp);
	}

	static int Main(string[] a) {
		try {
			if (a.Length >= 3 && a[0] == "build") { Build(a[1], a[2]); return 0; }
			if (a.Length >= 4 && a[0] == "preview") { Preview(a[1], a[2], a[3]); return 0; }
			if (a.Length >= 4 && a[0] == "fonte") { SoFonte(a[1], a[2], int.Parse(a[3])); return 0; }
			Console.WriteLine("uso: u7intro build <MAINSHP.FLX> <saida.flx> | preview <mainshp.flx> <PALETTES.FLX> <saida.png> | fonte <mainshp.flx> <saida.flx> <n>");
			return 2;
		} catch (Exception e) { Console.WriteLine("ERRO: " + e); return 1; }
	}
}
