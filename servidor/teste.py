"""teste.py: confere a traducao entre PC, PS4 e PS5 e liga o servidor em portas de teste com jogadores de mentira"""
import os,sys,random,struct,socket,subprocess,tempfile,time; A=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A]
import traduz as t
class J: pass
def j(n,sid,c): x=J(); x.id=sid; x.conta=c; x.nome=n; x.texto_ps4=n; x.texto_pc=str(sid); x.curto=c&0xffff; return x
a,b=j('Casa_PS5',76561199000000001,0x7b4659617d98e555),j('Amigo',76561199000000002,0x7b46e8beb9e9e04b); S=t.Sala([a,b]); random.seed(3)
for _ in range(500):
    u=bytearray(random.randbytes(152)); struct.pack_into('<2H',u,0x94,random.choice([0,a.curto,b.curto]),random.choice([0,b.curto])); u=bytes(u); k=t.crc('UserData_Amigo')
    k2,v=t.traduz('ps4','ps5',k,u,S); assert k2==k and len(v)==164 and v[:0x94]==u[:0x94]; assert t.traduz('ps5','ps4',k,v,S)==(k,u)
    r=bytearray(random.randbytes(269)); [struct.pack_into('<H',r,0xC4+36*i,random.choice([0,a.curto,b.curto])) for i in(0,1)]; r=bytes(r)
    _,v=t.traduz('ps4','ps5',t.ROOM,r,S); assert len(v)==281; assert t.traduz('ps5','ps4',t.ROOM,v,S)[1]==r
    # PC -> PS5 -> PC tem de dar o mesmo que PC -> PS4 -> PC
    p=random.randbytes(161); kp=t.crc('UserData_'+a.texto_pc); x4=t.traduz('pc','ps4',kp,p,S); x5=t.traduz('pc','ps5',kp,p,S); assert x4[0]==x5[0] and len(x5[1])==164; assert t.traduz('ps4','pc',*x4,S)==t.traduz('ps5','pc',*x5,S)
    p=random.randbytes(284); x4=t.traduz('pc','ps4',t.ROOM,p,S); x5=t.traduz('pc','ps5',t.ROOM,p,S); assert len(x5[1])==281 and t.traduz('ps4','pc',*x4,S)==t.traduz('ps5','pc',*x5,S)
k=t.crc('Action_Sync_Amigo_'); assert t.traduz('ps4','ps5',k,b'xx',S)==(k,b'xx'); print('traducao PS5: tudo certo')

# PC e PS5 com o mesmo nome
p5,pc=j('Jogador',76561199000000005,0x7b4659617d98e111),j('Jogador',76561199000000006,0x7b46e8beb9e9e222); pc.texto_ps4='Jogador_PC'
for S in(t.Sala([p5,pc]),t.Sala([pc,p5])):
    r=bytearray(269); r[0:8]=struct.pack('<2I',t.crc('Jogador_PC'),t.crc('Jogador'))
    for i,n in enumerate(('Jogador_PC','Jogador')): c=0x22+0x36*i; r[c+5:c+38]=n.encode().ljust(33,b'\0')
    _,v=t.traduz('ps4','pc',t.ROOM,bytes(r),S); assert [struct.unpack_from('<Q',v,0x25+0x37*i+0x26)[0] for i in(0,1)]==[pc.id,p5.id]
    assert v[0:8]==struct.pack('<2I',t.crc(pc.texto_pc),t.crc(p5.texto_pc))
    _,w=t.traduz('pc','ps4',t.ROOM,v,S); assert w[0:8]==r[0:8] and [w[0x22+0x36*i+5:0x22+0x36*i+38] for i in(0,1)]==[bytes(r[0x22+0x36*i+5:0x22+0x36*i+38]) for i in(0,1)]
print('nome repetido: tudo certo')
import salas,ponte
class C:
    def __init__(s): s.id=s.conta=None; s.nome=s.texto='?'; s.plat=0; s.log=None
    def manda(s,*a): pass
    def fecha(s): pass
def liga(X,n,c,p): x=C(); X.trata(x,1,struct.pack('<Q',c)+salas.T(n)+bytes([p])); return x
for ordem in((1,3),(3,1)):
    X=salas.Salas(lambda *a: None); d={p:liga(X,'Jogador',{1:76561199000000006,3:p5.conta}[p],p) for p in ordem}
    assert d[3].texto=='Jogador' and d[1].texto!='Jogador',(ordem,d[1].texto)
    o=liga(X,'Outro_PS4',pc.conta,2); assert o.texto=='Outro_PS4'
    print('ordem',ordem,'-> PC aparece como',d[1].texto)
X=salas.Salas(lambda *a: None); a=liga(X,'Jogador',76561199000000006,1); b=liga(X,'Outro_PS4',pc.conta,2); q=X.nova(a,2,0); X.entra(a,q); X.entra(b,q)
c=liga(X,'Jogador',p5.conta,3); assert a.texto=='Jogador'; X.sai(b,q.id); assert a.texto=='Jogador_PC'; print('troca so depois da sala: certo')

# servidor de verdade, em portas de teste
d=tempfile.mkdtemp(); P=subprocess.Popen([sys.executable,'-X','utf8','-u',A+'/servidor_bleach.py','30940','30941',d+'/contas.db'],stdout=subprocess.DEVNULL)
class J2:
    def __init__(s,n,conta,plat):
        for _ in range(50):
            try: s.s=socket.create_connection(('127.0.0.1',30941),5); break
            except OSError: time.sleep(.1)
        s.manda(1,struct.pack('<Q',conta)+salas.T(n)+bytes([plat])); assert s.le()[0]==101
    def manda(s,t,b): s.s.sendall(struct.pack('<IB',len(b)+1,t)+b)
    def tudo(s,n):
        b=b''
        while len(b)<n:
            x=s.s.recv(n-len(b)); assert x,'o servidor fechou'; b+=x
        return b
    def le(s,quero=None):
        s.s.settimeout(5)
        while True:
            n=struct.unpack('<I',s.tudo(4))[0]; b=s.tudo(n)
            if quero is None or b[0]==quero: return b[0],b[1:]
try:
    a,b,c=(J2(n,76561199000000000+k,1) for k,n in enumerate(('Um','Dois','Tres'),1))
    a.manda(2,struct.pack('<III',7,2,2)); q,e,i=struct.unpack_from('<IIQ',a.le(102)[1]); assert (q,e)==(7,1)
    b.manda(3,struct.pack('<IQ',8,i)); assert struct.unpack_from('<II',b.le(103)[1])==(8,1)
    c.manda(3,struct.pack('<IQ',9,i)); assert struct.unpack_from('<II',c.le(103)[1])==(9,4)          # sala cheia
    a.manda(8,struct.pack('<Q',76561199000000002)+b'\0luta'); assert b.le(107)[1]==struct.pack('<Q',76561199000000001)+b'\0luta'
    a.manda(4,struct.pack('<Q',i)); b.le(105); c.manda(3,struct.pack('<IQ',10,i)); assert struct.unpack_from('<II',c.le(103)[1])==(10,1)
    print('salas pela rede: tudo certo')
finally: P.kill()
