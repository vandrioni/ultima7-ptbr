// Gera as mesmas 3 falas do Iolo com varias vozes da ElevenLabs, para comparar de ouvido.
import fs from 'node:fs';
const env = fs.readFileSync('C:/Games/Ultima/voz_pt/.env', 'utf8').match(/^ELEVENLABS_API_KEY=(.*)$/m);
const chave = env[1].trim().replace(/^"|"$/g, '');
const VOZES = { 'Clone_Iolo': 'HZCam3EvjsEqPUlSAjOD', 'Manoel_Lopes': 'zoe2cQFqDDW4DteHDEWI', 'Moutella': 'X3j2R63Qu4Gdv6dsU2hB', 'Sergio_bonachao': 'RGbeQtiShYRDVCrd9b9w',
  'Papai_Noel': 'mBxe7tYxRAMLpIP3fPEp', 'Begonsi': 'zJ72ys7tsUtDi2rbhNPg', 'Jairo_Moraes': '362PVGN0qz9gh4Hb4qdA' };
const FALAS = ['Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está!',
  'Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic!',
  'Horrível, não é? Pelo que ouvi, nem Christopher nem Inamo mereciam morte tão macabra. Deverias perguntar a todos na cidade sobre isso.'];
const SAIDA = 'C:/Games/Ultima/voz_pt/eleven/comparar';
fs.mkdirSync(SAIDA, { recursive: true });
let total = 0;
for (const [nome, id] of Object.entries(VOZES)) for (let i = 0; i < FALAS.length; i++) {
  const arq = `${SAIDA}/${nome}_${i + 1}.mp3`;
  if (fs.existsSync(arq)) continue;
  const r = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${id}?output_format=mp3_44100_128`, { method: 'POST',
    headers: { 'xi-api-key': chave, 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: FALAS[i], model_id: 'eleven_multilingual_v2', language_code: 'pt' }) });
  if (!r.ok) { console.log('ERRO', nome, r.status, (await r.text()).slice(0, 200)); continue; }
  fs.writeFileSync(arq, Buffer.from(await r.arrayBuffer())); total += FALAS[i].length;
}
console.log('caracteres enviados:', total);
