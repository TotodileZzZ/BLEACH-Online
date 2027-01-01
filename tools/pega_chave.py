"""pega_chave.py <BLEACH_Rebirth_of_Souls.exe ou pasta do jogo>: acha, na SUA copia do jogo, a chave que cifra a conversa com o
servidor de contas e grava em servidor/chave.txt. So le o programa do jogo, nao muda nada nele."""
import hashlib, os, re, sys
CERTA = '2860f537806834edf0369319130d4da9b3ca4e377930667fd4b52152dc19c328'
if len(sys.argv) != 2: sys.exit(__doc__)
p = sys.argv[1]; p = os.path.join(p, 'BLEACH_Rebirth_of_Souls.exe') if os.path.isdir(p) else p
for x in set(re.findall(rb'(?<=\0)[0-9A-Za-z]{20}(?=\0)', open(p, 'rb').read())):
    if hashlib.sha256(x).hexdigest() == CERTA:
        d = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'servidor', 'chave.txt'))
        with open(d, 'wb') as f: f.write(x)
        print('chave gravada em', d); break
else: sys.exit('nao achei a chave: confira se e o programa do BLEACH Rebirth of Souls')
