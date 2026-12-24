import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const folder = path.dirname(fileURLToPath(import.meta.url));
const game = path.dirname(folder);
const [masterPath = path.join(folder, 'intro_guardiao_ptbr.wav'),
  originalPath = path.join(game, 'STATIC', 'INTROSND.DAT'),
  outputPath = path.join(game, 'patch', 'introsnd.dat')] = process.argv.slice(2);

const voc = fs.readFileSync(originalPath);
const block = voc.readUInt16LE(20);
const blockSize = voc.readUIntLE(block + 1, 3);
const payload = block + 6;
const samples = blockSize - 2;
if (voc.toString('ascii', 0, 19) !== 'Creative Voice File' ||
    voc[block] !== 1 || voc[block + 4] !== 163 || voc[block + 5] !== 0 ||
    samples !== 528000 || voc.length !== payload + samples + 1 ||
    voc[payload + samples] !== 0) {
  throw new Error('O INTROSND.DAT original não tem o formato esperado.');
}

const wav = fs.readFileSync(masterPath);
if (wav.toString('ascii', 0, 4) !== 'RIFF' || wav.toString('ascii', 8, 12) !== 'WAVE') {
  throw new Error('Exporte o áudio como WAV PCM mono de 16 bits a 10753 Hz.');
}

const chunks = new Map();
for (let offset = 12; offset + 8 <= wav.length;) {
  const name = wav.toString('ascii', offset, offset + 4);
  const size = wav.readUInt32LE(offset + 4);
  const start = offset + 8;
  if (start + size > wav.length) throw new Error('Bloco incompleto no WAV.');
  chunks.set(name, wav.subarray(start, start + size));
  offset = start + size + (size % 2);
}
const format = chunks.get('fmt ');
const audio = chunks.get('data');
if (!format || format.length < 16 || !audio ||
    format.readUInt16LE(0) !== 1 || format.readUInt16LE(2) !== 1 ||
    format.readUInt32LE(4) !== 10753 || format.readUInt16LE(14) !== 16 ||
    audio.length !== samples * 2) {
  throw new Error('O WAV precisa ter 528000 amostras, em PCM mono de 16 bits a 10753 Hz.');
}

for (let i = 0; i < samples; i++) {
  const value = Math.round(audio.readInt16LE(i * 2) / 256) + 128;
  voc[payload + i] = Math.max(0, Math.min(255, value));
}
fs.writeFileSync(outputPath, voc);
console.log(`Gravado ${outputPath} (${voc.length} bytes).`);
