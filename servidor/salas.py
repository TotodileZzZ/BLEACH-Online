"""Salas e repasse da luta. TCP, quadros: u32 tamanho, u8 tipo, dados (little-endian). Textos: u16 tamanho + bytes."""
import asyncio, struct, time
import ponte
def T(b): b = b if isinstance(b, bytes) else b.encode(); return struct.pack('<H', len(b)) + b
class R:
    def __init__(s, b): s.b = b; s.i = 0
    def f(s, k):
        v = struct.unpack_from('<' + k, s.b, s.i); s.i += struct.calcsize('<' + k); return v[0]
    def t(s):
        n = s.f('H'); v = s.b[s.i:s.i + n]
        if len(v) != n: raise ValueError('texto cortado')
        s.i += n; return v
    def resto(s): return s.b[s.i:]
class Sala:
    def __init__(s, i, dono, maximo, tipo): s.id = i; s.dono = dono; s.max = maximo; s.tipo = tipo; s.aberta = True; s.dados = {}; s.gente = {}; s.tranca = False
    def foto(s):
        b = struct.pack('<QQIBBH', s.id, s.dono, s.max, s.tipo, s.aberta, len(s.dados)) + b''.join(T(k) + T(v) for k, v in s.dados.items())
        b += struct.pack('<H', len(s.gente))
        for i, (c, d) in s.gente.items(): b += struct.pack('<Q', i) + T(c.nome) + struct.pack('<H', len(d)) + b''.join(T(k) + T(v) for k, v in d.items())
        return b
class Salas:
    def __init__(s, log=print): s.salas = {}; s.gente = {}; s.prox = int(time.time()) & 0xffffffff; s.log = log; s.psn = None; s.contas = {}
    def todos(s, sala, tipo, b, menos=None):
        for i, (c, _) in list(sala.gente.items()):
            if i != menos: c.manda(tipo, b)
    def sai(s, c, i, bit=2):
        sala = s.salas.get(i)
        if not sala or c.id not in sala.gente: return
        del sala.gente[c.id]; s.log(f'sala {i:x}: {c.nome} saiu')
        if not sala.gente:
            if s.psn: s.psn.mudou(sala, c, 'saiu')
            del s.salas[i]; s.log(f'sala {i:x} acabou'); return
        trocou = sala.dono == c.id
        if trocou: sala.dono = next(iter(sala.gente)); s.log(f'sala {i:x}: novo dono {sala.gente[sala.dono][0].nome}')
        if s.psn:
            s.psn.mudou(sala, c, 'saiu')
            if trocou: s.psn.mudou(sala, sala.gente[sala.dono][0], 'dono')
        s.todos(sala, 104, sala.foto()); s.todos(sala, 105, struct.pack('<QQI', i, c.id, bit)); s.nomes()
    def nomes(s):
        """o nome identifica cada um nos consoles: se um PC tem o nome de um console, o PC aparece la com outro.
        Quem ja esta numa sala com um console so troca quando sair"""
        for c in s.gente.values():
            if c.plat >= 2 or any(c.id in x.gente and any(o.plat >= 2 for o, _ in x.gente.values()) for x in s.salas.values()): continue
            if any(o.plat >= 2 and o.texto.lower() == c.texto.lower() for o in s.gente.values()):
                v = c.texto; c.texto = ponte.nome_psn(c.nome[:13] + '_PC', {x.texto for x in s.gente.values() if x is not c}); s.log(f'{v} (PC) tem o nome de um console: la ele aparece como {c.texto}')
    def entra(s, c, sala):
        sala.gente[c.id] = (c, {})
        s.todos(sala, 104, sala.foto(), c.id); s.todos(sala, 105, struct.pack('<QQI', sala.id, c.id, 1), c.id)
        s.log(f'sala {sala.id:x}: {c.nome} entrou ({len(sala.gente)}/{sala.max})')
        if s.psn and not sala.tranca: s.psn.mudou(sala, c, 'entrou')
    def nova(s, c, maximo, tipo):
        s.prox = (s.prox + 1) & 0xffffffff; i = 0x0186000000000000 | s.prox; sala = s.salas[i] = Sala(i, c.id, maximo, tipo); return sala
    def publica(s, sala, quem=None): s.todos(sala, 104, sala.foto()); s.todos(sala, 110, struct.pack('<QQ', sala.id, quem or sala.id))
    def troca_dono(s, sala, i):
        if i in sala.gente and i != sala.dono:
            sala.dono = i; s.publica(sala)
            if s.psn: s.psn.mudou(sala, sala.gente[i][0], 'dono')
    def serve(s, sala, filtros):
        for tipo, k, v, cmp in filtros:
            x = sala.dados.get(k, b'')
            if tipo == 0:
                try: x = int(x or 0)
                except ValueError: x = 0
            if not {-2: x <= v, -1: x < v, 0: x == v, 1: x > v, 2: x >= v, 3: x != v}.get(cmp, True): return False
        return True
    def trata(s, c, tipo, b):
        r = R(b)
        if tipo == 1:
            conta = r.f('Q'); nome = r.t().decode('utf8', 'replace'); plat = r.f('B'); i = conta if plat < 2 else ponte.id_pc(conta); velho = s.gente.get(i)
            if velho and velho is not c: velho.fecha(); s.larga(velho)
            c.id = i; c.conta = conta; c.nome = nome; c.plat = plat; c.texto = nome[:16] if plat >= 2 else ponte.nome_psn(nome, {x.texto for x in s.gente.values() if x.plat < 2})
            s.gente[i] = c; s.contas[conta] = c; c.manda(101, b''); s.log(f'{nome} conectou ({ {1: "PC", 2: "PS4", 3: "PS5"}.get(plat, "?")})'); s.nomes(); return
        if tipo == 30:                                       # log de plugin que nao consegue gravar no console (PS5 nativo)
            if not c.log: c.log = open(time.strftime('dados/plugin_%m%d_%H%M%S.log'), 'ab', 0); s.log('log do plugin -> ' + c.log.name)
            if c.log.tell() < 8 << 20: c.log.write(b)
            return
        if c.id is None: raise ValueError('sem identificacao')
        if tipo == 8:
            d = r.f('Q'); o = s.gente.get(d) if c.plat < 2 else s.contas.get(d); p = r.resto()
            if not o or not p: return
            if ponte.lado(c) != ponte.lado(o):
                sala = next((x for x in s.salas.values() if c.id in x.gente and o.id in x.gente), None)
                if not sala: return
                L = ponte.leva(c, o, sala, p, s.log)
            else: L = [p]
            de = struct.pack('<Q', c.id if o.plat < 2 else c.conta)
            for x in L: o.manda(107, de + x)
        elif tipo == 20: s.psn.pedido(c, b)
        elif tipo == 21: s.psn.liga(c, b)
        elif tipo == 22: s.psn.desliga(c, b)
        elif tipo == 2:
            req, t, m = r.f('I'), r.f('I'), r.f('I'); sala = s.nova(c, max(1, min(m, 64)), t & 255); i = sala.id; s.entra(c, sala); c.manda(102, struct.pack('<IIQ', req, 1, i) + sala.foto())
        elif tipo == 3:
            req, i = r.f('I'), r.f('Q'); sala = s.salas.get(i)
            e = 2 if not sala else 1 if c.id in sala.gente else 4 if len(sala.gente) >= sala.max else 3 if not sala.aberta else 1
            if e == 1 and c.id not in sala.gente: s.entra(c, sala)
            c.manda(103, struct.pack('<IIQ', req, e, i) + (sala.foto() if e == 1 else b''))
        elif tipo == 4: s.sai(c, r.f('Q'))
        elif tipo == 7:
            req, m, n = r.f('I'), r.f('I'), r.f('B'); F = []
            for _ in range(n):
                t = r.f('B'); k = r.t(); v = r.f('i') if t == 0 else r.t(); F.append((t, k, v, r.f('i')))
            a = [x for x in s.salas.values() if x.aberta and x.tipo >= 2 and len(x.gente) < x.max and c.id not in x.gente and s.serve(x, F)][:m or 50]
            c.manda(106, struct.pack('<IH', req, len(a)) + b''.join(T(x.foto()) for x in a))
        else:
            i = r.f('Q'); sala = s.salas.get(i)
            if tipo == 11: c.manda(109, struct.pack('<QB', i, bool(sala)) + (sala.foto() if sala else b'')); return
            if not sala or c.id not in sala.gente: return
            if tipo == 6: k = r.t(); sala.gente[c.id][1][k] = r.t(); s.todos(sala, 104, sala.foto()); s.todos(sala, 110, struct.pack('<QQ', i, c.id))
            elif tipo == 9: s.todos(sala, 108, struct.pack('<QQ', i, c.id) + r.resto())
            elif c.id != sala.dono: return
            elif tipo == 5:
                k = r.t(); v = r.t()
                if v: sala.dados[k] = v
                else: sala.dados.pop(k, None)
                if s.psn and k[:1] in b'ib' and k[1:].isdigit(): s.psn.mudou(sala, c, 'dados')
                s.todos(sala, 104, sala.foto()); s.todos(sala, 110, struct.pack('<QQ', i, i))
            elif tipo == 10:
                q = r.f('B'); v = r.f('Q')
                if q == 0: sala.aberta = bool(v)
                elif q == 1: sala.max = max(1, min(v, 64))
                elif q == 2: sala.tipo = v & 255
                elif q == 3: s.troca_dono(sala, v)
                s.todos(sala, 104, sala.foto()); s.todos(sala, 110, struct.pack('<QQ', i, i))
    async def cliente(s, leitor, escritor):
        c = Cliente(escritor)
        try:
            while True:
                n = struct.unpack('<I', await asyncio.wait_for(leitor.readexactly(4), 60))[0]
                if not 1 <= n <= 1 << 21: break
                b = await leitor.readexactly(n)
                if b[0] != 12: s.trata(c, b[0], b[1:])
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, OSError): pass
        except (struct.error, ValueError) as e: s.log(f'{c.nome}: mensagem estranha ({e})')
        finally: s.larga(c); c.fecha()
    def larga(s, c):
        for i in [i for i, x in s.salas.items() if c.id in x.gente and x.gente[c.id][0] is c]: s.sai(c, i, 4)
        if s.contas.get(c.conta) is c: del s.contas[c.conta]
        if s.gente.get(c.id) is c: del s.gente[c.id]; s.log(f'{c.nome} desconectou')
class Cliente:
    def __init__(s, e):
        s.e = e; s.id = None; s.conta = None; s.nome = '?'; s.texto = '?'; s.plat = 0; s.log = None; so = e.get_extra_info('socket')
        if so: import socket; so.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    def manda(s, tipo, b):
        if not s.e.is_closing() and s.e.transport.get_write_buffer_size() < 1 << 22: s.e.write(struct.pack('<IB', len(b) + 1, tipo) + b)
    def fecha(s): s.e.close()
