"""Regrava os 9 clipes do Erethian listados em verificacao/faltam_voz.txt (Grupos A e B)
com a mesma voz Schedar + efeito sinistro/intimidador de mago anciao a 1.25x,
respeitando [pausa] como pausa real de 0.45s, e revalida todos + 04fa_0338_0.ogg no Whisper.
"""
import base64, io, os, subprocess, sys, time
import imageio_ffmpeg
import numpy as np
import requests
import soundfile as sf
import torch
from transformers import AutoModelForSpeechSeq2Seq, AutoProcessor

sys.path.insert(0, r"C:\Games\Ultima\voz_pt\scripts")
import corrigir_defeitos_blackgate as fix

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

ERETHIAN_9 = [
    ("009a_05ae_0.ogg", [
        "Diz-se até que seu crânio sozinho tinha o poder de destruir inimigos... ele deve ter fixado uma matriz mágica nele, terei de pesquisar isso.",
    ]),
    ("009a_05da_0.ogg", [
        "E isso tu fizeste, com a Espada Veloz, Enilno. Esse feito provavelmente terá canções entoadas pelo próximo éon.",
        "Mesmo que Iolo seja o único a cantá-las.",
    ]),
    ("009a_0757_0.ogg", [
        "Diziam ser um grande item de magia. Achaste isso também?",
    ]),
    ("009a_0789_0.ogg", [
        "Tanto poder que, mesmo estilhaçada, sua magia ainda fluía. É triste perder tal artefato.",
        "Muito melhor do que ter Mondain correndo por aí bagunçando as coisas, suponho.",
    ]),
    ("0696_014d_0.ogg", [
        "Não tem importância, assumirei a forma de um grande dragão para provar meus poderes...",
    ]),
    ("009a_0437_0.ogg", [
        "Tens o Pergaminho do Infinito entre os teus pertences?",
    ]),
    ("009a_0455_0.ogg", [
        "Preciso tocar o pergaminho para extrair o seu sentido. Caso contrário, não poderei ajudar-te nessa questão.",
    ]),
    ("009a_045c_0.ogg", [
        "Aqui está. Ora, parece estar escrito em um formato estranho. Poder-se-ia até chamar de uma espécie de código... Entendi! Aparentemente, o Talismã reside atualmente no Grande Vazio. Um plano um tanto distante do nosso. Se desejas obter acesso a esse vazio, precisarás forjar duas lentes: uma côncava e outra convexa. A luz focalizada através das lentes devidamente encantadas abrirá um conduíte entre o nosso reino e o vazio. Creio que este tratado fala de três Talismãs do Princípio que enviam um chamado ao Talismã do Infinito e o trazem para cá. Uma vez aqui, parece que seu único propósito é forçar uma força poderosa para dentro do vazio.",
        "Oh, não, Avatar... Não obterás mais nenhuma ajuda de mim. Posso ser cego, mas vejo através da tua farsa. Não te ajudarei a enviar o Núcleo para o vazio.",
    ]),
    ("009a_0490_0.ogg", [
        "Certa vez tentei criar uma espada de grande poder.",
        "Se desejas continuar meu trabalho, precisarás de algumas peças de equipamento de forja... E de um lugar para colocá-las... Conheço o lugar exato. Vem comigo e verei o que posso fazer para ajudar-te.",
    ]),
]


def pack_mage_ogg(wav_path, out_ogg, speed=1.25):
    a, sr_out = sf.read(wav_path, dtype="float32")
    if a.ndim > 1:
        a = a.mean(axis=1)
    p_main, p_sub = 0.89, 0.78
    fc = (
        f"[0:a]asplit=2[a1][a2];"
        f"[a1]asetrate={sr_out}*{p_main},aresample={sr_out},atempo={(1.0/p_main)*speed:.4f}[main];"
        f"[a2]asetrate={sr_out}*{p_sub},aresample={sr_out},atempo={(1.0/p_sub)*speed:.4f},lowpass=f=600,volume=0.15[sub];"
        f"[main][sub]amix=inputs=2:duration=first:normalize=0,"
        f"equalizer=f=105:t=q:w=1.2:g=3.5,"
        f"equalizer=f=2800:t=q:w=1.4:g=2.0,"
        f"aecho=0.88:0.84:32|72:0.18|0.09,"
        f"alimiter=limit=0.92[out]"
    )
    subprocess.run([
        FFMPEG, "-y", "-loglevel", "error",
        "-i", wav_path, "-filter_complex", fc, "-map", "[out]",
        "-c:a", "libvorbis", "-q:a", "5", out_ogg,
    ], check=True)


def synth(api_key, text):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{fix.MODEL}:generateContent"
    for attempt in range(4):
        r = requests.post(
            url,
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": "[português do Brasil, homem calmo] " + text}]}],
                "generationConfig": {
                    "responseModalities": ["AUDIO"],
                    "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Schedar"}}},
                },
            },
            timeout=90,
        )
        if r.status_code == 200:
            part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
            raw = base64.b64decode(part["data"])
            if "wav" in part.get("mimeType", "").lower():
                a, sr = sf.read(io.BytesIO(raw), dtype="float32")
            else:
                a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                sr = 24000
            return (a.mean(axis=1) if a.ndim > 1 else a), sr
        if r.status_code in (429, 500, 503):
            time.sleep(15 * (attempt + 1))
            continue
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:200]}")
    raise RuntimeError("Falhou apos 4 tentativas")


def main():
    api_key = fix.get_api_key()
    for fn, sections in ERETHIAN_9:
        all_segs = []
        sr_f = 24000
        for si, sec in enumerate(sections):
            if si > 0:
                all_segs.append(np.zeros(int(sr_f * 0.45), dtype=np.float32))
            chunks = fix.split_long(fix.clean_text_for_fix(sec), max_chars=130)
            for ci, ch in enumerate(chunks):
                if ci > 0:
                    all_segs.append(np.zeros(int(sr_f * 0.16), dtype=np.float32))
                a, sr_f = synth(api_key, ch)
                all_segs.append(a)
                time.sleep(6.2)
        wp = os.path.join(fix.PARTS_WAV_DIR, fn.replace(".ogg", "_erethian_fix.wav"))
        sf.write(wp, np.concatenate(all_segs), sr_f)
        pack_mage_ogg(wp, os.path.join(fix.PACK_DIR, fn), speed=1.25)
        print(f"Gravado {fn}", flush=True)

    proc = AutoProcessor.from_pretrained("openai/whisper-large-v3-turbo")
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        "openai/whisper-large-v3-turbo", dtype=torch.float16, attn_implementation="sdpa"
    ).to("cuda")
    model.eval()
    check_list = [fn for fn, _ in ERETHIAN_9] + ["04fa_0338_0.ogg"]
    for fn in check_list:
        w, sr = sf.read(os.path.join(fix.PACK_DIR, fn), dtype="float32")
        if w.ndim > 1:
            w = w.mean(axis=1)
        w16 = np.interp(np.linspace(0, len(w) - 1, int(len(w) * 16000 / sr)), np.arange(len(w)), w).astype(np.float32)
        inp = proc(w16, sampling_rate=16000, return_tensors="pt", padding="max_length", truncation=True)
        with torch.no_grad():
            ids = model.generate(inp.input_features.to("cuda", dtype=torch.float16), max_new_tokens=260, task="transcribe")
        print(f"  [{fn}] ({len(w)/sr:.2f}s) HYP: {proc.batch_decode(ids, skip_special_tokens=True)[0].strip()}", flush=True)


if __name__ == "__main__":
    main()
