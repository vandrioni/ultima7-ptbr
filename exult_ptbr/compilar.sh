#!/bin/bash
# Compila o Exult (ramo atual) com o MSYS2 UCRT64. Uso: compilar.sh [limpo]
cd /c/Games/Ultima/exult_src/exult
if [ "$1" = "limpo" ]; then make -f Makefile.mingw clean > /dev/null 2>&1; fi
make -f Makefile.mingw -j12 Exult.exe > build.log 2>&1
echo "saida=$?"
grep -a ": error" build.log | head
ls -l Exult.exe
