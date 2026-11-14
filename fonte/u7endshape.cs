using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Linq;

class Glyph {
	public Dictionary<long, byte> Px = new Dictionary<long, byte>();
	public static long K(int x, int y) { return ((long)y << 32) ^ (uint)x; }
	public static int X(long k) { return (int)(uint)k; }
	public static int Y(long k) { return (int)(k >> 32); }
	public int XLeft = 160, XRight = 159, YAbove = 0, YBelow = 46;
	public int MinX { get { return Px.Count == 0 ? 0 : Px.Keys.Min(k => X(k)); } }
	public int MaxX { get { return Px.Count == 0 ? 0 : Px.Keys.Max(k => X(k)); } }
	public int MinY { get { return Px.Count == 0 ? 0 : Px.Keys.Min(k => Y(k)); } }
	public int MaxY { get { return Px.Count == 0 ? 0 : Px.Keys.Max(k => Y(k)); } }

	public Glyph Clone() {
		var g = new Glyph { XLeft = XLeft, XRight = XRight, YAbove = YAbove, YBelow = YBelow };
		foreach (var kv in Px) g.Px[kv.Key] = kv.Value;
		return g;
	}
}

class Program {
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

	static Glyph ReadShapeFrame(byte[] s) {
		int p = (int)BitConverter.ToUInt32(s, 4);
		var g = new Glyph();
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
		return g;
	}

	static byte[] WriteFrame(Glyph g) {
		var ms = new MemoryStream();
		var w = new BinaryWriter(ms);
		w.Write((short)g.XRight);
		w.Write((short)g.XLeft);
		w.Write((short)g.YAbove);
		w.Write((short)g.YBelow);

		foreach (var line in g.Px.Keys.GroupBy(k => Glyph.Y(k)).OrderBy(h => h.Key)) {
			var xs = line.Select(k => Glyph.X(k)).OrderBy(x => x).ToList();
			int i = 0;
			while (i < xs.Count) {
				int j = i;
				while (j + 1 < xs.Count && xs[j + 1] == xs[j] + 1) j++;
				int len = j - i + 1;
				w.Write((ushort)(len << 1)); // uncompressed scanline segment
				w.Write((short)xs[i]);
				w.Write((short)line.Key);
				for (int k = i; k <= j; k++) w.Write(g.Px[Glyph.K(xs[k], line.Key)]);
				i = j + 1;
			}
		}
		w.Write((ushort)0); // end of frame
		return ms.ToArray();
	}

	static byte[] WriteSingleFrameShape(Glyph g) {
		var frameBytes = WriteFrame(g);
		var ms = new MemoryStream();
		var w = new BinaryWriter(ms);
		w.Write((uint)(8 + frameBytes.Length)); // total length
		w.Write((uint)8);                      // offset of frame 0
		w.Write(frameBytes);
		return ms.ToArray();
	}

	static Glyph Crop(Glyph src, int x0, int x1, int baseLine, int yTop = -16, int yBottom = 8) {
		var g = new Glyph();
		for (int x = x0; x <= x1; x++) {
			for (int y = baseLine + yTop; y <= baseLine + yBottom; y++) {
				long k = Glyph.K(x, y);
				byte pixel;
				if (src.Px.TryGetValue(k, out pixel) && pixel == 11) {
					g.Px[Glyph.K(x - x0, y - baseLine)] = pixel;
				}
			}
		}
		return g;
	}

	static void AddOutline(Glyph g) {
		var fg = g.Px.Where(kv => kv.Value == 11).Select(kv => kv.Key).ToList();
		foreach (var k in fg) {
			int x = Glyph.X(k);
			int y = Glyph.Y(k);
			for (int dy = -1; dy <= 1; dy++) {
				for (int dx = -1; dx <= 1; dx++) {
					long n = Glyph.K(x + dx, y + dy);
					if (!g.Px.ContainsKey(n)) g.Px[n] = 0;
				}
			}
		}
	}

	static Glyph AddAccent(Glyph baseG, bool replaceDot = false, int slant = 1) {
		var g = baseG.Clone();
		var fg = g.Px.Where(k => k.Value == 11).ToList();
		int minX = fg.Min(k => Glyph.X(k.Key));
		int maxX = fg.Max(k => Glyph.X(k.Key));
		int cx = (minX + maxX) / 2;
		int topY = fg.Min(k => Glyph.Y(k.Key));
		int ay = topY - 3;
		if (replaceDot) {
			var dotKeys = g.Px.Where(kv => Glyph.Y(kv.Key) < -9).Select(kv => kv.Key).ToList();
			foreach (var dk in dotKeys) g.Px.Remove(dk);
			ay = -13;
		}
		g.Px[Glyph.K(cx + slant, ay)] = 11;
		g.Px[Glyph.K(cx, ay + 1)] = 11;
		g.Px[Glyph.K(cx - slant, ay + 2)] = 11;
		return g;
	}

	static Glyph MakeComma(Glyph dotG) {
		var g = dotG.Clone();
		int minX = g.Px.Where(k => k.Value == 11).Min(k => Glyph.X(k.Key));
		int maxY = g.Px.Where(k => k.Value == 11).Max(k => Glyph.Y(k.Key));
		g.Px[Glyph.K(minX, maxY + 1)] = 11;
		g.Px[Glyph.K(minX - 1, maxY + 2)] = 11;
		return g;
	}

	static Glyph MakeQ(Glyph d) {
		var g = new Glyph();
		foreach (var pixel in d.Px.Where(p => Glyph.Y(p.Key) >= -8))
			g.Px[pixel.Key] = pixel.Value;
		int right = g.MaxX;
		for (int y = 2; y <= 6; y++) {
			g.Px[Glyph.K(right - 1, y)] = 11;
			g.Px[Glyph.K(right, y)] = 11;
		}
		g.Px[Glyph.K(right, 7)] = 11;
		g.Px[Glyph.K(right + 1, 7)] = 11;
		return g;
	}

	// Hand-drawn capitals match the stroke width and height of the original bitmaps.
	static Glyph DrawCapital(string[] rows) {
		var g = new Glyph();
		for (int y = 0; y < rows.Length; y++)
			for (int x = 0; x < rows[y].Length; x++)
				if (rows[y][x] == '#') g.Px[Glyph.K(x, y - 14)] = 11;
		return g;
	}

	static Glyph MakeJ(Glyph iG) {
		var g = new Glyph();
		foreach (var kv in iG.Px) {
			if (kv.Value != 11) continue;
			int x = Glyph.X(kv.Key);
			int y = Glyph.Y(kv.Key);
			if (y <= 1) g.Px[kv.Key] = 11;
		}
		int cx = g.Px.Where(k => k.Value == 11).Max(k => Glyph.X(k.Key));
		g.Px[Glyph.K(cx, 2)] = 11;
		g.Px[Glyph.K(cx, 3)] = 11;
		g.Px[Glyph.K(cx - 1, 4)] = 11;
		g.Px[Glyph.K(cx - 2, 5)] = 11;
		g.Px[Glyph.K(cx - 3, 6)] = 11;
		g.Px[Glyph.K(cx - 4, 6)] = 11;
		return g;
	}

	static Glyph RenderTextLine(string text, Dictionary<string, Glyph> font) {
		var line = new Glyph();
		int curX = 0;
		int i = 0;
		while (i < text.Length) {
			if (text[i] == ' ') {
				curX += 5;
				i++;
				continue;
			}
			string key = text[i].ToString();
			if (i + 2 < text.Length && text.Substring(i, 3) == "...") {
				key = "...";
				i += 2;
			}
			Glyph g;
			if (!font.TryGetValue(key, out g))
				throw new InvalidDataException("Glifo ausente: " + key);
			int minX = g.MinX;
			int maxX = g.MaxX;
			foreach (var kv in g.Px) {
				int x = Glyph.X(kv.Key) - minX + curX;
				int y = Glyph.Y(kv.Key);
				line.Px[Glyph.K(x, y)] = kv.Value;
			}
			curX += maxX - minX + 2; // One pixel between foreground strokes
			i++;
		}
		AddOutline(line);
		return line;
	}

	static Glyph CenterLine(Glyph textLine, int baseLineY) {
		var g = new Glyph();
		if (textLine.Px.Count == 0) return g;
		int minX = textLine.Px.Keys.Min(k => Glyph.X(k));
		int maxX = textLine.Px.Keys.Max(k => Glyph.X(k));
		int width = maxX - minX + 1;
		if (width > 304)
			throw new InvalidDataException("Linha larga demais: " + width + " px.");
		int startX = -width / 2;
		foreach (var kv in textLine.Px) {
			int x = Glyph.X(kv.Key) - minX + startX;
			int y = Glyph.Y(kv.Key) + baseLineY;
			g.Px[Glyph.K(x, y)] = kv.Value;
		}
		return g;
	}

	static void Main(string[] args) {
		string baseDir = @"C:\Games\Ultima\Ultima_7_-_Black_Gate_Plus_Addon-IND";
		string staticPath = Path.Combine(baseDir, @"STATIC\ENDSHAPE.FLX");
		string patchPath = args.Length > 0 ? Path.GetFullPath(args[0]) : Path.Combine(baseDir, @"patch\endshape.flx");
		string previewPath = args.Length > 1 ? Path.GetFullPath(args[1]) : Path.Combine(baseDir, @"traducao\endshape_pt_preview.png");

		if (!File.Exists(staticPath)) {
			Console.WriteLine("Erro: {0} nao encontrado.", staticPath);
			return;
		}

		byte[] hdr;
		var flex = ReadFlex(staticPath, out hdr);
		Console.WriteLine("Lido {0}: {1} entradas", staticPath, flex.Count);

		var dict = new Dictionary<string, Glyph>();
		var g21 = ReadShapeFrame(flex[21]);
		var g22 = ReadShapeFrame(flex[22]);
		var g23 = ReadShapeFrame(flex[23]);
		var g24 = ReadShapeFrame(flex[24]);
		var g25 = ReadShapeFrame(flex[25]);
		var g26 = ReadShapeFrame(flex[26]);
		var g28 = ReadShapeFrame(flex[28]);

		// Lowercase letters (all calibrated to baseline = 0)
		dict["a"] = Crop(g21, 72, 79, 38, -8, 2);
		dict["b"] = Crop(g28, -71, -64, 38, -12, 2);
		dict["c"] = Crop(g25, -30, -24, 38, -8, 2);
		dict["d"] = Crop(g24, 9, 16, 15, -12, 2);
		dict["e"] = Crop(g28, -20, -14, 38, -8, 2);
		dict["f"] = Crop(g25, 25, 32, 38, -12, 2);
		dict["g"] = Crop(g24, 24, 33, 15, -9, 7);
		dict["h"] = Crop(g28, -111, -104, 38, -12, 2);
		dict["i"] = Crop(g26, -95, -92, 38, -12, 2);
		dict["l"] = Crop(g22, 29, 31, 15, -12, 2);
		dict["m"] = Crop(g21, 80, 93, 38, -8, 2);
		dict["n"] = Crop(g23, 74, 82, 38, -8, 2);
		dict["o"] = Crop(g28, -38, -32, 38, -8, 2);
		dict["p"] = Crop(g28, -6, 1, 38, -8, 7);
		dict["r"] = Crop(g28, 138, 143, 38, -8, 2);
		dict["s"] = Crop(g21, -23, -15, 38, -8, 2);
		dict["t"] = Crop(g28, 35, 41, 38, -12, 2);
		dict["u"] = Crop(g28, -62, -54, 38, -8, 2);
		dict["v"] = Crop(g21, 10, 17, 38, -8, 2);

		// Composed lowercase
		dict["q"] = MakeQ(dict["d"]);
		dict["j"] = MakeJ(dict["i"]);

		// Punctuation
		dict["."] = Crop(g28, 145, 147, 38, 0, 2);
		dict["..."] = Crop(g28, 145, 155, 38, 0, 2);
		dict["?"] = Crop(g26, 137, 142, 38, -14, 2);
		dict["?"].Px.Remove(Glyph.K(0, -6)); // Adjacent e in the original shape
		dict[","] = MakeComma(dict["."]);

		// Uppercase
		dict["B"] = Crop(g25, -76, -54, 15, -14, 2);
		dict["O"] = Crop(g23, -17, 5, 38, -14, 2);
		dict["S"] = Crop(g21, -122, -107, 38, -14, 2);
		dict["T"] = Crop(g23, -137, -114, 38, -14, 2);
		dict["P"] = DrawCapital(new[] {
			"   #### ######  ",
			"  ############# ",
			" ##   ###   ####",
			" #    ###    ###",
			"      ###    ###",
			"      ###    ###",
			"      ###   ### ",
			"      ########  ",
			"      ######    ",
			"      ###       ",
			"      ###       ",
			"     ###        ",
			"     ###        ",
			"    ###         ",
			"   #####        ",
			" ####  ###      ",
			"##      ##      "
		});
		dict["L"] = DrawCapital(new[] {
			"   ####        ",
			"  #######      ",
			" ##   ###      ",
			" #    ###      ",
			"      ###      ",
			"     ###       ",
			"     ###       ",
			"     ###       ",
			"     ###       ",
			"     ###       ",
			"    ###        ",
			"    ###     #  ",
			"   ###     ##  ",
			"  #####    ##  ",
			" ######## ###  ",
			"##   #######   ",
			"#       ###    "
		});

		// Accents (Latin-1 unicode escapes)
		dict["\u00E0"] = AddAccent(dict["a"], slant: -1); // à
		dict["\u00E1"] = AddAccent(dict["a"]); // á
		dict["\u00FA"] = AddAccent(dict["u"]); // ú
		dict["\u00ED"] = AddAccent(dict["i"], replaceDot: true); // í
		dict["\u00F3"] = AddAccent(dict["o"]); // ó
		dict["\u00E9"] = AddAccent(dict["e"]); // é

		var slides = new Dictionary<int, string[]>();
		slides[21] = new[] { "Sem d\u00FAvida, algo est\u00E1 errado." };
		slides[22] = new[] { "Tua \u00FAltima visita a Britannia", "foi h\u00E1 muito tempo." };
		slides[23] = new[] { "O Orbe m\u00EDstico te chama..." };
		slides[24] = new[] { "O Orbe j\u00E1 abriu portais", "para Britannia." };
		slides[25] = new[] { "O c\u00EDrculo de pedras fica", "atr\u00E1s de tua casa." };
		slides[26] = new[] { "Por que j\u00E1 h\u00E1 um Portal Lunar ali?" };
		slides[28] = new[] { "S\u00F3 um caminho leva \u00E0 resposta..." };

		var renderedShapes = new Dictionary<int, Glyph>();
		foreach (var kv in slides) {
			int idx = kv.Key;
			string[] textLines = kv.Value;
			var shapeFrame = new Glyph { XLeft = 160, XRight = 159, YAbove = 0, YBelow = 46 };

			if (textLines.Length == 1) {
				var tl = RenderTextLine(textLines[0], dict);
				var centered = CenterLine(tl, 38);
				foreach (var p in centered.Px) shapeFrame.Px[p.Key] = p.Value;
			} else {
				var tl1 = RenderTextLine(textLines[0], dict);
				var tl2 = RenderTextLine(textLines[1], dict);
				var c1 = CenterLine(tl1, 15);
				var c2 = CenterLine(tl2, 38);
				foreach (var p in c1.Px) shapeFrame.Px[p.Key] = p.Value;
				foreach (var p in c2.Px) shapeFrame.Px[p.Key] = p.Value;
			}

			if (shapeFrame.MinX < -160 || shapeFrame.MaxX > 159 || shapeFrame.MinY < 0 || shapeFrame.MaxY > 46)
				throw new InvalidDataException("Pixels fora do quadro " + idx);
			renderedShapes[idx] = shapeFrame;
			flex[idx] = WriteSingleFrameShape(shapeFrame);
			Console.WriteLine("Renderizado shape [{0}]: {1} bytes", idx, flex[idx].Length);
		}

		// Save patch\endshape.flx
		Directory.CreateDirectory(Path.GetDirectoryName(patchPath));
		using (var w = new BinaryWriter(File.Create(patchPath))) {
			w.Write(hdr);
			uint o = (uint)(0x80 + 8 * flex.Count);
			foreach (var e in flex) {
				w.Write(e.Length == 0 ? 0u : o);
				w.Write((uint)e.Length);
				o += (uint)e.Length;
			}
			foreach (var e in flex) w.Write(e);
		}
		Console.WriteLine("Salvo com sucesso: {0} ({1:N0} bytes)", patchPath, new FileInfo(patchPath).Length);

		// Render PNG preview for visual verification
		var previewBmp = new Bitmap(340, 420);
		using (var gr = Graphics.FromImage(previewBmp)) {
			gr.Clear(Color.FromArgb(15, 15, 15));
			int previewOy = 8;
			foreach (var kv in renderedShapes) {
				var shapeFrame = kv.Value;
				for (int x = 0; x < 320; x++) {
					previewBmp.SetPixel(x + 10, previewOy, Color.DarkSlateGray);
					previewBmp.SetPixel(x + 10, previewOy + 46, Color.DarkSlateGray);
				}
				for (int y = 0; y <= 46; y++) {
					previewBmp.SetPixel(10, previewOy + y, Color.DarkSlateGray);
					previewBmp.SetPixel(329, previewOy + y, Color.DarkSlateGray);
				}
				foreach (var px in shapeFrame.Px) {
					int x = Glyph.X(px.Key) + 160 + 10;
					int y = Glyph.Y(px.Key) + previewOy;
					var col = (px.Value == 11) ? Color.FromArgb(0, 255, 255) : Color.Black;
					if (x >= 0 && x < previewBmp.Width && y >= 0 && y < previewBmp.Height) {
						previewBmp.SetPixel(x, y, col);
					}
				}
				previewOy += 58;
			}
			previewBmp.Save(previewPath, ImageFormat.Png);
			Console.WriteLine("Preview salvo: {0}", previewPath);
		}
	}
}
