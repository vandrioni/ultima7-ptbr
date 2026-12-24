# Dublagem do Relit PtBr

Scripts usados para dublar os dois jogos em português com o Gemini TTS (Batch API) e conferir pelo Whisper. Eles esperam a pasta `C:\Games\Ultima\voz_pt` (trabalho, elenco e pacotes) e uma chave do Gemini em `voz_pt\.env` (`GEMINI_API_KEY=...`), que não faz parte deste repositório.

Principais:

- `gemini_batch_blackgate.py`, `si_build_cast_and_job.py`, `si_batch_dialogos.py`: elenco, lotes e empacotamento (1,25x, OGG) dos dois jogos.
- `regravar_*`, `corrigir_*`, `si_*_batch.py`, `dublar_*`: regravações e falas especiais (Guardião, serpentes, efeitos).
- `si_trocar_vozes_repetidas.py`, `bg_trocar_vozes_repetidas.py`, `bg_plano_troca_completa.mjs`, `bg_trocar_vozes_completa.py`: troca das vozes que se repetiam na mesma cidade ou conversa por vozes brasileiras nativas da biblioteca do Gemini.
- `checkup_*.py`: conferência das falas pela transcrição.

Os áudios não estão aqui: ficam nos `.zip` da release `relit-2.1`.
