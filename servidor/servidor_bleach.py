"""Servidor do BLEACH Rebirth of Souls: contas (HTTP) e salas/luta (TCP).
uso: python servidor_bleach.py [porta_http 30900] [porta_salas 30901] [banco]"""
import asyncio, sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gss, salas, psn
def log(t): print(time.strftime('%H:%M:%S'), t, flush=True)
async def http(contas, r, w):
    try:
        while True:
            cab = await asyncio.wait_for(r.readuntil(b'\r\n\r\n'), 60); L = cab.decode('latin1').split('\r\n'); m, cam, _ = L[0].split(' ', 2)
            h = {k.lower().strip(): v.strip() for k, _, v in (x.partition(':') for x in L[1:] if ':' in x)}; n = int(h.get('content-length', 0))
            if n > 1 << 20: break
            d = await r.readexactly(n)
            try: b = gss.trata(contas, cam.split('?')[0], d, log); st = '200 OK'
            except Exception as e: log(f'pedido recusado {m} {cam[:80]}: {type(e).__name__} {e}'); b = b''; st = '404 Not Found'
            w.write(f'HTTP/1.1 {st}\r\nContent-Type: application/octet-stream\r\nContent-Length: {len(b)}\r\n\r\n'.encode() + b); await w.drain()
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, asyncio.LimitOverrunError, OSError, ValueError): pass
    finally: w.close()
async def main(ph=30900, ps=30901, banco='dados/contas.db'):
    os.makedirs('dados', exist_ok=True); contas = gss.Contas(banco); S = salas.Salas(log); S.psn = psn.Psn(S, log)
    if os.environ.get('BLEACH_BRUTO'): S.psn.bruto = open(os.environ['BLEACH_BRUTO'], 'a', encoding='utf8')
    a = await asyncio.start_server(lambda r, w: http(contas, r, w), '0.0.0.0', int(ph)); b = await asyncio.start_server(S.cliente, '0.0.0.0', int(ps))
    log(f'ligado: contas {ph}, salas {ps}'); await asyncio.gather(a.serve_forever(), b.serve_forever())
if __name__ == '__main__': asyncio.run(main(*sys.argv[1:]))
