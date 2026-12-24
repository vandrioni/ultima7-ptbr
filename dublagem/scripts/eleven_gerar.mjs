// Gera as falas de um job do Voice Studio na ElevenLabs.
//   node eleven_gerar.mjs <job.json> <voice_id> <pasta_saida> [modelo]
// Grava <id>.mp3 (44,1 kHz, 128 kbps: o melhor do plano Starter) por parte de fala; pula as que ja existem. A chave vem do .env (ELEVENLABS_API_KEY).
import fs from 'node:fs'; import path from 'node:path';
const [job, voz, saida, modelo = 'eleven_multilingual_v2'] = process.argv.slice(2);
const env = fs.readFileSync('C:/Games/Ultima/voz_pt/.env', 'utf8').match(/^ELEVENLABS_API_KEY=(.*)$/m);
const chave = env && env[1].trim().replace(/^"|"$/g, '');
fs.mkdirSync(saida, { recursive: true });
const wav = (pcm, sr) => { const h = Buffer.alloc(44); h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVEfmt ', 8);
  h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(sr, 24); h.writeUInt32LE(sr * 2, 28);
  h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(pcm.length, 40); return Buffer.concat([h, pcm]); };
const partes = JSON.parse(fs.readFileSync(job, 'utf8')).clips.flatMap(c => c.parts).filter(p => p.kind === 'speech');
let gastos = 0;
for (const p of partes) {
  const arq = path.join(saida, p.id + '.mp3');
  if (fs.existsSync(arq)) continue;
  const r = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${voz}?output_format=mp3_44100_128`, {
    method: 'POST', headers: { 'xi-api-key': chave, 'Content-Type': 'application/json' },
    body: JSON.stringify({ text: p.text, model_id: modelo, language_code: 'pt' }) });
  if (!r.ok) { console.log('ERRO', r.status, (await r.text()).slice(0, 300)); process.exit(1); }
  fs.writeFileSync(arq, Buffer.from(await r.arrayBuffer()));
  gastos += p.text.length; console.log('ok', p.id, p.text.slice(0, 50));
}
console.log('caracteres enviados:', gastos);
