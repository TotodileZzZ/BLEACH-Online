"""A PSN "nova" (sessionManager) para os jogos do PS4/PS5, em cima das mesmas salas do PC.
Quadros: 20 pedido web -> 120 resposta; 121 aviso; 21/22 ligar/desligar conexao -> 122.

Uma sala e sempre uma salas.Sala. O que so existe na PSN fica em sala.ps (dict) e em sala.pj[conta] (cada jogador)."""
import asyncio, json, struct, time, uuid
from urllib.parse import unquote
from salas import T, R
import ponte
class Http(Exception): pass
def agora(): return str(int(time.time() * 1000))
PLAT = {1: 'PS5', 2: 'PS4', 3: 'PS5'}                    # plataforma do HELLO -> nome (o PC se apresenta como PS5: o jogo ja aceita os dois)
NUM = {'PS4': 3, 'PS5': 5}                               # nome -> numero no endereco do jogador (Par.plat)
EV = 'psn:sessionManager:'
class Psn:
    def __init__(s, salas, log): s.S = salas; s.log = log; s.bruto = None; s.sid = {}; s.ligados = {}
    # ---- salas ----
    def ps(s, sala):
        """garante a parte PSN de uma sala (as criadas no PC ganham aqui)"""
        if not hasattr(sala, 'ps'):
            i = str(uuid.UUID(int=sala.id << 64 | 0x4000_0000_0000_0000 | sala.id & 0xffffffff)); sala.sid = i; sala.pj = {}; sala.criada = agora()
            sala.ps = {'maxPlayers': 6, 'maxSpectators': 0, 'joinDisabled': False, 'supportedPlatforms': ['PS4', 'PS5'], 'searchable': True, 'searchIndex': 'Room_Match', 'searchAttributes': {}}
            s.sid[i] = sala
        return sala
    def por(s, sid):
        x = s.sid.get(sid)
        if x and x.id in s.S.salas: return x
        s.sid.pop(sid, None); raise Http(404, 2269185)
    def jogador(s, sala, i):
        c, d = sala.gente[i]; j = sala.pj.setdefault(i, {}); p = PLAT.get(c.plat, 'PS4')
        o = {'accountId': str(c.conta), 'onlineId': c.texto, 'platform': p, 'joinTimestamp': j.get('joinTimestamp') or j.setdefault('joinTimestamp', agora()), 'natType': 2, 'joinState': 'JOINED'}
        if j.get('customData1') is not None: o['customData1'] = j['customData1']
        return o
    def foto(s, sala):
        s.ps(sala); s.do_pc(sala); p = sala.ps
        o = {'sessionId': sala.sid, 'createdTimestamp': sala.criada, 'maxPlayers': p['maxPlayers'], 'maxSpectators': p.get('maxSpectators', 0), 'joinDisabled': not sala.aberta,
             'supportedPlatforms': p.get('supportedPlatforms', ['PS4', 'PS5']), 'member': {'players': [s.jogador(sala, i) for i in sala.gente], 'spectators': []},
             'representative': s.quem(sala, sala.dono), 'reservationTimeoutSeconds': 0, 'usePlayerSession': False, 'searchable': p.get('searchable', True), 'searchIndex': p.get('searchIndex', ''), 'searchAttributes': p.get('searchAttributes', {})}
        for k in ('customData1', 'customData2'):
            if p.get(k) is not None: o[k] = p[k]
        return o
    def quem(s, sala, i): c = sala.gente[i][0] if i in sala.gente else None; return {'accountId': str(c.conta) if c else '0', 'onlineId': c.texto if c else '', 'platform': PLAT.get(c.plat, 'PS4') if c else 'PS4'}
    # ---- PC <-> PSN ---- (preenchido pelo jogo: ver ponte.py)
    def do_pc(s, sala):
        """sala criada no PC: o que ela publicou, no formato da PSN"""
        if getattr(sala, 'da_psn', False): return
        try: v = ponte.pc_ps4(sala.dados, sala.max)
        except (ValueError, struct.error) as e: s.log(f'dados da sala do PC que nao entendi: {e}'); v = None
        if v: sala.ps.update(searchAttributes=v[1], customData1=v[2], searchIndex=ponte.MODO.get(v[0], ''), searchable=True)
        else: sala.ps['searchIndex'] = '?'
    def para_pc(s, sala):
        if not getattr(sala, 'da_psn', False): return
        try: sala.dados.update(ponte.ps4_pc(sala.ps.get('searchAttributes', {}), sala.ps.get('customData1')))
        except (ValueError, struct.error, IndexError) as e: s.log(f'dados da sala do PS4 que nao entendi: {e}')
    # ---- avisos ----
    def avisa(s, sala, tipo, de, extra=None, so=None):
        # de = cliente que causou
        d = json.dumps({'sessionId': sala.sid, **(extra or {})}, separators=(',', ':'))
        alvo = [so] if so else [c for i, (c, _) in sala.gente.items()]
        for c in alvo:
            if c.plat >= 2: c.manda(121, T(EV + tipo) + struct.pack('<QB', de.conta, NUM[PLAT.get(de.plat, 'PS5')]) + T(de.texto) + struct.pack('<Q', c.conta) + T(c.texto) + T(d))
    def mudou(s, sala, c, oque):
        """chamado pelas salas: entrou | saiu | dono | dados | jogador"""
        s.ps(sala); P = {'accountId': str(c.conta), 'onlineId': c.texto, 'platform': PLAT.get(c.plat, 'PS4')}
        if oque == 'entrou':
            s.avisa(sala, 'gs:m:players:created', c, {'member': {'players': [P]}})
            if c.plat < 2: s.junta(sala, c)              # o PC nao "ativa" a sala: ja esta pronto
        elif oque == 'saiu':
            sala.pj.pop(c.id, None); s.avisa(sala, 'gs:m:players:deleted', c, {'member': {'players': [P]}, 'cause': 'LEFT'}); s.corta(sala, c)
            if c.plat >= 2: s.avisa(sala, 'gs:m:players:deleted', c, {'member': {'players': [P]}, 'cause': 'LEFT'}, so=c)
        elif oque == 'dono': s.avisa(sala, 'gs:representative:updated', c, {'representative': s.quem(sala, sala.dono)})
        elif oque == 'dados': s.avisa(sala, 'gs:customData1:updated', c)
    # ---- conexao entre jogadores ----
    def con(s, a, b, sala, ev):
        if a.plat >= 2: a.manda(122, struct.pack('<BQB', ev, b.conta, NUM[PLAT.get(b.plat, 'PS4')]) + T(sala.sid))
    def pronto(s, sala, c): return c.plat < 2 or (sala.id, c.id) in s.ligados
    def liga(s, c, b):
        sid = R(b).t().decode('utf8', 'replace')
        try: sala = s.por(sid)
        except Http: s.log(f'{c.nome}: conexao com sala que nao existe'); return
        if c.id not in sala.gente: s.log(f'{c.nome}: conexao sem estar na sala'); return
        s.ligados[sala.id, c.id] = 1
        s.junta(sala, c)
    def junta(s, sala, c):
        """abre a conexao entre c e quem ja esta pronto; com folga, para o jogo atualizar a lista de jogadores antes"""
        def abre(o):
            if all(x.id in sala.gente and sala.gente[x.id][0] is x and s.pronto(sala, x) for x in (c, o)): s.con(c, o, sala, 1); s.con(o, c, sala, 1)
        for o, _ in list(sala.gente.values()):
            if o is not c and s.pronto(sala, o): asyncio.get_running_loop().call_later(0.4, abre, o)
    def corta(s, sala, c):
        s.ligados.pop((sala.id, c.id), None)
        for o, _ in list(sala.gente.values()):
            if o is not c: s.con(o, c, sala, 0); s.con(c, o, sala, 0)
    def desliga(s, c, b):
        x = s.sid.get(R(b).t().decode('utf8', 'replace'))
        if x and (x.id, c.id) in s.ligados: s.corta(x, c)
    # ---- pedidos ----
    def pedido(s, c, b):
        r = R(b); seq = r.f('I'); met = r.t().decode('utf8', 'replace'); cam = r.t().decode('utf8', 'replace'); cab = {}; depois = []
        for l in r.t().decode('utf8', 'replace').split('\n'):
            k, _, v = l.partition(':'); cab[k.strip().lower()] = v.strip()
        corpo = r.resto()
        if s.bruto: s.bruto.write(f'{time.strftime("%H:%M:%S")} {c.nome} {met} {cam} {cab}\n{corpo.decode("utf8", "replace")}\n'); s.bruto.flush()
        try:
            j = json.loads(corpo) if corpo.strip() else {}
            cam = cam.partition(':')[2]; cam, _, q = cam.partition('?'); q = dict((unquote(k), unquote(v)) for k, _, v in (x.partition('=') for x in q.split('&') if x))
            st, x = s.rota(c, met.upper(), [unquote(p) for p in cam.strip('/').split('/')], q, cab, j if isinstance(j, dict) else {}, depois)
        except Http as e: st, x = e.args[0], {'error': {'code': e.args[1] if len(e.args) > 1 else 2269184, 'message': 'erro'}}
        except (KeyError, ValueError, TypeError, AttributeError, IndexError) as e: s.log(f'{c.nome}: pedido estranho {met} {cam[:80]}: {type(e).__name__} {e}'); st, x = 400, {'error': {'code': 2269184, 'message': 'pedido invalido'}}
        d = b'' if x is None else json.dumps(x, separators=(',', ':')).encode()
        if s.bruto: s.bruto.write(f'  -> {st} {d.decode()}\n'); s.bruto.flush()
        c.manda(120, struct.pack('<IH', seq, st) + d)
        for f in depois: f()
    def poe_jogador(s, sala, c, p):
        j = sala.pj.setdefault(c.id, {})
        for k in ('customData1', 'natType'):
            if k in p: j[k] = p[k]
    def rota(s, c, met, p, q, cab, j, depois):
        n = len(p)
        if n < 2: raise Http(404)
        if p[1] == 'gameSessions':
            if n == 2 and met == 'POST':
                r = []
                for g in j['gameSessions']:
                    m = max(1, min(int(g.get('maxPlayers', 2)), 64)); sala = s.S.nova(c, m, 2 if g.get('searchable', True) else 1); s.ps(sala); sala.da_psn = True
                    sala.ps.update({k: v for k, v in g.items() if k != 'member'}); sala.aberta = not g.get('joinDisabled', False)
                    if ponte.MODO[0] == g.get('searchIndex'): sala.max = max(1, min(m, int(g.get('searchAttributes', {}).get('integer3', m))))
                    for x in (g.get('member') or {}).get('players') or [{}]: s.poe_jogador(sala, c, x); break
                    sala.tranca = True; s.S.entra(c, sala); sala.tranca = False; s.para_pc(sala); r.append(s.foto(sala))
                    depois.append(lambda x=sala: s.avisa(x, 'gameSession:created', c, so=c)); depois.append(lambda x=sala: s.mudou(x, c, 'entrou'))
                return 201, {'gameSessions': r}
            if n == 2 and met == 'GET':
                r = []
                for i in (cab.get('x-psn-session-manager-session-ids') or q.get('sessionIds') or '').split(','):
                    try: r.append(s.foto(s.por(i.strip())))
                    except Http: pass
                if not r: raise Http(404, 2269185)
                return 200, {'gameSessions': r}
            if n == 3 and p[2] == 'search' and met == 'POST':
                lim = max(1, min(int(q.get('limit', 50)), 100)); r = []
                for x in list(s.S.salas.values()):
                    s.ps(x); s.do_pc(x)
                    if x.aberta and x.tipo >= 2 and len(x.gente) < x.max and c.id not in x.gente and (not q.get('searchIndex') or q['searchIndex'] in (x.ps.get('searchIndex'), x.ps.get('searchIndex', '')[:10] if not getattr(x, 'da_psn', False) else None) or not getattr(x, 'da_psn', False) and q['searchIndex'].startswith(x.ps.get('searchIndex', '?'))) and all(s.serve(x, k) for k in j.get('conditions', [])): r.append({'sessionId': x.sid})
                s.log(f'{c.nome}: procura -> {len(r)} sala(s)'); return 200, {'gameSessions': r[:lim]}
            sala = s.por(p[2])
            if n == 3 and met == 'PATCH':
                if c.id not in sala.gente: raise Http(403)
                mudou = False
                for k, v in j.items():
                    if k == 'maxPlayers' and sala.ps.get('searchIndex') != ponte.MODO[0]: sala.max = max(1, min(int(v), 64))
                    elif k == 'joinDisabled': sala.aberta = not v
                    elif k == 'searchable': sala.tipo = 2 if v else 1
                    if k == 'searchAttributes': sala.ps.setdefault(k, {}).update(v)
                    else: sala.ps[k] = v
                    mudou |= k in ('customData1', 'customData2')
                    if k in ('customData1', 'customData2'): depois.append(lambda k=k: s.avisa(sala, f'gs:{k}:updated', c))
                s.para_pc(sala); s.S.publica(sala); return 204, None
            if n == 3 and met == 'DELETE': s.S.sai(c, sala.id); return 204, None
            if n == 5 and p[3] in ('member', 'members') and p[4] == 'players' and met == 'POST':
                if c.id not in sala.gente:
                    if len(sala.gente) >= sala.max: raise Http(403, 2269190)
                    if not sala.aberta: raise Http(403, 2269191)
                    for x in j.get('players') or [{}]: s.poe_jogador(sala, c, x); break
                    sala.tranca = True; s.S.entra(c, sala); sala.tranca = False; depois.append(lambda: s.mudou(sala, c, 'entrou'))
                return 201, {'players': [s.jogador(sala, c.id)]}
            if n == 5 and p[3] == 'members':
                o = c if p[4] == 'me' else s.S.contas.get(int(p[4])); i = o.id if o else None
                if i not in sala.gente: raise Http(404)
                if met == 'DELETE':
                    if i != c.id and sala.dono != c.id: raise Http(403)
                    depois.append(lambda o=sala.gente[i][0]: s.S.sai(o, sala.id)); return 204, None
                if met == 'PATCH':
                    s.poe_jogador(sala, sala.gente[i][0], j); s.para_pc(sala); depois.append(lambda: s.avisa(sala, 'gs:m:p:customData1:updated', o, {'member': {'players': [{'accountId': str(o.conta)}]}})); return 204, None
            if n == 4 and p[3] == 'representative' and met in ('PUT', 'PATCH', 'POST'): o = s.S.contas.get(int(j['accountId'])); s.S.troca_dono(sala, o.id if o else 0); return 204, None
            if n == 4 and p[3] == 'sessionMessage':
                depois.append(lambda: s.avisa(sala, 'gs:sessionMessage:created', c, {'payload': j.get('payload', '')})); return 204, None
            if n == 4 and p[3] == 'touch': return 204, None
        if p[1] == 'users':
            if p[-1] == 'gameSessions': return 200, {'gameSessions': [{'sessionId': s.ps(x).sid, 'platform': 'PS4'} for x in s.S.salas.values() if c.id in x.gente]}
            if p[-1] == 'playerSessions': return 200, {'playerSessions': []}
            if p[-1] == 'status': return 200, {'restricted': False}
        if p[1] == 'matches':                             # so estatistica da PSN: aceitamos e nao guardamos
            if n == 2 and met == 'POST': return 201, {'matchId': str(uuid.uuid4())}
            if n > 2 and met != 'GET': return 204, None
        s.log(f'{c.nome}: pedido que ainda nao conheco: {met} /{"/".join(p)}'); raise Http(404)
    def serve(s, sala, k):
        a = k['attribute']; v = str(k.get('value', '')); op = k.get('operator', 'EQUAL'); x = sala.ps.get('searchAttributes', {}).get(a.rpartition('.')[2])
        if x is None: return op == 'NOT_EQUAL'
        if isinstance(x, bool): x = 'true' if x else 'false'; v = v.lower()
        if op == 'EQUAL': return str(x) == v
        if op == 'NOT_EQUAL': return str(x) != v
        if op in ('IN', 'NOT_IN'): return (str(x) in [str(y) for y in k.get('values', [])]) == (op == 'IN')
        x, v = int(x), int(v); return {'GREATER_THAN': x > v, 'GREATER_THAN_OR_EQUAL': x >= v, 'LESS_THAN': x < v, 'LESS_THAN_OR_EQUAL': x <= v}.get(op, False)
