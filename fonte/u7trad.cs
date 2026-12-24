// u7trad - extrai e reinjeta textos do USECODE do Ultima VII (Black Gate).
//
//   u7trad check   <USECODE>
//   u7trad extract <USECODE> <saida.tsv> [funcao_hex ...]
//   u7trad build   <USECODE> <entrada.tsv> <saida_usecode> [--sem-acentos] [--completo]
//
// So os opcodes ADDSI (0x1C) e PUSHS (0x1D) apontam para o segmento de dados, e
// os saltos sao relativos ao codigo. Por isso basta remontar os textos e corrigir
// esses operandos; o restante do codigo fica byte a byte igual.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

class Ref { public int OperandPos; public int Offset; public byte Op; }

class Func {
	public int Id;
	public byte[] Data;
	public byte[] Rest;                 // args, vars, externs e codigo
	public int CodeStart;               // inicio do codigo dentro de Rest
	public List<Ref> Refs = new List<Ref>();
	public List<int> Starts = new List<int>();   // offset de cada texto em Data
	public List<byte[]> Strings = new List<byte[]>();
	public bool HasTail;                // Data nao termina em NUL
	public Dictionary<int, string> Kind = new Dictionary<int, string>();  // offset -> tipo
	public string Error;
}

static class P {
	static readonly Encoding L1 = Encoding.GetEncoding(28591);

	// Bytes de operando por opcode, de tools/ucxt/data/u7opcodes.data (Exult).
	static readonly Dictionary<int, int> Ops = new Dictionary<int, int> {
		{0x02,10},{0x04,2},{0x05,2},{0x06,2},{0x07,4},{0x09,0},{0x0A,0},{0x0B,0},{0x0C,0},{0x0D,0},
		{0x0E,0},{0x0F,0},{0x10,0},{0x12,2},{0x13,0},{0x14,0},{0x16,0},{0x17,0},{0x18,0},{0x19,0},
		{0x1A,0},{0x1C,2},{0x1D,2},{0x1E,2},{0x1F,2},{0x21,2},{0x22,0},{0x24,2},{0x25,0},{0x26,2},
		{0x2C,0},{0x2D,0},{0x2E,0},{0x2F,2},{0x30,0},{0x31,4},{0x32,0},{0x33,0},{0x38,3},{0x39,3},
		{0x3E,0},{0x3F,0},{0x40,0},{0x42,2},{0x43,2},{0x44,1},{0x46,2},{0x47,2},{0x48,0},{0x4A,0},
		{0x4B,0},
		// Opcodes do Exult (usecode compilado pelo ucc, ex.: mod Keyring); nenhum aponta para o segmento de dados.
		{0x4C,2},{0x50,2},{0x51,2},{0x52,2},{0x53,0},{0x54,2},{0x55,2},{0x56,2},{0x57,4},{0x58,2},{0x59,0},
		{0x5A,2},{0x5B,2},{0x5C,10},{0x5D,2},{0x5E,2},{0x5F,10},{0x60,0},{0x61,2},{0x62,0},{0x82,12},{0x84,4},
		{0x85,4},{0x86,4},{0x87,6},{0x9F,4},{0xA4,4},{0xAE,0},{0xB1,6},{0xBF,0},{0xC2,0},{0xC3,0},{0xC7,4},
		{0xD4,1},{0xDC,12},{0xDF,12},{0xE1,4}
	};

	const int IntrinsicAddAnswer = 0x05, IntrinsicRemoveAnswer = 0x06;

	static List<Func> Load(string path) {
		byte[] b = File.ReadAllBytes(path);
		var list = new List<Func>();
		int p = 0;
		while (p < b.Length) {
			if (p + 6 > b.Length) throw new Exception("arquivo truncado em " + p);
			int id = BitConverter.ToUInt16(b, p);
			if (id == 0xFFFF || id == 0xFFFE) throw new Exception("formato estendido nao suportado na entrada");
			int len = BitConverter.ToUInt16(b, p + 2);
			int dl = BitConverter.ToUInt16(b, p + 4);
			if (p + 4 + len > b.Length || dl + 2 > len) throw new Exception("tamanho invalido na funcao " + id.ToString("X4"));
			var f = new Func { Id = id };
			f.Data = new byte[dl]; Array.Copy(b, p + 6, f.Data, 0, dl);
			int restLen = len - 2 - dl;
			f.Rest = new byte[restLen]; Array.Copy(b, p + 6 + dl, f.Rest, 0, restLen);
			Parse(f);
			list.Add(f);
			p += 4 + len;
		}
		return list;
	}

	static void Parse(Func f) {
		int s = 0;
		for (int i = 0; i < f.Data.Length; i++) {
			if (f.Data[i] == 0) {
				f.Starts.Add(s);
				f.Strings.Add(f.Data.Skip(s).Take(i - s).ToArray());
				s = i + 1;
			}
		}
		if (s < f.Data.Length) {
			f.HasTail = true;
			f.Starts.Add(s);
			f.Strings.Add(f.Data.Skip(s).ToArray());
		}
		if (f.Rest.Length < 6) { f.Error = "cabecalho curto"; return; }
		int ext = BitConverter.ToUInt16(f.Rest, 4);
		f.CodeStart = 6 + 2 * ext;
		int ip = f.CodeStart;
		var pushed = new List<int>();   // PUSHS imediatamente anteriores
		while (ip < f.Rest.Length) {
			int op = f.Rest[ip];
			int n;
			if (!Ops.TryGetValue(op, out n)) { f.Error = string.Format("opcode {0:X2} desconhecido em +{1:X}", op, ip - f.CodeStart); return; }
			if (ip + 1 + n > f.Rest.Length) { f.Error = "operando passa do fim"; return; }
			if (op == 0x1C || op == 0x1D) {
				int off = BitConverter.ToUInt16(f.Rest, ip + 1);
				f.Refs.Add(new Ref { OperandPos = ip + 1, Offset = off, Op = (byte)op });
				if (op == 0x1C) Mark(f, off, "fala");
				else pushed.Add(off);
			} else if (op == 0x07) {
				foreach (int o in pushed) Mark(f, o, "chave");
				pushed.Clear();
			} else if (op == 0x38 || op == 0x39) {
				int intr = BitConverter.ToUInt16(f.Rest, ip + 1);
				foreach (int o in pushed) Mark(f, o, (intr == IntrinsicAddAnswer || intr == IntrinsicRemoveAnswer) ? "chave" : "outro");
				pushed.Clear();
			} else if (op != 0x1E && op != 0x1F && op != 0x21) {   // ARRC/PUSHI/PUSH mantem o grupo
				foreach (int o in pushed) Mark(f, o, "outro");
				pushed.Clear();
			}
			ip += 1 + n;
		}
		foreach (int o in pushed) Mark(f, o, "outro");
	}

	static void Mark(Func f, int off, string kind) {
		string cur;
		if (!f.Kind.TryGetValue(off, out cur) || Rank(kind) > Rank(cur)) f.Kind[off] = kind;
	}
	static int Rank(string k) { return k == "chave" ? 3 : k == "fala" ? 2 : 1; }

	// --------------------------------------------------------------------
	static int Check(string path) {
		var fs = Load(path);
		int bad = 0, mid = 0, oob = 0, refs = 0, unref = 0, tails = 0, maxLen = 0, maxData = 0, chave = 0, fala = 0, outro = 0;
		var opSeen = new HashSet<int>();
		foreach (var f in fs) {
			if (f.Error != null) { bad++; Console.WriteLine("ERRO {0:X4}: {1}", f.Id, f.Error); continue; }
			if (f.HasTail) tails++;
			maxLen = Math.Max(maxLen, f.Data.Length + f.Rest.Length + 2);
			maxData = Math.Max(maxData, f.Data.Length);
			var starts = new HashSet<int>(f.Starts);
			var used = new HashSet<int>();
			foreach (var r in f.Refs) {
				refs++;
				if (r.Offset >= f.Data.Length) { oob++; Console.WriteLine("FORA {0:X4}: +{1:X}", f.Id, r.Offset); }
				else if (!starts.Contains(r.Offset)) { mid++; Console.WriteLine("MEIO {0:X4}: +{1:X}", f.Id, r.Offset); }
				used.Add(r.Offset);
			}
			for (int i = 0; i < f.Starts.Count; i++)
				if (!used.Contains(f.Starts[i]) && f.Strings[i].Length > 0) unref++;
			foreach (var k in f.Kind.Values) { if (k == "chave") chave++; else if (k == "fala") fala++; else outro++; }
		}
		Console.WriteLine("funcoes={0} com_erro={1} referencias={2} fora_do_limite={3} no_meio_de_texto={4}", fs.Count, bad, refs, oob, mid);
		Console.WriteLine("textos: fala={0} chave={1} outro={2} sem_referencia={3}; dados sem NUL final={4}", fala, chave, outro, unref, tails);
		Console.WriteLine("maior funcao={0} bytes; maior segmento de dados={1} bytes", maxLen, maxData);
		return (bad + oob + mid) == 0 ? 0 : 1;
	}

	static string Esc(string s) { return s.Replace("\\", "\\\\").Replace("\t", "\\t").Replace("\r", "\\r").Replace("\n", "\\n"); }
	static string Unesc(string s) {
		var sb = new StringBuilder();
		for (int i = 0; i < s.Length; i++) {
			if (s[i] == '\\' && i + 1 < s.Length) {
				char c = s[++i];
				sb.Append(c == 't' ? '\t' : c == 'r' ? '\r' : c == 'n' ? '\n' : c);
			} else sb.Append(s[i]);
		}
		return sb.ToString();
	}

	// Uma linha por texto distinto em cada funcao: assim uma opcao de dialogo e a
	// comparacao correspondente recebem sempre a mesma traducao.
	static int Extract(string path, string outp, HashSet<int> only) {
		var fs = Load(path);
		using (var w = new StreamWriter(outp, false, new UTF8Encoding(true))) {
			w.WriteLine("funcao\ttipo\tusos\toriginal\ttraducao");
			foreach (var f in fs) {
				if (only.Count > 0 && !only.Contains(f.Id)) continue;
				var seen = new Dictionary<string, int[]>();
				var order = new List<string>();
				var kinds = new Dictionary<string, string>();
				var count = new Dictionary<string, int>();
				foreach (var r in f.Refs) { int c; count.TryGetValue(L1.GetString(TextAt(f, r.Offset)), out c); count[L1.GetString(TextAt(f, r.Offset))] = c + 1; }
				for (int i = 0; i < f.Starts.Count; i++) {
					if (f.Strings[i].Length == 0) continue;
					string t = L1.GetString(f.Strings[i]);
					string k;
					if (!f.Kind.TryGetValue(f.Starts[i], out k)) k = "sem_ref";
					string cur;
					if (!kinds.TryGetValue(t, out cur)) { kinds[t] = k; order.Add(t); }
					else if (k != "sem_ref" && (cur == "sem_ref" || Rank(k) > Rank(cur))) kinds[t] = k;
				}
				foreach (var t in order) {
					int c; count.TryGetValue(t, out c);
					w.WriteLine("{0:X4}\t{1}\t{2}\t{3}\t", f.Id, kinds[t], c, Esc(t));
				}
			}
		}
		return 0;
	}

	// Junta traducoes "FUNCAO|linha|texto" (pasta com *.txt) aos originais e grava
	// uma planilha. "linha" conta os textos da funcao na ordem do extract. Os
	// espacos nas pontas sao copiados do original.
	static int Merge(string usecode, string pasta, string outp) {
		var tr = new Dictionary<string, string>();
		foreach (var arq in Directory.GetFiles(pasta, "*.txt").OrderBy(x => x))
			foreach (var l in File.ReadAllLines(arq, Encoding.UTF8)) {
				if (l.Trim().Length == 0) continue;
				var p = l.Split(new[] { '|' }, 3);
				if (p.Length != 3) throw new Exception("linha invalida em " + arq + ": " + l);
				string k = p[0].ToUpper() + "|" + int.Parse(p[1]);
				if (tr.ContainsKey(k)) throw new Exception("linha repetida: " + k);
				tr[k] = p[2];
			}
		var ids = new HashSet<int>(tr.Keys.Select(k => int.Parse(k.Split('|')[0], NumberStyles.HexNumber)));
		string tmp = outp + ".tmp";
		Extract(usecode, tmp, ids);
		var saida = new List<string>();
		var usadas = new HashSet<string>();
		var cont = new Dictionary<string, int>();
		foreach (var l in File.ReadAllLines(tmp, Encoding.UTF8).Skip(1)) {
			var c = l.Split('\t');
			int n; cont.TryGetValue(c[0], out n); cont[c[0]] = ++n;
			string k = c[0] + "|" + n, t;
			if (tr.TryGetValue(k, out t)) {
				usadas.Add(k);
				string o = Unesc(c[3]);
				t = t.Trim();
				string lead = o.Substring(0, o.Length - o.TrimStart(' ').Length);
				string trail = o.Substring(o.TrimEnd(' ').Length);
				c[4] = Esc(lead + t + trail);
			}
			saida.Add(string.Join("\t", c));
		}
		File.Delete(tmp);
		foreach (var k in tr.Keys) if (!usadas.Contains(k)) throw new Exception("linha inexistente: " + k);
		saida.Insert(0, "funcao\ttipo\tusos\toriginal\ttraducao");
		File.WriteAllLines(outp, saida, new UTF8Encoding(true));
		Console.WriteLine("traducoes={0}, funcoes={1}, linhas={2}", tr.Count, ids.Count, saida.Count - 1);
		return 0;
	}

	// Gera textmsg.txt a partir do TEXT.FLX e de um dicionario "original|traducao".
	// O Exult deixa de ler o TEXT.FLX quando textmsg.txt existe, por isso todas as
	// entradas sao gravadas, traduzidas ou nao. Entradas: 0-1023 itens, 1024-1279
	// mensagens, 1280-1535 outros nomes; o restante nao e usado pelo Exult em BG.
	static int Nomes(string textFlx, string dicionario, string outp) {
		var d = new Dictionary<string, string>();
		foreach (var l in File.ReadAllLines(dicionario, Encoding.UTF8)) {
			if (l.Length == 0) continue;
			int bar = l.IndexOf('|');
			if (bar < 0) throw new Exception("linha invalida: " + l);
			string o = l.Substring(0, bar), t = l.Substring(bar + 1);
			if (d.ContainsKey(o)) throw new Exception("repetido no dicionario: " + o);
			foreach (char ch in t) if (ch > 255) throw new Exception("caractere fora de Latin-1: " + t);
			d[o] = t;
		}
		byte[] b = File.ReadAllBytes(textFlx);
		int n = (int)BitConverter.ToUInt32(b, 0x54);
		var usadas = new HashSet<string>();
		var sem = new SortedSet<string>();
		var sec = new[] { new StringBuilder(), new StringBuilder(), new StringBuilder() };
		int traduzidas = 0, total = 0;
		for (int i = 0; i < n && i < 0x600; i++) {
			int off = (int)BitConverter.ToUInt32(b, 0x80 + 8 * i), len = (int)BitConverter.ToUInt32(b, 0x84 + 8 * i);
			if (off == 0 || len == 0) continue;
			string s = L1.GetString(b, off, len).TrimEnd('\0');
			if (s.Length == 0) continue;
			total++;
			string t;
			string chave = s.Trim();
			if (d.TryGetValue(chave, out t)) { usadas.Add(chave); traduzidas++; s = t; }
			else sem.Add(chave);
			int k = i < 0x400 ? 0 : i < 0x500 ? 1 : 2;
			int idx = i - (k == 0 ? 0 : k == 1 ? 0x400 : 0x500);
			sec[k].Append("0x" + idx.ToString("x") + ":" + s + "\n");
		}
		string[] nomes = { "shapes", "msgs", "miscnames" };
		var saida = new StringBuilder("#\tTraducao para portugues, gerada por u7trad.\n");
		for (int k = 0; k < 3; k++)
			saida.Append("%%section " + nomes[k] + "\n" + sec[k] + "%%endsection " + nomes[k] + "\n");
		File.WriteAllBytes(outp, L1.GetBytes(saida.ToString()));
		foreach (var o in d.Keys) if (!usadas.Contains(o)) Console.WriteLine("nao usado no dicionario: " + o);
		Console.WriteLine("entradas={0}, traduzidas={1}, sem traducao (distintas)={2}", total, traduzidas, sem.Count);
		Console.WriteLine("SEM: " + string.Join(" ; ", sem));
		return 0;
	}

	static byte[] TextAt(Func f, int off) {
		int i = off;
		while (i < f.Data.Length && f.Data[i] != 0) i++;
		return f.Data.Skip(off).Take(i - off).ToArray();
	}

	static string StripAccents(string s) {
		var sb = new StringBuilder();
		foreach (char c in s.Normalize(NormalizationForm.FormD))
			if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark) sb.Append(c);
		return sb.ToString().Normalize(NormalizationForm.FormC);
	}

	// Marcadores de controle precisam ficar nas mesmas posicoes logicas.
	static void Lint(int id, string kind, string o, string t, ref int warnings) {
		var msgs = new List<string>();
		if (o.Count(c => c == '@') != t.Count(c => c == '@')) msgs.Add("quantidade de @ mudou");
		if (o.Count(c => c == '*') != t.Count(c => c == '*')) msgs.Add("quantidade de * mudou");
		if (o.Count(c => c == '~') != t.Count(c => c == '~')) msgs.Add("quantidade de ~ mudou");
		if (o.Count(c => c == '"') != t.Count(c => c == '"')) msgs.Add("quantidade de aspas mudou");
		if (o.StartsWith(" ") != t.StartsWith(" ") || o.EndsWith(" ") != t.EndsWith(" ")) msgs.Add("espaco nas pontas mudou");
		if (kind == "chave" && t.Length > 20) msgs.Add("opcao de dialogo longa");
		foreach (var m in msgs) Console.WriteLine("AVISO {0:X4}: {1}: {2}", id, m, t);
		warnings += msgs.Count;
	}

	static int Build(string path, string tsv, string outp, bool strip, bool full) {
		var fs = Load(path);
		var tr = new Dictionary<int, Dictionary<string, string>>();
		var kinds = new Dictionary<string, string>();
		int warnings = 0, applied = 0;
		// A entrada pode ser uma planilha ou uma pasta com varias (*.tsv).
		var arquivos = Directory.Exists(tsv) ? Directory.GetFiles(tsv, "*.tsv").OrderBy(x => x).ToArray() : new[] { tsv };
		foreach (var line in arquivos.SelectMany(a => File.ReadAllLines(a, Encoding.UTF8).Skip(1))) {
			var c = line.Split('\t');
			if (c.Length < 5 || c[4].Length == 0) continue;
			int id = int.Parse(c[0], NumberStyles.HexNumber);
			string o = Unesc(c[3]), t = Unesc(c[4]);
			if (strip) t = StripAccents(t);
			Lint(id, c[1], o, t, ref warnings);
			foreach (char ch in t) if (ch > 255) throw new Exception("caractere fora de Latin-1 em " + c[0] + ": " + t);
			Dictionary<string, string> m;
			if (!tr.TryGetValue(id, out m)) tr[id] = m = new Dictionary<string, string>();
			m[o] = t;
			applied++;
		}
		foreach (var kv in tr) {
			var f = fs.FirstOrDefault(x => x.Id == kv.Key);
			if (f == null) throw new Exception(string.Format("funcao {0:X4} nao existe", kv.Key));
			var known = new HashSet<string>(f.Strings.Select(s => L1.GetString(s)));
			foreach (var o in kv.Value.Keys)
				if (!known.Contains(o)) throw new Exception(string.Format("original nao encontrado em {0:X4}: {1}", kv.Key, o));
		}
		Console.WriteLine("avisos={0}", warnings);
		using (var w = new BinaryWriter(File.Create(outp))) {
			foreach (var f in fs) {
				Dictionary<string, string> m;
				tr.TryGetValue(f.Id, out m);
				if (m == null && !full) continue;
				var ms = new MemoryStream();
				var map = new Dictionary<int, int>();
				for (int i = 0; i < f.Starts.Count; i++) {
					map[f.Starts[i]] = (int)ms.Position;
					byte[] s = f.Strings[i];
					string t;
					if (m != null && s.Length > 0 && m.TryGetValue(L1.GetString(s), out t)) s = L1.GetBytes(t);
					ms.Write(s, 0, s.Length);
					if (!(f.HasTail && i == f.Starts.Count - 1)) ms.WriteByte(0);
				}
				byte[] data = ms.ToArray();
				byte[] rest = (byte[])f.Rest.Clone();
				foreach (var r in f.Refs) {
					int no;
					if (!map.TryGetValue(r.Offset, out no)) throw new Exception(string.Format("referencia no meio de texto em {0:X4}", f.Id));
					if (no > 0xFFFF) throw new Exception(string.Format("segmento de dados acima de 64K em {0:X4}", f.Id));
					rest[r.OperandPos] = (byte)no;
					rest[r.OperandPos + 1] = (byte)(no >> 8);
				}
				long len = 2 + data.Length + rest.Length;
				if (len > 0xFFFF) throw new Exception(string.Format("funcao {0:X4} acima de 64K ({1} bytes)", f.Id, len));
				w.Write((ushort)f.Id);
				w.Write((ushort)len);
				w.Write((ushort)data.Length);
				w.Write(data);
				w.Write(rest);
			}
		}
		Console.WriteLine("traducoes aplicadas={0}, funcoes alteradas={1}, arquivo={2} bytes", applied, tr.Count, new FileInfo(outp).Length);
		return 0;
	}

	static int Main(string[] a) {
		try {
			if (a.Length >= 2 && a[0] == "check") return Check(a[1]);
			if (a.Length >= 3 && a[0] == "extract")
				return Extract(a[1], a[2], new HashSet<int>(a.Skip(3).Select(x => int.Parse(x, NumberStyles.HexNumber))));
			if (a.Length >= 4 && a[0] == "merge") return Merge(a[1], a[2], a[3]);
			if (a.Length >= 4 && a[0] == "nomes") return Nomes(a[1], a[2], a[3]);
			if (a.Length >= 3 && a[0] == "calls") {
				// Funcoes externas chamadas, com a quantidade de textos de cada uma.
				var fs = Load(a[1]);
				foreach (var hex in a.Skip(2)) {
					var f = fs.First(x => x.Id == int.Parse(hex, NumberStyles.HexNumber));
					int n = BitConverter.ToUInt16(f.Rest, 4);
					var parts = new List<string>();
					for (int i = 0; i < n; i++) {
						int id = BitConverter.ToUInt16(f.Rest, 6 + 2 * i);
						var g = fs.FirstOrDefault(x => x.Id == id);
						parts.Add(string.Format("{0:X4}({1})", id, g == null ? 0 : g.Strings.Count(s => s.Length > 0)));
					}
					Console.WriteLine("{0}: {1}", hex, string.Join(" ", parts));
				}
				return 0;
			}
			if (a.Length >= 4 && a[0] == "build")
				return Build(a[1], a[2], a[3], a.Contains("--sem-acentos"), a.Contains("--completo"));
			Console.WriteLine("uso: u7trad check|extract|build ...");
			return 2;
		} catch (Exception e) {
			Console.WriteLine("ERRO: " + e.Message);
			return 1;
		}
	}
}
