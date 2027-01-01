#!/usr/bin/env bash
# compila out/pc (LLVM + bibliotecas do Visual Studio)
set -e
R="$(cd "$(dirname "$0")/.." && (pwd -W 2>/dev/null || pwd))"; CC="${CC:-/c/Program Files/LLVM/bin/clang.exe}"; mkdir -p "$R/out/pc"
F=(--target=x86_64-pc-windows-msvc -O2 -Wall -Wno-deprecated-non-prototype -D_CRT_SECURE_NO_WARNINGS -D_WINSOCK_DEPRECATED_NO_WARNINGS -Xclang --dependent-lib=libcmt)
"$CC" "${F[@]}" -shared -o "$R/out/pc/BLEACH-Online.dll" "$R/plugin_pc/plugin.c" -lws2_32
"$CC" "${F[@]}" -o "$R/out/pc/BLEACH-Online.exe" "$R/plugin_pc/inicia.c" -luser32 -ladvapi32 -Wl,/subsystem:windows
[ -f "$R/out/pc/BLEACH-Online.ini" ] || cp "$R/config/pc/BLEACH-Online.ini" "$R/out/pc/"
ls -la "$R/out/pc"
