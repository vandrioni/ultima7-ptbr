// Cria vozes por descricao (Voice Design) na ElevenLabs e grava as previas para ouvir.
//   node eleven_design.mjs <prefixo>
import fs from 'node:fs';
const env = fs.readFileSync('C:/Games/Ultima/voz_pt/.env', 'utf8').match(/^ELEVENLABS_API_KEY=(.*)$/m);
const chave = env[1].trim().replace(/^"|"$/g, '');
const prefixo = process.argv[2] || 'iolo';
const DESCRICAO = 'Um bardo brasileiro idoso, de uns setenta e cinco anos, falando português do Brasil com sotaque brasileiro natural. ' +
  'Voz grave, calorosa e levemente rouca pela idade, teatral e bem-humorada, com um brilho de malícia, como um avô contador de histórias ao pé da lareira. Fala sem pressa, expressiva.';
const TEXTO = 'Eis que surge! Quem disse que a magia está morrendo? Aqui está a prova viva de que não está! ' +
  'Ah, mas Avatar! Espera até eu contar aos outros! Ficarão felizes em te ver! Bem-vindo a Trinsic! ' +
  'Horrível, não é? Pelo que ouvi, ninguém merecia morte tão macabra.';
const h = { 'xi-api-key': chave, 'Content-Type': 'application/json' };
let r = await fetch('https://api.elevenlabs.io/v1/text-to-voice/design?output_format=mp3_44100_128', { method: 'POST', headers: h,
  body: JSON.stringify({ voice_description: DESCRICAO, text: TEXTO, model_id: 'eleven_multilingual_ttv_v2' }) });
if (r.status === 404) r = await fetch('https://api.elevenlabs.io/v1/text-to-voice/create-previews?output_format=mp3_44100_128', { method: 'POST', headers: h,
  body: JSON.stringify({ voice_description: DESCRICAO, text: TEXTO }) });
const j = await r.json();
if (!r.ok) { console.log('ERRO', r.status, JSON.stringify(j).slice(0, 400)); process.exit(1); }
const lista = [];
j.previews.forEach((p, i) => {
  const arq = `C:/Games/Ultima/voz_pt/eleven/design/${prefixo}_${i + 1}.mp3`;
  fs.writeFileSync(arq, Buffer.from(p.audio_base_64, 'base64'));
  lista.push({ arquivo: arq, generated_voice_id: p.generated_voice_id });
});
fs.writeFileSync(`C:/Games/Ultima/voz_pt/eleven/design/${prefixo}.json`, JSON.stringify({ descricao: DESCRICAO, previas: lista }, null, 1));
console.log(lista.length, 'previas');
