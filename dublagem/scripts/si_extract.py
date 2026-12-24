"""Extrator nativo de dialogos para Ultima VII Part Two: Serpent Isle + Silver Seed.
Usa a tabela de intrinsecos real do Serpent Isle (show_npc_face0=0x05, show_npc_face1=0x06,
remove_npc_face0=0x07, remove_npc_face1=0x08, add_answer=0x0c, get_npc_name=0x30,
item_say=0x4d/0x99, book_mode=0x6a/0xcd, is_pc_female=0x6f) e slots de rosto 0 e 1 reais.
"""
import collections
import json
import os
import re
import struct
import sys

sys.path.insert(0, r"C:\Games\Ultima\voice_studio_src")
from relit_voices import usecode as bg_uc
from relit_voices.npcnames import npc_names

SI_GAME = r"C:\Games\Ultima\Ultima_7_-_Serpent_Isle_Plus_Addon-IND"
WORK_SI = r"C:\Games\Ultima\voz_pt\work_si"
OPCODES = r"C:\Games\Ultima\voice_studio_src\data\u7opcodes.data"

ADDSI, PUSHS, PUSHI, PUSH, POP, CALL, ADDSV, SAY = 0x1c, 0x1d, 0x1f, 0x21, 0x12, 0x24, 0x2f, 0x33
CALLIS, CALLI, PUSHITEMREF, PUSHB = 0x38, 0x39, 0x3e, 0x44

I_SHOW_FACE = 0x03
I_REMOVE_FACE = 0x04
I_SHOW_FACE0 = 0x05
I_SHOW_FACE1 = 0x06
I_REMOVE_FACE0 = 0x07
I_REMOVE_FACE1 = 0x08
I_ITEM_SAY = (0x4d, 0x99)
I_BOOK_MODE = (0x6a, 0xcd)
I_GET_NPC_NAME = 0x30
I_IS_PC_FEMALE = 0x6f
AVATAR_FACE = 356


def si_face_arg(ins, k, owner):
    """Em Serpent Isle, show_npc_face0/1(npc, frame) empilha frame primeiro (k-2) e npc por ultimo (k-1)!"""
    for idx in (k - 1, k - 2):
        if idx < 0:
            continue
        _, op, arg = ins[idx]
        if op == PUSHITEMREF:
            return owner
        if op == PUSHI:
            v = struct.unpack("<h", arg)[0]
            if v < 0:
                return abs(v)
            if v == AVATAR_FACE:
                return AVATAR_FACE
            if idx == k - 1 and v > 0:
                return v
    return None


def main():
    os.makedirs(WORK_SI, exist_ok=True)
    uc_path = os.path.join(SI_GAME, "patch", "usecode")
    init_path = os.path.join(SI_GAME, "STATIC", "INITGAME.DAT")
    out_path = os.path.join(WORK_SI, "lines_si.json")

    # Monkeypatch SI intrinsic IDs for var_source/describe helpers in bg_uc
    bg_uc.I_GET_NPC_NAME = I_GET_NPC_NAME
    bg_uc.I_IS_PC_FEMALE = I_IS_PC_FEMALE

    sizes = bg_uc.opcode_sizes(OPCODES)
    names = npc_names(init_path)
    # Decode all functions
    buf = open(uc_path, "rb").read()
    funcs = [(fid, bg_uc.decode(body, sizes)) for fid, body in bg_uc.functions(buf)]
    funcs_strings = bg_uc.string_functions(funcs)

    lines, barks = [], []
    calls = {}
    for fid, (data, externs, nargs, ins) in funcs:
        owner = fid - 0x400 if 0x400 <= fid < 0x600 else None
        calls["%04x" % fid] = ["%04x" % e for e in externs]
        slot0, slot1 = None, None
        cur = owner  # fallback inicial para NPCs 0x400..0x5ff
        book = False
        pieces, vars_ = [], []
        for k, (off, op, arg) in enumerate(ins):
            if op == ADDSI:
                pieces.append(bg_uc.cstr(data, struct.unpack("<H", arg)[0]))
            elif op == ADDSV:
                src = bg_uc.var_source(ins, k, externs, nargs, data)
                vars_.append(src)
                pieces.append("{%d}" % (len(vars_) - 1))
            elif op == SAY:
                text = "".join(pieces)
                pieces = []
                if book or not text.strip():
                    vars_ = []
                    continue
                pages = [p for p in re.split(r"~~?", text)]
                for s, page in enumerate(pages):
                    clean = page.replace("*", " ").strip()
                    if not clean:
                        continue
                    used = [int(v) for v in re.findall(r"\{(\d+)\}", clean)]
                    lines.append({
                        "id": "%04x_%04x_%d" % (fid, off, s),
                        "vars": {str(v): list(vars_[v]) for v in used},
                        "func": fid,
                        "off": off,
                        "seg": s,
                        "face": cur,
                        "owner": owner,
                        "text": clean,
                        "parts": bg_uc.split_parts(clean),
                    })
                vars_ = []
            elif op in (CALLIS, CALLI):
                intr = struct.unpack_from("<H", arg)[0]
                if intr in (I_SHOW_FACE, I_SHOW_FACE0):
                    face = si_face_arg(ins, k, owner)
                    if face is not None:
                        slot0 = face
                        cur = face
                elif intr == I_SHOW_FACE1:
                    face = si_face_arg(ins, k, owner)
                    if face is not None:
                        slot1 = face
                        cur = face
                elif intr == I_REMOVE_FACE0:
                    slot0 = None
                    cur = slot1 if slot1 is not None else owner
                elif intr == I_REMOVE_FACE1:
                    slot1 = None
                    cur = slot0 if slot0 is not None else owner
                elif intr == I_REMOVE_FACE:
                    face = si_face_arg(ins, k, owner)
                    if face == slot1:
                        slot1 = None
                        cur = slot0 if slot0 is not None else owner
                    elif face == slot0:
                        slot0 = None
                        cur = slot1 if slot1 is not None else owner
                elif intr in I_BOOK_MODE:
                    book = True
                elif intr in I_ITEM_SAY:
                    for o2, op2, a2 in ins[max(0, k - 3):k]:
                        if op2 == PUSHS:
                            barks.append({
                                "func": fid, "off": o2, "owner": owner,
                                "text": bg_uc.cstr(data, struct.unpack("<H", a2)[0]),
                            })

    for ln in lines:
        ln["speaker"] = bg_uc.face_name(ln["face"], names)
        bg_uc.add_variants(ln, funcs_strings)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"lines": lines, "barks": barks, "npc_names": names, "calls": calls}, f, ensure_ascii=False)

    sp_lines = [ln for ln in lines if any(p["kind"] == "speech" for p in ln["parts"])]
    by_face = collections.Counter(ln["face"] for ln in sp_lines)
    none_cnt = by_face.get(None, 0)
    print(f"Extraido SI com sucesso! Total pages={len(lines)}, com fala={len(sp_lines)}, barks={len(barks)}")
    print(f"Faces distintos com fala: {len(by_face)} (sem face/None: {none_cnt})")
    print("Top 25 personagens (face -> nome -> falas):")
    for fc, cnt in by_face.most_common(25):
        print(f"  face={str(fc):4s} ({str(bg_uc.face_name(fc, names)):20s}): {cnt:4d} falas")


if __name__ == "__main__":
    main()
