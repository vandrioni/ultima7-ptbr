"""Corrige:
1. Fala do terremoto do Iolo (06FA -> 0903): "Nem tudo está bem em Britannia. Talvez Lord British saiba a razão por trás deste tremor."
2. Gargan "sextantes" (b0f5b1e474199232) e os outros 5 clipes de Trinsic que tiveram duracao suspeita (possiveis repeticoes/mistura de idioma),
   agora com instrucao explicita "strictly Brazilian Portuguese (pt-BR)" e numeros por extenso ("oitenta"), ja empacotados a 1.25x.
"""
import base64, io, json, os, re, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import gemini_batch_trinsic as g

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
SPEED = 1.25

OUTLIER_PIDS = [
    "b0f5b1e474199232",  # Gargan: Vendo sextantes por 80 moedas de ouro. Queres um?
    "5e1ee6202da2eadd",  # Gargan: Sim, esse navio passou a noite atracado.
    "1c45153c42470845",  # Gargan: Bem, vais ter de vir à oficina quando estiver aberta.
    "b084d6fae8721026",  # Apollonia: Não consegues carregar tudo isso, milorde!
    "10a1c9313369e677",  # Iolo: Não acho que Avatar perceba a gravidade da situação...
    "34008a504c2ddbba",  # Iolo: Desejo-te sorte para descobrir o que está acontecendo...
]

def synth(api_key, voice, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{g.MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}},
        },
    }
    for attempt in range(4):
        r = requests.post(url, headers={"x-goog-api-key": api_key, "Content-Type": "application/json"}, json=body, timeout=60)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(3 * (attempt + 1))
            continue
        r.raise_for_status()
        part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
        raw = base64.b64decode(part["data"])
        if "wav" in part.get("mimeType", ""):
            return sf.read(io.BytesIO(raw), dtype="float32")
        return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, 24000
    raise RuntimeError(f"Erro TTS: {r.status_code} {r.text[:200]}")

def write_ogg_speed(dst, w, sr, speed=SPEED):
    cmd = [
        FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "pipe:0",
        "-filter:a", f"atempo={speed:.3f}",
        "-c:a", "libvorbis", "-q:a", "5", dst,
    ]
    subprocess.run(cmd, input=np.ascontiguousarray(w, dtype=np.float32).tobytes(), check=True)

def main():
    api_key = g.get_api_key()
    clips, parts = g.load_trinsic_data()

    # 1. Fala do terremoto do Iolo (06FA -> 0903)
    eq_prompt = (
        "[strictly Brazilian Portuguese (pt-BR), warm gravelly elderly Brazilian bard, concerned and serious] "
        "Nem tudo está bem em Britânia. Talvez Lorde British saiba a razão por trás deste tremor."
    )
    w_eq, sr_eq = synth(api_key, "Enceladus", eq_prompt)
    w_eq = g.level(g.gentle_trim(w_eq, sr_eq))
    for name in (
        "0903_003c_0_f1f4508f@1.ogg",
        "0903_0052_0_f1f4508f@1.ogg",
        "0903_003c_0_e10568bf@1.ogg",
        "0903_0052_0_e10568bf@1.ogg",
    ):
        write_ogg_speed(os.path.join(g.PACK_DIR, name), w_eq, sr_eq)
    print(f"[Terremoto Iolo] gravado ({len(w_eq)/sr_eq/SPEED:.2f}s a {SPEED}x)", flush=True)

    # 2. Regrava Gargan "sextantes" + outros 5 outliers de Trinsic
    for pid in OUTLIER_PIDS:
        vid, text, is_w = parts[pid]
        gem_voice, base_dir = g.TRINSIC_CAST[vid]
        txt_clean = re.sub(r"\b80\b", "oitenta", g.phonetic_ptbr(text))
        prompt = f"[strictly Brazilian Portuguese (pt-BR), never English or Spanish, {base_dir}] {txt_clean}"
        w, sr = synth(api_key, gem_voice, prompt)
        w = g.gentle_trim(w, sr)
        sf.write(os.path.join(g.PARTS_WAV_DIR, f"{pid}.wav"), w, sr, subtype="PCM_16")
        # Reempacota todos os clipes que usam esse pid
        for c in clips:
            sp = [p for p in c["parts"] if p["kind"] == "speech"]
            if any(p["id"] == pid for p in sp):
                pieces = []
                for p in sp:
                    wp, srp = sf.read(os.path.join(g.PARTS_WAV_DIR, f"{p['id']}.wav"), dtype="float32")
                    wp = g.level(wp, target_rms=0.048 if parts[p["id"]][2] else 0.078)
                    if pieces:
                        pieces.append(np.zeros(int(0.24 * srp), dtype=np.float32))
                    pieces.append(wp)
                dst = os.path.join(g.PACK_DIR, f"{c['file']}.ogg")
                write_ogg_speed(dst, np.concatenate(pieces), srp)
                print(f"[Corrigido face={vid}] {c['file']}.ogg ({len(w)/sr/SPEED:.2f}s a {SPEED}x) | {text[:60]}", flush=True)

    print("TUDO CORRIGIDO!")

if __name__ == "__main__":
    main()
