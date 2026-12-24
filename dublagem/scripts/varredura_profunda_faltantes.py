"""Varredura profunda em TODAS as paginas de conversa de Ultima VII: The Black Gate (lines.json)
comparando com os .ogg existentes em pacote_blackgate para encontrar TODOS os casos de:
  1. Variavel {0} com '@' ou '"' no inicio (tipo Blacktooth 04e2_0160_0 e Ian 04ca_01ac_0)
  2. Continuacao de fala entre paginas '~~' sem aspas (ex.: pagina anterior abriu '"' e nao fechou!)
  3. Funcoes auxiliares com face=None que possuem fala real (tipo Horance 08ae_0022_0 e Guarda 0625_01de_0)
  4. Qualquer outro clipe de speech do job.json que esteja faltando .ogg em pacote_blackgate
"""
import json, os, re, sys

sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
from relit_voices.packplan import text_hash
import gemini_batch_blackgate as bg

PACK_DIR = bg.PACK_DIR
WORK = bg.WORK
Q = chr(34)


def has_any_ogg(line_id, variants=None):
    if os.path.exists(os.path.join(PACK_DIR, f"{line_id}.ogg")):
        return True
    # Checa @face ou _hash
    prefix = line_id
    for fn in EXISTING:
        if fn.startswith(prefix + "@") or fn.startswith(prefix + "_"):
            return True
    return False


EXISTING = set(os.listdir(PACK_DIR))


def main():
    d = json.load(open(os.path.join(WORK, "lines.json"), encoding="utf-8"))
    job = json.load(open(os.path.join(WORK, "job.json"), encoding="utf-8"))
    lines = d["lines"]

    # Indexa por (func, off) para detectar continuacoes de aspas entre paginas seg=0, 1, 2...
    by_say = {}
    for x in lines:
        key = (x["func"], x["off"])
        by_say.setdefault(key, []).append(x)
    for k in by_say:
        by_say[k].sort(key=lambda r: r["seg"])

    cat1_var_quote = []     # {0} com @ ou " nas variantes, marcado como narr, sem ogg
    cat2_mid_quote = []     # pagina do meio/fim de fala aberta na pagina anterior (~~ dentro de aspas), sem ogg
    cat3_face_none = []     # face=None com fala (kind=='speech'), sem ogg
    cat4_job_missing = []   # speech no job.json sem ogg em pacote_blackgate

    seen_ids = set()

    # Cat 1: variantes com @ ou " dentro de {0}
    for x in lines:
        lid = x["id"]
        if x.get("live"):
            continue
        if has_any_ogg(lid):
            continue
        vars_ = x.get("variants") or []
        has_speech = any(p["kind"] == "speech" for p in x.get("parts", []))
        if not has_speech and vars_:
            if any(v.lstrip().startswith(("@", Q)) for v in vars_):
                cat1_var_quote.append(x)
                seen_ids.add(lid)

    # Cat 2: rastreia estado de aspas abertas ao longo das paginas seg=0,1,2... de cada SAY
    for key, segs in by_say.items():
        in_quote = False
        for x in segs:
            lid = x["id"]
            t = x.get("text", "")
            # Conta aspas reais (ignorando @ no meio de barks)
            n_q = t.count(Q)
            has_speech = any(p["kind"] == "speech" for p in x.get("parts", []))
            if in_quote and not has_speech and not has_any_ogg(lid) and lid not in seen_ids and not x.get("live"):
                cat2_mid_quote.append(x)
                seen_ids.add(lid)
            if n_q % 2 == 1:
                in_quote = not in_quote

    # Cat 3: face=None com speech real (nao live) sem ogg
    for x in lines:
        lid = x["id"]
        if lid in seen_ids or x.get("live") or has_any_ogg(lid):
            continue
        has_speech = any(p["kind"] == "speech" for p in x.get("parts", []))
        if x.get("face") is None and has_speech:
            cat3_face_none.append(x)
            seen_ids.add(lid)

    # Cat 4: qualquer speech no job.json sem ogg
    for c in job["clips"]:
        if c["file"].startswith("bark_"):
            continue
        if any(p["kind"] == "speech" for p in c["parts"]):
            if not os.path.exists(os.path.join(PACK_DIR, c["file"] + ".ogg")):
                cat4_job_missing.append(c)

    print(f"=== VARREDURA PROFUNDA DE FALAS FALTANTES ===")
    print(f"1. Variavel com '@'/'\"' no inicio (tipo Blacktooth/Ian): {len(cat1_var_quote)}")
    for x in cat1_var_quote:
        print(f"   {x['id']} (f={x.get('face')} {x.get('speaker')}): {x['text'][:95]}")

    print(f"\n2. Continuacao de fala entre paginas '~~' sem aspas: {len(cat2_mid_quote)}")
    for x in cat2_mid_quote[:40]:
        print(f"   {x['id']} (f={x.get('face')} {x.get('speaker')}): {x['text'][:95]}")
    if len(cat2_mid_quote) > 40:
        print(f"   ... (+{len(cat2_mid_quote)-40} linhas)")

    print(f"\n3. Funcoes auxiliares com face=None e fala real: {len(cat3_face_none)}")
    for x in cat3_face_none[:40]:
        sp = " ".join(p["text"] for p in x["parts"] if p["kind"] == "speech")
        print(f"   {x['id']} (func={hex(x['func'])}): {sp[:95]}")
    if len(cat3_face_none) > 40:
        print(f"   ... (+{len(cat3_face_none)-40} linhas)")

    print(f"\n4. Clipes de speech no job.json sem .ogg: {len(cat4_job_missing)}")
    for c in cat4_job_missing[:20]:
        print(f"   {c['file']}")

    out_p = os.path.join(bg.GEM_DIR, "varredura_faltantes.json")
    json.dump({
        "cat1_var_quote": cat1_var_quote,
        "cat2_mid_quote": cat2_mid_quote,
        "cat3_face_none": cat3_face_none,
        "cat4_job_missing": [c["file"] for c in cat4_job_missing],
    }, open(out_p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"\nRelatorio completo salvo em {out_p}")


if __name__ == "__main__":
    main()
