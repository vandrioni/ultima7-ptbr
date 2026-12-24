#!/bin/bash
# Compila o Relit PtBr (ramo ptbr) no MSYS2 CLANG64 e monta a distribuicao em C:/Games/Ultima/Relit_PtBr_dist.
cd /c/Games/Ultima/relit_src || exit 1
make -f Makefile.mingw data/exult_flx.h data/exult_bg_flx.h data/exult_si_flx.h > compilar_dados.log 2>&1
make -j12 -f Makefile.mingw DISTPATH=C:/Games/Ultima/Relit_PtBr_dist dist > compilar.log 2>&1
echo "saida=$?" >> compilar.log
tail -5 compilar.log
