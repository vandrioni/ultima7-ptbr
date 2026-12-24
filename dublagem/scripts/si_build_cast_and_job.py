"""Constroi si_cast_map.json (preservando vozes/timbres/FX do Black Gate para personagens recorrentes
+ elenco validado por genero/criatura) e job_si.json (resolvendo funcoes auxiliares via grafo de chamadas)."""
import collections
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
from relit_voices import packplan

WORK_SI = r"C:\Games\Ultima\voz_pt\work_si"

# Vozes Gemini 3.8 Flash TTS disponiveis por perfil (mesmas usadas no Black Gate)
MALE_VOICES = [
    ("Orus", "homem grave e sereno"),
    ("Charon", "homem calmo"),
    ("Schedar", "homem calmo"),
    ("Alnilam", "homem firme"),
    ("Sadaltager", "homem calmo"),
    ("Iapetus", "homem maduro"),
    ("Rasalgethi", "homem grave"),
    ("Achird", "homem jovem confiante"),
    ("Puck", "homem jovem expressivo"),
    ("Algieba", "homem persuasivo e suave"),
    ("Enceladus", "senhor idoso caloroso"),
    ("Umbriel", "homem reservado"),
    ("Zubenelgenubi", "homem firme e serio"),
    ("Fenrir", "homem energico e firme"),
    ("Gacrux", "homem maduro"),
]
# Nota: Gacrux no Gemini e voz feminina madura! Removendo de MALE_VOICES:
MALE_VOICES = [v for v in MALE_VOICES if v[0] != "Gacrux"]

FEMALE_VOICES = [
    ("Kore", "mulher pratica e energica"),
    ("Sulafat", "mulher calorosa e sabia"),
    ("Vindemiatrix", "mulher gentil e serena"),
    ("Callirrhoe", "mulher jovem expressiva"),
    ("Aoede", "mulher expressiva"),
    ("Leda", "mulher jovem expressiva"),
    ("Autonoe", "mulher madura calorosa"),
    ("Pulcherrima", "mulher firme e elegante"),
    ("Gacrux", "mulher madura e firme"),
    ("Zephyr", "mulher jovem serena"),
    ("Despina", "mulher calorosa"),
    ("Erinome", "mulher seria e firme"),
    ("Laomedeia", "mulher expressiva"),
]

# Overrides EXATOS: personagens recorrentes do Black Gate (mesma voz + timbre + FX!)
# e personagens/criaturas-chave do Serpent Isle + Silver Seed!
# Formato: face_id -> (voiceName, style, fx_tag)
EXACT_CAST = {
    # === RETORNAM DO BLACK GATE (EXATA MESMA VOZ + TIMBRE + FX!) ===
    1:   ("Alnilam",    "cavaleiro jovial e firme",           "normal"),    # Dupre
    2:   ("Charon",     "patrulheiro calmo e ironico",        "normal"),    # Shamino
    3:   ("Enceladus",  "bardo idoso caloroso",               "normal"),    # Iolo
    178: ("Enceladus",  "bardo idoso caloroso",               "normal"),    # Clone Iolo
    179: ("Charon",     "patrulheiro calmo e ironico",        "normal"),    # Clone Shamino
    180: ("Alnilam",    "cavaleiro jovial e firme",           "normal"),    # Clone Dupre
    262: ("Enceladus",  "bardo possuido, cruel e sinistro",   "bane"),      # Bane Iolo (mesmo Enceladus + FX Bane!)
    263: ("Alnilam",    "cavaleiro possuido, furioso e cruel","bane"),      # Bane Dupre (mesmo Alnilam + FX Bane!)
    293: ("Alnilam",    "cavaleiro solene e angustiado",      "ethereal"),  # Dupre fundido com Serpente do Caos
    287: ("Algieba",    "lider carismatico e suave",          "normal"),    # Batlin (mesmo Algieba do BG!)
    296: ("Orus",       "rei nobre e majestoso",              "normal"),    # Lord British (mesmo Orus do BG!)
    165: ("Rasalgethi", "demonio sinistro e poderoso",        "arcadion"),  # Arcadion / Espada Negra (mesmo FX do BG!)

    # === PERSONAGENS-CHAVE DE SERPENT ISLE & SILVER SEED ===
    149: ("Sulafat",      "mulher calorosa, culta e carinhosa", "normal"),  # Gwenno
    64:  ("Leda",         "garota jovem corajosa",              "normal"),  # Cantra
    67:  ("Autonoe",      "mae preocupada e calorosa",          "normal"),  # Harnna
    207: ("Orus",         "monge anciao solene e sabio",        "normal"),  # Karnax
    211: ("Sulafat",      "monja sabia e serena",               "normal"),  # Thoxa
    215: ("Vindemiatrix", "monja mistica e serena",             "normal"),  # Xenka
    286: ("Vindemiatrix", "mulher triste e devota",             "normal"),  # XenkaMonk / dama
    23:  ("Kore",         "mulher pratica e energica",          "normal"),  # Julia (Fawn/Moonshade)
    54:  ("Pulcherrima",  "mulher altiva e elegante",           "normal"),  # Kylista
    55:  ("Pulcherrima",  "mulher nobre e refinada",            "normal"),  # Yelinda
    46:  ("Callirrhoe",   "mulher jovem expressiva",            "normal"),  # Alyssand
    48:  ("Autonoe",      "mulher calorosa e firme",            "normal"),  # Delphynia
    13:  ("Despina",      "mulher animada e falante",           "normal"),  # Bucia
    182: ("Erinome",      "mulher seria e misteriosa",          "normal"),  # Siranush
    312: ("Pulcherrima",  "mulher ironica e provocadora",       "normal"),  # Silver Seed mulher
    314: ("Aoede",        "mulher sedutora e maliciosa",        "normal"),  # Silver Seed mulher
    313: ("Kore",         "mulher confiante e expressiva",      "normal"),  # Silver Seed mulher

    # === CRIATURAS & ENTIDADES ESPECIAIS DO SERPENT ISLE ===
    298: ("Sadaltager", "automato mecanico, calmo e formal",  "automaton"), # Automatos (Moonshade/Ordem)
    202: ("Sadaltager", "automato mecanico, calmo e formal",  "automaton"), # Metal man / Automato
    270: ("Fenrir",     "rei goblin gutural e agressivo",     "goblin"),    # Rei Goblin
    256: ("Puck",       "goblin rasgado e agitado",           "goblin"),    # Goblin
    311: ("Puck",       "criatura timida e assustada",        "goblin"),    # Yurel
    302: ("Umbriel",    "espirito vingativo do alem-tumulo",  "ghost"),     # Fantasma vingativo
    267: ("Umbriel",    "espirito ancestral do alem-tumulo",  "ghost"),     # Yearl / morto desperto
    301: ("Charon",     "cabeca viva ironica e estranha",     "ghost"),     # Boydon (Cabeca Viva)
    145: ("Rasalgethi", "guerreiro gwani grave e feroz",      "gwani"),     # Mwaerno (Gwani)
    146: ("Autonoe",    "mulher gwani calorosa e sabia",      "gwani"),     # Myauri (Gwani)
    147: ("Puck",       "jovem gwani animado e ingenuo",      "gwani"),     # Neyobi (Gwani)
    280: ("Fenrir",     "cacador cruel e arrogante",          "normal"),    # Hazard (cacador de Gwani)
    269: ("Alnilam",    "guarda severo e autoritario",        "normal"),    # Guarda / Hound
    356: ("Alnilam",    "homem calmo",                        "normal"),    # Avatar (raro)
}

FEM_NAME_HINTS = {
    "alyssand", "bucia", "cantra", "delphynia", "gwenno", "harnna", "julia", "kylista",
    "myauri", "siranush", "thoxa", "xenka", "yelinda", "beatrix", "celeste", "colonna",
    "devra", "erica", "frida", "gale", "helena", "jordanna", "karen", "lydia", "melissa",
    "morganna", "natasha", "olga", "petra", "rachel", "rebecca", "sandra", "selina",
    "shazzana", "simone", "sonia", "stella", "sylvia", "tessa", "valeria", "vera",
    "zulith", "lucilla", "marissa", "fiona", "elen", "cindy", "diana", "elena",
}


def infer_gender(name, texts):
    nl = name.lower().strip()
    if any(w in nl.split() for w in FEM_NAME_HINTS):
        return "F"
    joined = " ".join(texts[:35]).lower()
    # Forte peso para descricoes de narracao ("Vês uma mulher...", "Vês um homem...")
    f_narr = len(re.findall(r"vês uma (mulher|jovem|velha|senhora|moça|garota|menina|dama|sacerdotisa|maga|guerreira)", joined))
    m_narr = len(re.findall(r"vês um (homem|jovem|velho|senhor|rapaz|menino|cavaleiro|mago|guerreiro|guarda|monge|soldado)", joined))
    if f_narr > m_narr:
        return "F"
    if m_narr > f_narr:
        return "M"
    f_cues = len(re.findall(r"\b(ela diz|ela responde|ela sorri|ela olha|ela suspira|uma mulher|a mulher|a senhora|a jovem|maga|rainha|dama|sacerdotisa|esposa|filha|mãe|irmã)\b", joined))
    m_cues = len(re.findall(r"\b(ele diz|ele responde|ele sorri|ele olha|ele suspira|um homem|o homem|o senhor|o velho|mago|rei|cavaleiro|lorde|marido|filho|pai|irmão)\b", joined))
    if f_cues > m_cues:
        return "F"
    if m_cues > f_cues:
        return "M"
    # Fallback por terminacao de nome proprio
    first = nl.split()[0] if nl else ""
    if first.endswith(("a", "ia", "na", "ra", "la", "sa", "da", "ta", "ine", "ette", "elle")) and first not in ("joshua", "luca", "nicola", "shamino", "batlin", "dupre", "iolo", "karnax"):
        return "F"
    return "M"


def main():
    si = json.load(open(os.path.join(WORK_SI, "lines_si.json"), encoding="utf-8"))
    cat = json.load(open(os.path.join(WORK_SI, "si_faces_catalog.json"), encoding="utf-8"))
    calls = si.get("calls", {})

    # 1. Agrupar textos por face para inferir genero com precisao
    by_f = collections.defaultdict(list)
    for ln in si["lines"]:
        fc = ln.get("face")
        if fc is not None:
            by_f[fc].append(ln["text"])

    cast_map = {}
    fem_cnt, masc_cnt = 0, 0
    for idx, x in enumerate(cat):
        fc = x["face"]
        if fc in EXACT_CAST:
            v, st, fx = EXACT_CAST[fc]
            cast_map[str(fc)] = [v, st, fx, x["name"]]
        else:
            g = infer_gender(x["name"], by_f[fc])
            if g == "F":
                v, st = FEMALE_VOICES[fem_cnt % len(FEMALE_VOICES)]
                fem_cnt += 1
            else:
                v, st = MALE_VOICES[masc_cnt % len(MALE_VOICES)]
                masc_cnt += 1
            cast_map[str(fc)] = [v, st, "normal", x["name"]]

    # Default fallback voice for rare unresolved helper
    cast_map["default"] = ["Orus", "homem calmo", "normal", "default"]
    json.dump(cast_map, open(os.path.join(WORK_SI, "si_cast_map.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 2. Propagar faces de chamadores para funcoes auxiliares com face=None!
    # Construir mapa de quais faces aparecem em cada funcao (diretamente)
    func_faces = collections.defaultdict(set)
    for ln in si["lines"]:
        if ln.get("face") is not None:
            func_faces[f"{ln['func']:04x}"].add(ln["face"])

    # Inverter grafo de chamadas: callee -> set(callers)
    callers_of = collections.defaultdict(set)
    for caller, callees in calls.items():
        for ce in callees:
            callers_of[ce].add(caller)

    def resolve_helper_faces(fid_hex, max_depth=3):
        found = set()
        frontier = {fid_hex}
        visited = set()
        for _ in range(max_depth):
            nxt = set()
            for cur in frontier:
                if cur in visited:
                    continue
                visited.add(cur)
                for cal in callers_of.get(cur, ()):
                    if cal in func_faces:
                        found |= func_faces[cal]
                    else:
                        nxt.add(cal)
            if found:
                break
            frontier = nxt
        return sorted(found)

    # 3. Montar job_si.json com nomes de arquivo exatos que o Britannia Relit procura!
    clips = []
    seen_files = set()
    helper_resolved_single = 0
    helper_resolved_multi = 0
    helper_unresolved = 0

    for ln in si["lines"]:
        sp_base = [p for p in ln["parts"] if p["kind"] == "speech"]
        if not sp_base:
            continue
        fid_hex = f"{ln['func']:04x}"
        base_id = ln["id"]

        # Determinar lista de variantes de texto (como no BG packplan)
        if ln.get("variants"):
            variants = list(zip(ln["variants"], ln.get("speak", ln["variants"])))
            use_hash = True
        else:
            variants = [(ln["text"], ln["text"])]
            use_hash = False

        fc = ln.get("face")
        if fc is not None:
            target_faces = [(fc, False)]
        else:
            cands = resolve_helper_faces(fid_hex)
            if len(cands) == 1:
                target_faces = [(cands[0], False)]
                helper_resolved_single += 1
            elif 1 < len(cands) <= 6:
                target_faces = [(c, True) for c in cands]
                helper_resolved_multi += 1
            else:
                # Se chamado por muitos NPCs (>6, tipo loja/companheiros), pega os 3 companheiros se presentes ou default
                party = [c for c in cands if c in (1, 2, 3)]
                if party:
                    target_faces = [(c, True) for c in party]
                    helper_resolved_multi += 1
                else:
                    target_faces = [(None, False)]
                    helper_unresolved += 1

        for t_fc, add_at in target_faces:
            fc_key = str(t_fc) if (t_fc is not None and str(t_fc) in cast_map) else "default"
            voice, style, fx, spk_name = cast_map[fc_key]
            for raw_txt, spk_txt in variants:
                # Extrair speech parts do texto variante
                var_parts = [p for p in packplan.split_parts(spk_txt) if p["kind"] == "speech"] if hasattr(packplan, "split_parts") else None
                if var_parts is None:
                    from relit_voices import usecode as uc_mod
                    var_parts = [p for p in uc_mod.split_parts(spk_txt) if p["kind"] == "speech"]
                if not var_parts:
                    continue
                fname = base_id
                if use_hash:
                    h = packplan.text_hash(raw_txt)
                    fname = f"{fname}_{h:08x}"
                if add_at and t_fc is not None:
                    fname = f"{fname}@{t_fc}"
                if fname in seen_files:
                    continue
                seen_files.add(fname)

                parts_out = []
                for p in var_parts:
                    txt_clean = p["text"].replace("{NAME}", "Avatar").strip()
                    if not txt_clean:
                        continue
                    pid = hashlib.sha1(f"{voice}|{style}|{fx}|{txt_clean}".encode("utf-8")).hexdigest()[:16]
                    parts_out.append({
                        "kind": "speech",
                        "id": pid,
                        "voice": voice,
                        "style": style,
                        "fx": fx,
                        "text": txt_clean,
                    })
                if parts_out:
                    clips.append({
                        "file": fname,
                        "face": t_fc,
                        "speaker": spk_name,
                        "fx": fx,
                        "parts": parts_out,
                    })

    # Contar unique part IDs (deduplicacao economiza API!)
    unique_parts = {}
    for c in clips:
        for p in c["parts"]:
            unique_parts[p["id"]] = p

    job = {
        "clips": clips,
        "total_clips": len(clips),
        "unique_parts": len(unique_parts),
    }
    json.dump(job, open(os.path.join(WORK_SI, "job_si.json"), "w", encoding="utf-8"), ensure_ascii=False)

    fx_counts = collections.Counter(c["fx"] for c in clips)
    print(f"=== ELENCO E JOB SERPENT ISLE PRONTOS ===")
    print(f"Total faces no si_cast_map.json: {len(cast_map)-1} (overrides exatos: {len(EXACT_CAST)}, auto F={fem_cnt}, auto M={masc_cnt})")
    print(f"Helpers resolvidos: 1-chamador={helper_resolved_single}, multi-chamador(@face)={helper_resolved_multi}, default={helper_unresolved}")
    print(f"Total clipes finais no job_si.json: {len(clips)}")
    print(f"Partes UNICAS para gerar na Batch API (deduplicadas): {len(unique_parts)}")
    print(f"Distribuicao por FX: {dict(fx_counts)}")


if __name__ == "__main__":
    main()
