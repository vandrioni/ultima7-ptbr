// u7fonte - le FONTS.VGA do Ultima VII e gera um patch com letras acentuadas.
//
//   u7fonte dump  <FONTS.VGA> <PALETTES.FLX> <saida.png> [texto_latin1]
//   u7fonte build <FONTS.VGA> <saida_fonts.vga>
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;
using System.Text;

class Glyph {
	// Pixels relativos ao ponto de origem do quadro (y negativo = acima da linha base).
	public Dictionary<long, byte> Px = new Dictionary<long, byte>();
	public static long K(int x, int y) { return ((long)y << 32) ^ (uint)x; }
	public static int X(long k) { return (int)(uint)k; }
	public static int Y(long k) { return (int)(k >> 32); }
	public int XLeft, XRight, YAbove, YBelow;   // valores do cabecalho do quadro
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

static class F {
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
				w.Write((ushort)(len << 1));          // sem codificacao RLE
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

	static Color[] Palette(string path) {
		byte[] h; var pals = ReadFlex(path, out h);
		var c = new Color[256];
		Console.WriteLine("paleta 0: {0} bytes", pals[0].Length);
		int st = pals[0].Length >= 1536 ? 2 : 1;   // algumas entradas guardam 2 bytes por componente
		for (int i = 0; i < 256; i++) {
			int r = pals[0][3 * i * st], g = pals[0][(3 * i + 1) * st], b = pals[0][(3 * i + 2) * st];
			c[i] = Color.FromArgb(Math.Min(255, r * 4), Math.Min(255, g * 4), Math.Min(255, b * 4));
		}
		return c;
	}

	// Folha com todos os glifos de cada fonte, ampliada, e o texto de amostra.
	static void Dump(string fonts, string pal, string outp, string sample) {
		byte[] h; var flex = ReadFlex(fonts, out h);
		var colors = Palette(pal);
		const int S = 3, CW = 22, CH = 22;
		int[] show = { 0, 7, 2, 4, 5 };
		using (var bmp = new Bitmap(CW * S * 32 + 20, (CH * S * 8 + 20) * show.Length + 20))
		using (var gr = Graphics.FromImage(bmp)) {
			gr.Clear(Color.FromArgb(70, 90, 110));
			int oy = 10;
			foreach (int fn in show) {
				var frames = ReadShape(flex[fn]);
				Console.WriteLine("fonte {0}: {1} quadros", fn, frames.Count);
				for (int c = 0; c < frames.Count && c < 256; c++) {
					var g = frames[c];
					int ox = 10 + (c % 32) * CW * S, ry = oy + (c / 32) * CH * S + 15 * S;
					foreach (var kv in g.Px) {
						using (var b = new SolidBrush(colors[kv.Value]))
							gr.FillRectangle(b, ox + Glyph.X(kv.Key) * S, ry + Glyph.Y(kv.Key) * S, S, S);
					}
				}
				oy += CH * S * 8 + 20;
			}
			bmp.Save(outp, ImageFormat.Png);
		}
		foreach (int fn in sample.Length > 0 ? show : new int[0]) foreach (char ch in sample) {
			var frames = ReadShape(flex[fn]);
			var g = frames[(int)ch];
			Console.WriteLine("f{9} '{0}' x[{1},{2}] y[{3},{4}] hdr L{5} R{6} A{7} B{8}", ch, g.MinX, g.MaxX, g.MinY, g.MaxY, g.XLeft, g.XRight, g.YAbove, g.YBelow, fn);
			for (int y = g.MinY; y <= g.MaxY; y++) {
				var sb = new StringBuilder();
				for (int x = g.MinX; x <= g.MaxX; x++) {
					byte v; sb.Append(g.Px.TryGetValue(Glyph.K(x, y), out v) ? v.ToString("X2") + " " : ".. ");
				}
				Console.WriteLine(sb.ToString());
			}
		}
	}

	// ---------------------------------------------------------------------
	// Fontes alteradas: 0 e 7 (goticas com contorno), 2, 4 e 5 (pequenas).
	// As de runas (1, 3 e 6) ficam como estao.
	static readonly int[] Editadas = { 0, 2, 4, 5, 7 };
	static readonly int[] HLead = { -2, -1, 0, -1, 0, 0, -1, -2, -1, -1 };

	enum Acc { Agudo, Grave, Circunflexo, Til, Cedilha }

	// Codigo Latin-1, letra base, acento.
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
			default: return new[] { ".X.X", "X.X." };   // til
		}
	}

	static byte CorPrincipal(Glyph o, bool contorno) {
		return o.Px.Values.Where(v => !contorno || v != 0).GroupBy(v => v).OrderByDescending(h => h.Count()).First().Key;
	}

	// Remove n linhas internas; as de cima descem, a linha base nao muda.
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
		bool ct = fn == 0 || fn == 7;
		Glyph o = f['o'];
		byte cor = CorPrincipal(o, ct);
		int A = f['E'].YAbove, B = f['E'].YBelow;
		Glyph g = f[baseCh].Clone();
		if (baseCh == 'i') {   // tira o pingo
			foreach (var k in g.Px.Keys.Where(k => Glyph.Y(k) < o.MinY).ToList()) g.Px.Remove(k);
			// no modo sem contorno, a linha vazia entre pingo e corpo some sozinha
		}
		Func<long, bool> corpo = k => !ct || g.Px[k] != 0;
		var fg = new List<long>();
		if (acc == Acc.Cedilha) {
			var cp = g.Px.Keys.Where(corpo).ToList();
			int cx = (cp.Min(k => Glyph.X(k)) + cp.Max(k => Glyph.X(k))) / 2, yb = cp.Max(k => Glyph.Y(k));
			Marcar(g, cx, yb + 1, cor, ct, fg);
			if (ct) { Marcar(g, cx, yb + 2, cor, ct, fg); Marcar(g, cx - 1, yb + 2, cor, ct, fg); Contorno(g, fg, -A, B); }
			else if (yb + 2 <= B) g.Px[Glyph.K(cx - 1, yb + 2)] = cor;
			return g;
		}
		// Maiusculas encolhem para o acento caber, menos nas fontes 4 e 5, em que
		// isso as deixaria ilegiveis: la a letra mantem a altura e o acento encosta.
		bool miuda = fn == 4 || fn == 5;
		bool maiuscula = g.MinY < o.MinY;
		if (maiuscula && !miuda) g = DropRows(g, o.MinY - g.MinY);
		var cp2 = g.Px.Keys.Where(k => !ct || g.Px[k] != 0).ToList();
		int c = (cp2.Min(k => Glyph.X(k)) + cp2.Max(k => Glyph.X(k))) / 2;
		int w = g.MaxX - g.MinX + 1;
		if (ct) {
			var sh = Forma(acc);
			int top = g.MinY - sh.Length;
			if (top < -A) throw new Exception("sem espaco para o acento na fonte " + fn + ": " + baseCh);
			int x0 = c - (sh[0].Length - 1) / 2;
			for (int r = 0; r < sh.Length; r++)
				for (int x = 0; x < sh[r].Length; x++)
					if (sh[r][x] == 'X') Marcar(g, x0 + x, top + r, cor, true, fg);
			Contorno(g, fg, -A, B);
		} else {
			// Fontes 4 e 5: o acento so fica legivel separado da letra, entao
			// elas ganham 1 pixel de altura (ver Build).
			int y = (miuda && maiuscula) ? g.MinY - 1 : g.MinY - 2;
			if (y < -(A + (miuda ? 1 : 0))) throw new Exception("sem espaco para o acento na fonte " + fn + ": " + baseCh);
			switch (acc) {
				case Acc.Agudo: g.Px[Glyph.K(w >= 3 ? c + 1 : c, y)] = cor; break;
				case Acc.Grave: g.Px[Glyph.K(w >= 3 ? c - 1 : c, y)] = cor; break;
				case Acc.Circunflexo: g.Px[Glyph.K(c - 1, y)] = cor; g.Px[Glyph.K(c + 1, y)] = cor; break;
				default: for (int d = -1; d <= 1; d++) g.Px[Glyph.K(c + d, y)] = cor; break;   // til
			}
		}
		return g;
	}

	// O "e" original das fontes 4 e 5 quase nao tem barra e se confunde com "a".
	static Glyph NovoE(List<Glyph> f) {
		Glyph c = f['c'];
		byte cor = CorPrincipal(f['o'], false);
		var g = new Glyph { XLeft = c.XLeft, XRight = c.XRight, YAbove = c.YAbove, YBelow = c.YBelow };
		string[] forma = { "###", "##.", "###" };
		for (int r = 0; r < forma.Length; r++)
			for (int x = 0; x < forma[r].Length; x++)
				if (forma[r][x] == '#') g.Px[Glyph.K(x, r - 3)] = cor;
		return g;
	}


	// The wooden sign uses font 1. Compress only this capital so the tilde
	// fits inside the existing line height and the other runes keep their metrics.
	static void AddWoodSignA(List<byte[]> flex) {
		var font = ReadShape(flex[1]);
		var a = font['A'];
		var accented = a.Clone();
		accented.Px.Clear();
		foreach (var pixel in a.Px) {
			int y = Glyph.Y(pixel.Key);
			if (y == -13 || y == -12 || y == -5 || y == -4) continue;
			int destY = y + (y < -13 ? 4 : y < -5 ? 2 : 0);
			accented.Px[Glyph.K(Glyph.X(pixel.Key), destY)] = pixel.Value;
		}
		string[] tilde = { " 233  23 ", "23133331 ", "1  1221  " };
		for (int y = 0; y < tilde.Length; y++)
			for (int x = 0; x < tilde[y].Length; x++)
				if (tilde[y][x] != ' ') accented.Px[Glyph.K(x + 2, y - 19)] = (byte)(219 + tilde[y][x] - '0');
		while (font.Count <= 'Ã') font.Add(new Glyph());
		font['Ã'] = accented;
		flex[1] = WriteShape(font);
	}

	static void Build(string fonts, string outp) {
		byte[] hdr; var flex = ReadFlex(fonts, out hdr);
		AddWoodSignA(flex);
		foreach (int fn in Editadas) {
			var f = ReadShape(flex[fn]);
			int A0 = f.Max(g => g.YAbove), B0 = f.Max(g => g.YBelow);
			while (f.Count < 256) f.Add(new Glyph());
			if (fn == 4 || fn == 5) f['e'] = NovoE(f);   // antes de compor e acentuados
			foreach (var t in Tabela) f[(int)t[0]] = Compor(f, fn, (char)t[1], (Acc)t[2]);
			flex[fn] = WriteShape(f);
			// A altura da linha vem do maior YAbove/YBelow; ela nao pode mudar.
			var novo = ReadShape(flex[fn]);
			int A1 = novo.Max(g => g.YAbove), B1 = novo.Max(g => g.YBelow);
			Console.WriteLine("fonte {0}: {1} quadros, altura {2}+{3} -> {4}+{5}", fn, novo.Count, A0, B0, A1, B1);
			if (A1 != A0 + ((fn == 4 || fn == 5) ? 1 : 0) || B1 != B0) throw new Exception("altura da fonte mudou");
		}
		using (var w = new BinaryWriter(File.Create(outp))) {
			w.Write(hdr);
			uint o = (uint)(0x80 + 8 * flex.Count);
			foreach (var e in flex) { w.Write(e.Length == 0 ? 0u : o); w.Write((uint)e.Length); o += (uint)e.Length; }
			foreach (var e in flex) w.Write(e);
		}
		Console.WriteLine("gravado {0}: {1} bytes", outp, new FileInfo(outp).Length);
	}

	static void Preview(string fonts, string pal, string outp) {
		byte[] h; var flex = ReadFlex(fonts, out h);
		var colors = Palette(pal);
		string[] linhas = {
			"á à â ã é ê í ó ô õ ú ç   a e i o u c",
			"Á À Â Ã É Ê Í Ó Ô Õ Ú Ç   A E I O U C",
			"É horrível! Não há dúvida: você é o Avatar.",
			"coração, informações, estábulos, ofício, à noite, avô, pôr"
		};
		const int S = 4;
		int[] show = { 0, 7, 2, 4, 5 };
		using (var bmp = new Bitmap(1540, 1000))
		using (var gr = Graphics.FromImage(bmp)) {
			gr.Clear(Color.FromArgb(222, 192, 178));
			int oy = 10;
			foreach (int fn in show) {
				var f = ReadShape(flex[fn]);
				int alt = f.Max(g => g.YAbove) + f.Max(g => g.YBelow) + 1;
				foreach (var t in linhas) {
					int x = 10; int by = oy + f.Max(g => g.YAbove) * S;
					foreach (char ch in t) {
						if (ch >= f.Count) continue;
						var g = f[ch];
						if (ch == ' ') { x += (f['n'].XRight + 1) * S; continue; }
						foreach (var kv in g.Px)
							using (var b = new SolidBrush(colors[kv.Value]))
								gr.FillRectangle(b, x + (Glyph.X(kv.Key) + g.XLeft) * S, by + Glyph.Y(kv.Key) * S, S, S);
						x += (g.XLeft + g.XRight + 1 + HLead[fn]) * S;
					}
					oy += (alt + 2) * S;
				}
				oy += 12;
			}
			bmp.Save(outp, ImageFormat.Png);
		}
	}

	static int Main(string[] a) {
		try {
			if (a.Length >= 4 && a[0] == "dump") { Dump(a[1], a[2], a[3], a.Length > 4 ? a[4] : ""); return 0; }
			if (a.Length >= 3 && a[0] == "build") { Build(a[1], a[2]); return 0; }
			if (a.Length >= 4 && a[0] == "preview") { Preview(a[1], a[2], a[3]); return 0; }
			Console.WriteLine("uso: u7fonte dump|build ...");
			return 2;
		} catch (Exception e) { Console.WriteLine("ERRO: " + e); return 1; }
	}
}
