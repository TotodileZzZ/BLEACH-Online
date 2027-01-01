"""Ponte PC <-> PS4/PS5 do Bleach: numeros de jogador, dados da sala e mensagens da luta.

Dados da sala: a lista de atributos do jogo e a mesma. No PC cada numero vira i00, i01... e o bloco vira b00 (base64).
O bloco comeca com um ponteiro que ninguem usa (8 bytes) e o nome de quem criou: 40 bytes no PC, 32 no PS4. No PS4 os numeros vao em searchAttributes.integer1, 2... (para a
busca) e tudo junto, com o codigo de cada atributo, em customData1: base64 de "5,76,4,0,0,0,0,77,4,...". """
import base64, struct, time, zlib
import traduz as tr
MODO = {0: 'Room_Match', 1: 'Free_Match', 2: 'Rank_Match'}
# ordem dos atributos em cada modo; 'b' = bloco
ORDEM = {0: [76, 77, 'b', 79, 80], 1: [76, 'b'], 2: [76, 77, 'b', 78, 79, 80, 81, 82]}
BLOCO = 84
def id_pc(conta):
    """numero com cara de SteamID para um jogador do PS4/PS5 (contas de verdade da Steam ainda nao chegam a 2^31)"""
    return 0x0110000100000000 | 0x80000000 | zlib.crc32(struct.pack('<Q', conta)) & 0x7fffffff
def nome_psn(nome, usados):
    """nome aceito pela PSN: 3 a 16 letras simples, numeros, _ e -"""
    import unicodedata
    n = ''.join(x for x in unicodedata.normalize('NFKD', nome) if x.isascii() and (x.isalnum() or x in '_-'))[:16] or 'Jogador_PC'
    n = n if len(n) >= 3 else (n + '_PC'); b = n; k = 2
    while n in usados: n = b[:13] + '_' + str(k); k += 1
    return n
def le_custom(t):
    """customData1 -> [(codigo, bytes)]. O PS4 de verdade manda um zero no fim quando atualiza a sala"""
    v = [int(x) for x in base64.b64decode(t).split(b'\0')[0].decode().split(',')]; o = 1; r = []
    for _ in range(v[0]): k, n = v[o], v[o + 1]; r.append((k, bytes(v[o + 2:o + 2 + n]))); o += 2 + n
    return r
def faz_custom(a): v = [len(a)]; [v.extend([k, len(b), *b]) for k, b in a]; return base64.b64encode(','.join(map(str, v)).encode()).decode()
def b64(t): return base64.b64decode(t + b'=' * (-len(t) % 4))
def bloco_ps4(b): return bytes(8) + tr._nome(tr._txt(b[8:48]), 32) + b[48:] if len(b) == 64 else b
def bloco_pc(b): return bytes(8) + tr._nome(tr._txt(b[8:40]), 40) + b[40:] if len(b) == 56 else b
def pc_ps4(dados, maximo):
    """i00.../b00 do PC -> (modo, searchAttributes, customData1); None se a sala ainda nao tem os dados"""
    if b'i00' not in dados: return None
    N = {}
    for k, v in dados.items():
        if k[:1] == b'i' and k[1:].isdigit(): N[int(k[1:])] = int(v or 0)
    modo = N.get(0, 0)
    if modo == 0: N[2] = maximo                       # o PC nao publica o tamanho: usa o da propria sala
    ordem = ORDEM.get(modo, ORDEM[0]); num = [k for k in ordem if k != 'b']; a = []
    for k in ordem:
        if k == 'b':
            if b'b00' in dados: a.append((BLOCO, bloco_ps4(b64(dados[b'b00']))))
        elif num.index(k) in N: a.append((k, struct.pack('<i', N[num.index(k)])))
    return modo, {f'integer{i + 1}': v for i, v in sorted(N.items()) if i < 10}, faz_custom(a)
def ps4_pc(busca, custom):
    d = {b'world': b'65537', b'issuer': b'256', b'lobby': str(int(time.time())).encode()}
    for k, v in busca.items():
        if k.startswith('integer') and not isinstance(v, bool): d[b'i%02d' % (int(k[7:]) - 1)] = str(int(v)).encode()
    if d.get(b'i00') == b'0': d.pop(b'i02', None)     # como o PC faz
    if custom:
        n = 0
        for k, b in le_custom(custom):
            if len(b) != 4 or k >= BLOCO: d[b'b%02d' % n] = base64.b64encode(bloco_pc(b)).rstrip(b'='); n += 1
    return d
# ---- mensagens da luta ----
CONTA = {}                                            # (de, nome da mensagem) -> quantas, para o log
def anota(de, codigo, corpo, J, log):
    n = tr.nome_de(codigo, 'pc' if de.plat < 2 else 'ps4', J); k = (de.nome, n or f'DESCONHECIDA {codigo:08x} ({len(corpo)} bytes)'); v = CONTA[k] = CONTA.get(k, 0) + 1
    if v == 1: log(f'{de.nome} -> primeira {k[1]} ({len(corpo)} bytes)')
LADO = {2: 'ps4', 3: 'ps5'}
def lado(c): return LADO.get(c.plat, 'pc')
class Jog:
    def __init__(s, c): s.c = c; s.id = c.id; s.conta = c.conta; s.nome = c.nome; s.texto_ps4 = c.texto; s.texto_pc = str(c.id); s.curto = c.conta & 0xffff
_AVISOS = set()
def confere_ps5(de, codigo, corpo, J, log):
    """mostra no log, uma vez por valor, o que o PS5 poe nos lugares dos lutadores"""
    u = len(corpo) == 164 and any(tr.crc('UserData_' + x.texto_ps4) == codigo for x in J.j)     # a luta tem pacotes do mesmo tamanho
    if not u and not (codigo == tr.ROOM and len(corpo) == 281): return
    d = [('conta de ' + J.por('conta', q).nome if J.por('conta', q) else f'{q:x}') if q else '-' for q in (struct.unpack_from('<2Q', corpo, 0x94) if u else [struct.unpack_from('<Q', corpo, 0xC4 + 42 * i)[0] for i in range(2)])]
    k = (de.nome, 'jogador' if u else 'sala', *d)
    if d != ['-', '-'] and k not in _AVISOS and len(_AVISOS) < 200: _AVISOS.add(k); log(f'{de.nome}: lutadores nos dados de {k[1]}: {d[0]} / {d[1]}')
def leva(de, para, sala, pacote, log):
    """de/para: clientes; pacote: canal + dados. Devolve a lista de pacotes para quem recebe."""
    a, z = lado(de), lado(para)
    if a == z: return [pacote]
    J = tr.Sala([Jog(c) for c, _ in sala.gente.values()]); canal, p = pacote[0], pacote[1:]; r = []
    if a == 'pc':
        m, ok = tr.separa_pc(canal, p)
        if not ok and not (p and p[0] & 0x80): log(f'{de.nome}: pacote do PC que nao entendi: {p[:24].hex()}')
        for codigo, corpo in m: anota(de, codigo, corpo, J, log); k, b = tr.traduz('pc', z, codigo, corpo, J); r.append(bytes([canal]) + struct.pack('<I', k) + b)
    elif len(p) >= 4:
        c0 = struct.unpack_from('<I', p)[0]; anota(de, c0, p[4:], J, log)
        if a == 'ps5': confere_ps5(de, c0, p[4:], J, log)
        k, b = tr.traduz(a, z, c0, p[4:], J)
        if z != 'pc': return [bytes([canal]) + struct.pack('<I', k) + b]
        canal = 1 if canal == 1 else 0; r.append(bytes([canal]) + tr.monta_pc(canal, k, b))
    return r
