# Monta um pacote do Relit a partir de um job e de uma pasta de partes.
#   python empacotar.py <job.json> <pasta_partes> <pasta_pacote>
# Partes em .mp3 (ElevenLabs) viram .wav antes. O OGG sai na qualidade alta do Vorbis.
import sys, os, glob
sys.path.insert(0, r'C:\Games\Ultima\voice_studio_src')
import soundfile as sf
from relit_voices import pack
job, partes, destino = sys.argv[1:4]
for mp3 in glob.glob(os.path.join(partes, '*.mp3')):
    wav = mp3[:-4] + '.wav'
    if not os.path.exists(wav) or os.path.getmtime(wav) < os.path.getmtime(mp3):
        w, sr = sf.read(mp3, dtype='float32')
        sf.write(wav, w, sr, subtype='FLOAT')
escrever = sf.write
def escrever_alta(arq, dados, sr, **kw):
    if kw.get('format') == 'OGG':
        kw['compression_level'] = 0.0    # 0 = qualidade maxima do Vorbis
    return escrever(arq, dados, sr, **kw)
pack.sf.write = escrever_alta
os.makedirs(destino, exist_ok=True)
print(pack.build(job, partes, destino, os.path.join(partes, 'nao_existe.json'), False))
