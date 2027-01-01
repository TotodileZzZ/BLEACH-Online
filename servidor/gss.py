"""Respostas do servidor de contas do BLEACH Rebirth of Souls (o "GameConnect").
Pedido:   u16 id, 6 zeros, u32 1, u32 7, u32 versao, 32 letras (resumo), u32 tam, iv[8] + Blowfish-CBC
Resposta: u16 id+1, u16 0, u32 0, u32 1, u32 7, u32 versao, u32 tam, iv[8] + Blowfish-CBC (tudo big-endian)"""
import os, struct, sys, time, sqlite3
def _chave():
    """a chave vem da sua copia do jogo: python tools/pega_chave.py <exe do PC> grava o chave.txt"""
    try: return open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chave.txt'), 'rb').read().strip()
    except OSError: sys.exit('falta servidor/chave.txt: rode tools/pega_chave.py com o programa do jogo (ver README)')
CHAVE = _chave()

def _pi(n):                      # parte fracionaria de pi em palavras de 32 bits (tabelas do Blowfish)
    b = n * 32 + 64
    def atan(x):
        t = s = (1 << b) // x; k = 3; neg = True
        while t:
            t //= x * x; s += -(t // k) if neg else t // k; k += 2; neg = not neg
        return s
    f = (4 * (4 * atan(5) - atan(239)) - (3 << b)) >> 64
    return [(f >> (32 * (n - 1 - i))) & 0xffffffff for i in range(n)]

class Blowfish:
    base = None
    def __init__(s, chave):
        Blowfish.base = Blowfish.base or _pi(18 + 1024); T = Blowfish.base
        s.P = T[:18]; s.S = [T[18 + 256 * i:18 + 256 * (i + 1)] for i in range(4)]
        k = (chave * 8)[:72] if len(chave) * 8 >= 72 else chave * 72
        s.P = [p ^ struct.unpack_from('>I', k, 4 * i)[0] for i, p in enumerate(s.P)]; l = r = 0
        for i in range(0, 18, 2): l, r = s.enc(l, r); s.P[i], s.P[i + 1] = l, r
        for b in s.S:
            for i in range(0, 256, 2): l, r = s.enc(l, r); b[i], b[i + 1] = l, r
    def _f(s, x):
        a, b, c, d = s.S
        return ((((a[x >> 24] + b[x >> 16 & 255]) & 0xffffffff) ^ c[x >> 8 & 255]) + d[x & 255]) & 0xffffffff
    def enc(s, l, r, P=None):
        P = P or s.P
        for i in range(16): l ^= P[i]; r ^= s._f(l); l, r = r, l
        return r ^ P[17], l ^ P[16]
    def dec(s, l, r): return s.enc(l, r, s.P[::-1])
    def cifra(s, d, iv):
        d += b'\0' * (-len(d) % 8); a, b = struct.unpack('>II', iv); o = []
        for i in range(0, len(d), 8):
            x, y = struct.unpack_from('>II', d, i); a, b = s.enc(x ^ a, y ^ b); o.append(struct.pack('>II', a, b))
        return b''.join(o)
    def abre(s, d, iv):
        a, b = struct.unpack('>II', iv); o = []
        for i in range(0, len(d) - 7, 8):
            x, y = struct.unpack_from('>II', d, i); p, q = s.dec(x, y); o.append(struct.pack('>II', p ^ a, q ^ b)); a, b = x, y
        return b''.join(o)
BF = Blowfish(CHAVE)

class Leitor:
    def __init__(s, b): s.b = b; s.i = 0
    def n(s, k): v = int.from_bytes(s.b[s.i:s.i + k], 'big', signed=True); s.i += k; return v
    def s(s): n = s.n(4); v = s.b[s.i:s.i + n].decode('utf8', 'replace'); s.i += n; return v
def S(t): t = t.encode(); return struct.pack('>I', len(t)) + t
def U(v): return struct.pack('>Q', v & (1 << 64) - 1)
def agora(d=0): return time.strftime('%Y-%m-%d %H:%M:%S', time.gmtime(time.time() + d))

class Contas:
    def __init__(s, arq):
        s.db = sqlite3.connect(arq); s.db.execute('create table if not exists conta(id integer primary key, plataforma text unique, nome text, criada text)')
    def entra(s, plat, nome):
        with s.db:
            s.db.execute('insert or ignore into conta(plataforma,nome,criada) values(?,?,?)', (plat, nome, agora()))
            s.db.execute('update conta set nome=? where plataforma=?', (nome, plat))
        return s.db.execute('select id from conta where plataforma=?', (plat,)).fetchone()[0]

OK = b'\x01'; ZEROS = b'\0' * 256        # listas vazias e numeros zerados
def responde(contas, nome, corpo):
    """nome do pedido (sem a pasta) + conteudo aberto -> conteudo da resposta"""
    L = Leitor(corpo)
    if nome == 'generate_auth_key': return OK + S(os.urandom(16).hex())
    if nome == 'user_auth': return OK + b'\x01'
    if nome == 'ticket': return OK + S(os.urandom(16).hex())
    if nome == 'maintenance_message': return U(0) + S('')
    if nome == 'user_register':
        L.s(); L.n(2); L.n(1); L.s(); L.s(); plat = L.s(); apelido = L.s()
        return OK + S(agora()) + U(1000 + contas.entra(plat, apelido)) + U(0) * 3 + ZEROS
    if nome == 'get_season_info': return OK + S(agora()) + b'\x01\x01' + S(agora(-30 * 86400)) + S(agora(3650 * 86400)) + ZEROS
    if nome in ('load_user_info', 'get_character_use_rate_ranking', 'get_battle_score_ranking', 'get_boss_kill_num_ranking', 'get_straight_wins_ranking',
                'get_time_attack_ranking', 'get_winners_force_ranking', 'consume_soul_point', 'hakusyoseki_level_up'): return OK + ZEROS
    return OK + S(agora()) + ZEROS

def trata(contas, caminho, dado, log=print):
    nome = caminho.rsplit('/', 1)[-1].removesuffix('.php')
    if len(dado) < 0x40: raise ValueError('pedido curto')
    idm, a, b, c = struct.unpack_from('>H6xIII', dado); n = struct.unpack_from('>I', dado, 0x34)[0]; x = dado[0x38:0x38 + n]
    corpo = BF.abre(x[8:], x[:8]); r = responde(contas, nome, corpo); iv = os.urandom(8); r = iv + BF.cifra(r, iv)
    log(f'conta: {nome} ({len(corpo)} bytes)')
    return struct.pack('>HHIIIII', idm + 1, 0, 0, a, b, c, len(r)) + r
