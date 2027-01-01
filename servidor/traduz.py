"""Tradução das mensagens da luta entre o Bleach do PC e o do PS4 (os dois na versão 1.43).

PC  : cada pacote do Steam junta varias mensagens  [tamanho][u32 codigo][corpo]
PS4 : uma mensagem por pacote                      [u32 codigo][corpo]

O codigo e um CRC32 (valor inicial = tamanho do texto, sem inverter no fim) do nome da mensagem.
As mensagens da luta sao iguais nos dois. So duas mudam de desenho: RoomData e UserData_<jogador>.
As da luta (Action_...) tambem levam <jogador> no nome.
PS5 nativo: igual ao PS4, mas onde o PS4 guarda o numero curto do jogador (2 bytes) ele guarda a conta inteira (8 bytes).
<jogador> e o SteamID em decimal no PC e o nome da PSN (online id) no PS4.
"""
import functools, struct

_T = []
for _i in range(256):
    _c = _i
    for _ in range(8): _c = (_c >> 1) ^ 0xEDB88320 if _c & 1 else _c >> 1
    _T.append(_c)

@functools.lru_cache(maxsize=65536)                 # a luta manda centenas de mensagens por segundo
def crc(texto):
    b = texto.encode('utf-8', 'replace') if isinstance(texto, str) else bytes(texto)
    c = len(b)
    for x in b: c = _T[(c ^ x) & 255] ^ (c >> 8)
    return c

ROOM = crc('RoomData')
TAM = {'pc': {'room': 284, 'user': 161}, 'ps4': {'room': 269, 'user': 152}, 'ps5': {'room': 281, 'user': 164}}
PREFIXOS = ('UserData_', 'RTT_Send_', 'RTT_Recv_')
# da luta (classe SOnlineAction): Action_<tipo>_<jogador>_ ; o corpo e igual nos dois. RoomPacket nao leva jogador
LUTA = ('Connect', 'Sync', 'Chara', 'Result')
NOMES = tuple((p, '') for p in PREFIXOS) + tuple((f'Action_{t}_', '_') for t in LUTA)
FIXOS = {ROOM: 'RoomData', crc('RoomPacket'): 'RoomPacket'}

def nome_de(codigo, lado, sala):
    """nome da mensagem, para o log; None se desconhecida"""
    if codigo in FIXOS: return FIXOS[codigo]
    return next((p + x.nome + f for x in sala.j for p, f in NOMES if crc(p + getattr(x, 'texto_' + lado) + f) == codigo), None)


# ---------------------------------------------------------------- pacotes do PC
def separa_pc(canal, p):
    """[(codigo, corpo)] de um pacote do PC"""
    o, saida = 0, []
    while o < len(p):
        b = p[o]
        if b & 0x80: break                         # controle da propria biblioteca: nao e mensagem
        if not b & 0x40: n, h = (b & 0x3F) * 2, 1
        elif o + 1 >= len(p): break
        elif canal == 0:
            v = (b & 0x1F) << 8 | p[o + 1]
            if b & 0x20:
                if o + 2 >= len(p): break
                n, h = (v << 8) + 0x2040 + p[o + 2], 3
            else: n, h = (v * 2 + 1 if v < 0x40 else v + 0x40), 2
        else:
            v = (b & 0x3F) << 8 | p[o + 1]
            n, h = (v * 2 + 1 if v < 0x40 else v + 0x40), 2
        if n < 4 or o + h + n > len(p): break
        m = p[o + h:o + h + n]
        saida.append((struct.unpack_from('<I', m)[0], bytes(m[4:]))); o += h + n
    return saida, o == len(p)

def monta_pc(canal, codigo, corpo):
    n = len(corpo) + 4
    if n < 0x80: c = bytes([n >> 1]) if not n & 1 else bytes([0x40, n >> 1])
    else:
        v = n - 0x40; lim = 0x2000 if canal == 0 else 0x4000
        if v < lim: c = bytes([0x40 | v >> 8, v & 255])
        elif canal == 0:
            v = n - 0x2040; c = bytes([0x60 | v >> 16, v >> 8 & 255, v & 255])
        else: raise ValueError('mensagem grande demais para o canal rapido')
    return c + struct.pack('<I', codigo) + corpo


# ---------------------------------------------------------------- campos em bits
def _le(b, bit, n): return int.from_bytes(b, 'little') >> bit & (1 << n) - 1

def _campos(lista, b):
    v = int.from_bytes(b, 'little'); return [v >> p & (1 << n) - 1 for p, n in lista]

def _poe(lista, valores, tam):
    v = 0
    for (p, n), x in zip(lista, valores): v |= (x & (1 << n) - 1) << p
    return v.to_bytes(tam, 'little')

def _B(byte, bit, n): return byte * 8 + bit, n

# jogador: mesmos campos, na mesma ordem, em lugares diferentes
_UPC = [_B(0x30, 0, 13), _B(0x32, 0, 5), _B(0x33, 0, 4), _B(0x34, 0, 7), _B(0x35, 0, 3), _B(0x36, 0, 13), _B(0x38, 0, 13),
        _B(0x3A, 0, 6), _B(0x3B, 0, 8), _B(0x3C, 0, 8), _B(0x3D, 0, 8), _B(0x3E, 0, 9), _B(0x40, 0, 9), _B(0x42, 0, 9), _B(0x44, 0, 9),
        _B(0x46, 0, 4), _B(0x46, 4, 4), _B(0x47, 0, 4), _B(0x47, 4, 4), _B(0x48, 0, 8), _B(0x49, 0, 8),
        _B(0x4A, 0, 24), _B(0x4E, 0, 24), _B(0x52, 0, 24), _B(0x56, 0, 24), _B(0x5A, 0, 7),
        _B(0x5B, 0, 24), _B(0x5F, 0, 24), _B(0x63, 0, 24), _B(0x67, 0, 24), _B(0x6B, 0, 7),
        _B(0x6C, 0, 23), _B(0x70, 0, 1), _B(0x71, 0, 24), _B(0x75, 0, 14), _B(0x77, 0, 14), _B(0x79, 0, 14), _B(0x7B, 0, 14), _B(0x7D, 0, 8)]
_UPS = [_B(0x28, 0, 13), _B(0x28, 13, 5), _B(0x28, 18, 4), _B(0x28, 22, 7), _B(0x28, 29, 3), _B(0x28, 32, 13), _B(0x28, 45, 13),
        _B(0x28, 58, 6), _B(0x30, 0, 8), _B(0x31, 0, 8), _B(0x32, 0, 8), _B(0x33, 0, 9), _B(0x33, 9, 9), _B(0x33, 18, 9), _B(0x33, 27, 9),
        _B(0x33, 36, 4), _B(0x33, 40, 4), _B(0x33, 44, 4), _B(0x33, 48, 4), _B(0x3A, 0, 8), _B(0x3B, 0, 8),
        _B(0x3C, 0, 24), _B(0x3C, 24, 24), _B(0x3C, 48, 24), _B(0x3C, 72, 24), _B(0x3C, 96, 7),
        _B(0x49, 0, 24), _B(0x49, 24, 24), _B(0x49, 48, 24), _B(0x49, 72, 24), _B(0x49, 96, 7),
        _B(0x56, 0, 23), _B(0x56, 23, 1), _B(0x56, 24, 24), _B(0x56, 48, 14), _B(0x56, 62, 14), _B(0x56, 76, 14), _B(0x56, 90, 14), _B(0x63, 0, 8)]

# cabecalho da sala: contador de lutas (17 bits), cenario (9) e tres escolhas de 2 bits
_RPC = [_B(0x1E, 0, 17), _B(0x22, 0, 9), _B(0x24, 0, 2), _B(0x24, 2, 2), _B(0x24, 4, 2)]
_RPS = [_B(0x1E, 0, 17), _B(0x1E, 17, 9), _B(0x1E, 26, 2), _B(0x1E, 28, 2), _B(0x1E, 30, 2)]

def _txt(b): return b.split(b'\0')[0]
def _nome(n, tam):
    b = n if isinstance(n, bytes) else n.encode('utf-8')
    b = b[:tam - 1]
    while b:                                        # nao corta no meio de uma letra acentuada
        try: b.decode('utf-8'); break
        except UnicodeDecodeError: b = b[:-1]
    return b.ljust(tam, b'\0')


class Sala:
    """O que a tradução precisa saber da sala. jogadores: objetos com
    .id (SteamID que o PC ve), .conta (numero que o PS4 ve), .texto_pc, .texto_ps4 e .curto (numero do jogador na sala do PS4)"""
    def __init__(self, jogadores): self.j = list(jogadores)
    def por(self, campo, v):
        for x in self.j:
            if getattr(x, campo) == v: return x
    def por_nome(self, b, *campos):
        """campos na ordem de preferencia: o mesmo nome pode existir no PC e no console"""
        for k in campos or ('texto_ps4', 'nome'):
            for x in self.j:
                if _txt(b) == getattr(x, k).encode(): return x


def user_pc_ps4(b, sala, dono):
    v = _campos(_UPC, b); o = bytearray(_poe(_UPS, v, 152))
    o[0:32] = _nome(dono.texto_ps4, 32); o[0x20:0x28] = struct.pack('<Q', getattr(dono, 'conta', dono.id))
    for i in range(3):
        q, m = struct.unpack_from('<QB', b, 0x86 + 9 * i); struct.pack_into('<QB7x', o, 0x64 + 16 * i, q, m)
    rival = sala.por('id', struct.unpack_from('<Q', b, 0x7E)[0])
    struct.pack_into('<I', o, 0x94, rival.curto if rival else 0)
    return bytes(o)

def user_ps4_pc(b, sala, dono):
    v = _campos(_UPS, b); o = bytearray(_poe(_UPC, v, 161))
    o[0:40] = _nome(dono.nome, 40); o[0x28:0x30] = struct.pack('<Q', dono.id)
    for i in range(3):
        q, m = struct.unpack_from('<QB', b, 0x64 + 16 * i); struct.pack_into('<QB', o, 0x86 + 9 * i, q, m)
    n = struct.unpack_from('<I', b, 0x94)[0] & 0xFFFF; rival = sala.por('curto', n) if n else None
    struct.pack_into('<Q', o, 0x7E, rival.id if rival else 0)
    return bytes(o)

def _ordem(b, sala, de, para):
    r = b''
    for h in struct.unpack_from('<6I', b):
        x = next((x for x in sala.j if h and crc(getattr(x, de)) == h), None)
        r += struct.pack('<I', crc(getattr(x, para)) if x else 0)
    return r

def room_pc_ps4(b, sala):
    o = bytearray(_poe(_RPS, _campos(_RPC, b), 269))
    o[0:24] = _ordem(b, sala, 'texto_pc', 'texto_ps4'); o[0x18:0x1E] = b[0x18:0x1E]
    for i in range(3):
        a, c = 0x25 + 0x37 * i, 0x22 + 0x36 * i
        o[c:c + 5] = b[a:a + 5]
        x = sala.por('id', struct.unpack_from('<Q', b, a + 0x26)[0]) or sala.por_nome(b[a + 5:a + 38], 'nome', 'texto_ps4'); o[c + 5:c + 38] = _nome(x.texto_ps4 if x else _txt(b[a + 5:a + 38]), 33)
        q, m = struct.unpack_from('<QB', b, a + 0x2E); struct.pack_into('<QB7x', o, c + 0x26, q, m)
    for i in range(2):
        a, c = 0xCA + 0x29 * i, 0xC4 + 0x24 * i
        s = struct.unpack_from('<Q', b, a)[0]; x = sala.por('id', s) if s else None
        if x: struct.pack_into('<H', o, c, x.curto); o[c + 2:c + 35] = _nome(x.texto_ps4, 33)
    return bytes(o)

def room_ps4_pc(b, sala):
    o = bytearray(_poe(_RPC, _campos(_RPS, b), 284))
    o[0:24] = _ordem(b, sala, 'texto_ps4', 'texto_pc'); o[0x18:0x1E] = b[0x18:0x1E]
    for i in range(3):
        a, c = 0x25 + 0x37 * i, 0x22 + 0x36 * i
        o[a:a + 5] = b[c:c + 5]
        x = sala.por_nome(b[c + 5:c + 38]); o[a + 5:a + 38] = _nome(x.nome if x else _txt(b[c + 5:c + 38]), 33)
        struct.pack_into('<Q', o, a + 0x26, x.id if x else 0)
        q, m = struct.unpack_from('<QB', b, c + 0x26); struct.pack_into('<QB', o, a + 0x2E, q, m)
    for i in range(2):
        a, c = 0xCA + 0x29 * i, 0xC4 + 0x24 * i
        n = struct.unpack_from('<H', b, c)[0]; x = sala.por('curto', n) if n else None
        if x: struct.pack_into('<Q', o, a, x.id); o[a + 8:a + 41] = _nome(x.nome, 33)
    return bytes(o)


# ---- PS4 <-> PS5 nativo ----
def _curto_conta(n, sala): x = sala.por('curto', n) if n else None; return x.conta if x else 0
def _conta_curto(q, sala): x = sala.por('conta', q) if q else None; return x.curto if x else 0

def user_ps4_ps5(b, sala): return bytes(b[:0x94]) + struct.pack('<2Q', *(_curto_conta(n, sala) for n in struct.unpack_from('<2H', b, 0x94)))
def user_ps5_ps4(b, sala): return bytes(b[:0x94]) + struct.pack('<2H', *(_conta_curto(q, sala) for q in struct.unpack_from('<2Q', b, 0x94)))
# sala: os dois lutadores do fim (0xC4) sao { numero, nome 33, 0 }: numero de 2 bytes no PS4 (36 cada), conta de 8 no PS5 (42 cada)
def room_ps4_ps5(b, sala):
    o = bytes(b[:0xC4])
    for i in range(2): c = 0xC4 + 36 * i; o += struct.pack('<Q', _curto_conta(struct.unpack_from('<H', b, c)[0], sala)) + b[c + 2:c + 36]
    return o + b[0x10C:]
def room_ps5_ps4(b, sala):
    o = bytes(b[:0xC4])
    for i in range(2): c = 0xC4 + 42 * i; o += struct.pack('<H', _conta_curto(struct.unpack_from('<Q', b, c)[0], sala)) + b[c + 8:c + 42]
    return o + b[0x118:]

def _ps(de, codigo, corpo, sala):
    """entre PS4 e PS5 so essas duas mudam; o codigo fica"""
    if codigo == ROOM and len(corpo) == TAM[de]['room']: return (room_ps4_ps5 if de == 'ps4' else room_ps5_ps4)(corpo, sala)
    if len(corpo) == TAM[de]['user'] and any(crc('UserData_' + x.texto_ps4) == codigo for x in sala.j): return (user_ps4_ps5 if de == 'ps4' else user_ps5_ps4)(corpo, sala)
    return corpo

def traduz(de, para, codigo, corpo, sala):
    """de/para: 'pc', 'ps4' ou 'ps5'. Devolve (codigo, corpo) no formato de quem recebe."""
    if de == para: return codigo, corpo
    if de == 'ps5': return traduz('ps4', para, codigo, _ps('ps5', codigo, corpo, sala), sala)
    if para == 'ps5':
        codigo, corpo = traduz(de, 'ps4', codigo, corpo, sala); return codigo, _ps('ps4', codigo, corpo, sala)
    if codigo == ROOM:
        if len(corpo) != TAM[de]['room']: return codigo, corpo
        return codigo, (room_pc_ps4 if de == 'pc' else room_ps4_pc)(corpo, sala)
    td, tp = 'texto_' + de, 'texto_' + para
    for x in sala.j:
        for p, f in NOMES:
            if crc(p + getattr(x, td) + f) == codigo:
                if p == 'UserData_' and len(corpo) == TAM[de]['user']:
                    corpo = (user_pc_ps4 if de == 'pc' else user_ps4_pc)(corpo, sala, x)
                return crc(p + getattr(x, tp) + f), corpo
    return codigo, corpo
