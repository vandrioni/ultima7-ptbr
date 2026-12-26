# Relit PtBr: alterações no Britannia Relit

`relit_ptbr.patch` tem todas as alterações sobre o Britannia Relit 0.3.2 (<https://github.com/britannia-relit/britannia-relit>, GPL v2): `git checkout v0.3.2` e `git apply relit_ptbr.patch`.

- `compilar_ptbr.sh`: compila no MSYS2 (ambiente CLANG64) e monta a distribuição.
- `ptbr/traduzir_relit.mjs`, `ptbr/msgs_novas_pt.txt`, `traduzir_fonte.mjs`: aplicam as traduções nos textos do Relit (menus, opções, mensagens).

Depois de rodar `ptbr/traduzir_relit.mjs`, volte o `data/exultmsg.txt` do repositório (`git checkout -- data/exultmsg.txt`): a parte (1) do script regrava esse arquivo e desfaz ajustes feitos à mão nas legendas do final.
