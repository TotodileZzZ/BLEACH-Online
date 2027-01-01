// BLEACH Rebirth of Souls (PC): troca as salas e a conexao da Steam pelo nosso servidor,
// e aponta o servidor de contas para o nosso. A Steam continua cuidando do login e do resto.
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <stdio.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
typedef uint64_t u64; typedef uint32_t u32; typedef uint16_t u16; typedef uint8_t u8;
#define RVA_URL_FUNC 0x5eb420      // monta "https://bsr.channel.or.jp/dev/proto/if_cpp/"
#define RVA_URL_TEXTO 0x18edbfc    // onde ela guarda (512 letras)
#define EXE_TAMANHO 28283464u
#define FAIXA 0x7e00000000000000ull

static char servidor[128] = "192.168.1.19", pasta[MAX_PATH]; static int porta_http = 30900, porta_salas = 30901; static FILE *arq;
static CRITICAL_SECTION T, TE, TL;            // estado, envio, registro
static void diz(const char *f, ...) {
    if (!arq) return; va_list a; va_start(a, f); SYSTEMTIME s; GetLocalTime(&s); EnterCriticalSection(&TL);
    fprintf(arq, "%02d:%02d:%02d.%03d ", s.wHour, s.wMinute, s.wSecond, s.wMilliseconds); vfprintf(arq, f, a); fputc('\n', arq); fflush(arq);
    LeaveCriticalSection(&TL); va_end(a);
}
// ---------- textos e salas guardados ----------
typedef struct { char *k, *v; } Par;
typedef struct { Par *p; int n; } Pares;
typedef struct { u64 id; char nome[128]; Pares d; } Gente;
typedef struct Sala { struct Sala *prox; u64 id, dono; u32 max; u8 tipo, aberta; Pares d; Gente *g; int ng; } Sala;
static Sala *salas; static u64 *achadas; static int nachadas; static u64 eu; static char meu_nome[128] = "Jogador";
static void solta(Pares *p) { for (int i = 0; i < p->n; i++) { free(p->p[i].k); free(p->p[i].v); } free(p->p); p->p = 0; p->n = 0; }
static const char *acha(Pares *p, const char *k) { for (int i = 0; i < p->n; i++) if (!_stricmp(p->p[i].k, k)) return p->p[i].v; return ""; }
static void poe(Pares *p, const char *k, const char *v) {
    for (int i = 0; i < p->n; i++) if (!_stricmp(p->p[i].k, k)) { free(p->p[i].v); p->p[i].v = _strdup(v); return; }
    p->p = realloc(p->p, (p->n + 1) * sizeof(Par)); p->p[p->n].k = _strdup(k); p->p[p->n++].v = _strdup(v);
}
static Sala *sala(u64 id) { for (Sala *s = salas; s; s = s->prox) if (s->id == id) return s; return 0; }
static void limpa(Sala *s) { solta(&s->d); for (int i = 0; i < s->ng; i++) solta(&s->g[i].d); free(s->g); s->g = 0; s->ng = 0; }
static void apaga(u64 id) { for (Sala **p = &salas; *p; p = &(*p)->prox) if ((*p)->id == id) { Sala *s = *p; *p = s->prox; limpa(s); free(s); return; } }
// nomes de quem passou pelas nossas salas: quem joga no console nao existe na Steam, que responderia "[unknown]"
static struct { u64 id; char nome[128]; } vistos[128]; static int nvistos;
static void viu(u64 id, const char *nome) {
    int i = 0; if (!id || !*nome) return; while (i < 128 && vistos[i].id != id) i++;
    if (i == 128) i = nvistos++ & 127; vistos[i].id = id; lstrcpynA(vistos[i].nome, nome, 128);
}
static int visto(u64 id) { for (int i = 0; id && i < 128; i++) if (vistos[i].id == id) return i; return -1; }
typedef struct { const u8 *b, *f; int ruim; } Le;
static u64 n(Le *l, int k) { u64 v = 0; if (l->f - l->b < k) { l->ruim = 1; l->b = l->f; return 0; } memcpy(&v, l->b, k); l->b += k; return v; }
static char *txt(Le *l) { int k = (int)n(l, 2); if (l->f - l->b < k) { l->ruim = 1; k = 0; } char *s = malloc(k + 1); memcpy(s, l->b, k); s[k] = 0; l->b += k; return s; }
static void le_pares(Le *l, Pares *p) { int q = (int)n(l, 2); while (q-- > 0 && !l->ruim) { char *k = txt(l), *v = txt(l); poe(p, k, v); free(k); free(v); } }
static Sala *foto(Le *l) {      // o dono manda nos dados da sala e cada um nos proprios: a copia local desses nao volta no tempo
    u64 id = n(l, 8); Sala *s = sala(id); Pares meus = {0}, sala_d = {0}; int era = 0, tinha = 0;
    if (!s) { s = calloc(1, sizeof *s); s->id = id; s->prox = salas; salas = s; }
    else { for (int i = 0; i < s->ng; i++) if (s->g[i].id == eu) { meus = s->g[i].d; s->g[i].d = (Pares){0}; tinha = 1; } era = s->dono == eu && tinha; if (era) { sala_d = s->d; s->d = (Pares){0}; } limpa(s); }
    s->dono = n(l, 8); s->max = (u32)n(l, 4); s->tipo = (u8)n(l, 1); s->aberta = (u8)n(l, 1); le_pares(l, &s->d);
    if (era && s->dono == eu) { solta(&s->d); s->d = sala_d; } else solta(&sala_d);
    int q = (int)n(l, 2); if (q > 64) q = 64; s->g = calloc(q ? q : 1, sizeof(Gente));
    for (; s->ng < q && !l->ruim; s->ng++) { Gente *g = &s->g[s->ng]; g->id = n(l, 8); char *x = txt(l); lstrcpynA(g->nome, x, 128); free(x); if (!l->ruim) viu(g->id, g->nome); le_pares(l, &g->d); if (tinha && g->id == eu) { solta(&g->d); g->d = meus; meus = (Pares){0}; } }
    solta(&meus); return s;
}
// ---------- conexao ----------
static SOCKET soq = INVALID_SOCKET; static volatile LONG ligado;
typedef struct { u8 *b; int n, c; } Bufe;
static void mete(Bufe *b, const void *p, int k) { if (b->n + k > b->c) { b->c = (b->n + k) * 2 + 64; b->b = realloc(b->b, b->c); } memcpy(b->b + b->n, p, k); b->n += k; }
static void mn(Bufe *b, u64 v, int k) { mete(b, &v, k); }
static void mt(Bufe *b, const char *s) { int k = (int)strlen(s); if (k > 65535) k = 65535; mn(b, k, 2); mete(b, s, k); }
static Bufe abre(u8 tipo) { Bufe b = {0}; mn(&b, 0, 4); mn(&b, tipo, 1); return b; }
static int manda(Bufe *b) {
    u32 k = b->n - 4; memcpy(b->b, &k, 4); int ok = 0; EnterCriticalSection(&TE);
    if (soq != INVALID_SOCKET) { ok = 1; for (int i = 0; i < b->n;) { int r = send(soq, (char *)b->b + i, b->n - i, 0); if (r <= 0) { ok = 0; shutdown(soq, SD_BOTH); break; } i += r; } }
    LeaveCriticalSection(&TE); free(b->b); b->b = 0; return ok;
}
// eventos que so podem ser entregues dentro do SteamAPI_RunCallbacks (linha do jogo)
typedef struct Ev { struct Ev *prox; int n; u8 b[1]; } Ev; static Ev *ev0, **evf = &ev0;
static void guarda(const void *b, int k) { Ev *e = malloc(sizeof(Ev) + k); e->prox = 0; e->n = k; memcpy(e->b, b, k); EnterCriticalSection(&T); *evf = e; evf = &e->prox; LeaveCriticalSection(&T); }
typedef struct Pac { struct Pac *prox; u64 de; int canal, n; u8 b[1]; } Pac; static Pac *p0, **pf = &p0; static int np; static u32 rec_p, env_p;
static int recebe(void *p, int k) { for (int i = 0; i < k;) { int r = recv(soq, (char *)p + i, k - i, 0); if (r <= 0) return 0; i += r; } return 1; }
static DWORD WINAPI rede(void *x) {
    WSADATA w; WSAStartup(0x202, &w); int avisou = 0;
    for (;; Sleep(2000)) {
        if (!eu) continue;
        char ps[16]; snprintf(ps, 16, "%d", porta_salas); struct addrinfo h = {0}, *r = 0; h.ai_family = AF_INET; h.ai_socktype = SOCK_STREAM;
        if (getaddrinfo(servidor, ps, &h, &r)) { if (!avisou++) diz("nao achei o servidor %s", servidor); continue; }
        SOCKET s = socket(AF_INET, SOCK_STREAM, 0); int um = 1; setsockopt(s, IPPROTO_TCP, TCP_NODELAY, (char *)&um, 4);
        int e = connect(s, r->ai_addr, (int)r->ai_addrlen); freeaddrinfo(r);
        if (e) { closesocket(s); if (!avisou++) diz("servidor %s:%d nao respondeu, continuo tentando", servidor, porta_salas); continue; }
        EnterCriticalSection(&TE); soq = s; LeaveCriticalSection(&TE); avisou = 0;
        Bufe b = abre(1); mn(&b, eu, 8); mt(&b, meu_nome); mn(&b, 1, 1); manda(&b); InterlockedExchange(&ligado, 1); diz("ligado ao servidor %s:%d", servidor, porta_salas);
        for (;;) {
            u32 k; if (!recebe(&k, 4) || !k || k > 1u << 22) break; u8 *d = malloc(k); if (!recebe(d, k)) { free(d); break; }
            if (d[0] == 107 && k >= 10) {     // pacote da luta: direto, sem esperar
                Pac *p = malloc(sizeof(Pac) + k); p->prox = 0; memcpy(&p->de, d + 1, 8); p->canal = d[9]; p->n = k - 10; memcpy(p->b, d + 10, p->n);
                EnterCriticalSection(&T); if (np < 8192) { *pf = p; pf = &p->prox; np++; rec_p++; p = 0; } LeaveCriticalSection(&T); free(p);
            } else guarda(d, k);
            free(d);
        }
        InterlockedExchange(&ligado, 0); EnterCriticalSection(&TE); closesocket(soq); soq = INVALID_SOCKET; LeaveCriticalSection(&TE); u8 z = 255; guarda(&z, 1); diz("conexao com o servidor caiu");
    }
}
static DWORD WINAPI pulso(void *x) { for (u32 i = 1;; i++) { Sleep(1000); if (ligado) { if (i % 15 == 0) { Bufe b = abre(12); manda(&b); } if (i % 10 == 0 && (rec_p | env_p)) { diz("luta: %u enviados, %u recebidos em 10 s", env_p, rec_p); env_p = rec_p = 0; } } } }
// ---------- avisos para o jogo ----------
typedef struct CB { void **vt; u8 flags; int id; } CB;       // CCallbackBase: vt[0] = Run(p,falhou,chamada), vt[1] = Run(p)
#define MAXCB 256
static struct { CB *c; int id; } cbs[MAXCB]; static struct { CB *c; u64 h; } res[MAXCB]; static volatile LONG64 prox_h = 1;
static u64 nova(void) { return FAIXA | (u64)InterlockedIncrement64(&prox_h); }
static void avisa(int id, void *p) {
    CB *v[MAXCB]; int q = 0; EnterCriticalSection(&T); for (int i = 0; i < MAXCB; i++) if (cbs[i].c && cbs[i].id == id) v[q++] = cbs[i].c; LeaveCriticalSection(&T);
    for (int i = 0; i < q; i++) ((void (*)(CB *, void *))v[i]->vt[1])(v[i], p);
}
static void resultado(u64 h, void *p) {
    CB *c = 0; EnterCriticalSection(&T); for (int i = 0; i < MAXCB; i++) if (res[i].c && res[i].h == h) { c = res[i].c; res[i].c = 0; break; } LeaveCriticalSection(&T);
    if (c) { c->flags &= ~1; ((void (*)(CB *, void *, char, u64))c->vt[0])(c, p, 0, h); }
}
typedef struct { u32 r, x; u64 sala; } Criada; typedef struct { u64 sala; u32 perm; u8 trancada, x[3]; u32 resp, y; } Entrou;
typedef struct { u64 sala, quem; u8 ok, x[7]; } Dados; typedef struct { u64 sala, quem, por; u32 o, x; } Mudou; typedef struct { u64 sala, quem; u8 tipo, x[3]; u32 n; } Conversa;
static struct { u64 sala, de; int n; u8 b[4096]; } fala[256]; static u32 nfala;
typedef struct { u64 h; int tipo; } Pend; static Pend pend[64];     // chamadas esperando resposta (para falhar se a conexao cair)
static void espera(u64 h, int t) { EnterCriticalSection(&T); for (int i = 0; i < 64; i++) if (!pend[i].h) { pend[i].h = h; pend[i].tipo = t; break; } LeaveCriticalSection(&T); }
static int chegou(u64 h) { int r = 0; EnterCriticalSection(&T); for (int i = 0; i < 64; i++) if (pend[i].h == h) { pend[i].h = 0; r = 1; } LeaveCriticalSection(&T); return r; }
static void falha(u64 h, int t) {
    if (t == 2) { Criada c = {3, 0, 0}; resultado(h, &c); } else if (t == 3) { Entrou e = {0}; e.resp = 5; resultado(h, &e); } else { u32 z = 0; EnterCriticalSection(&T); nachadas = 0; LeaveCriticalSection(&T); resultado(h, &z); }
}
static void trata(u8 *b, int k) {
    Le l = {b + 1, b + k, 0}; u8 t = b[0];
    if (t == 255) {
        for (int i = 0; i < 64; i++) { u64 h = pend[i].h; int q = pend[i].tipo; if (h && chegou(h)) falha(h, q); }
        for (;;) { u64 i = 0, outro = 0; EnterCriticalSection(&T); for (Sala *s = salas; s; s = s->prox) for (int g = 0; g < s->ng; g++) if (s->g[g].id == eu) i = s->id; if (i) { Sala *s = sala(i); for (int g = 0; g < s->ng; g++) if (s->g[g].id != eu) outro = s->g[g].id; apaga(i); } LeaveCriticalSection(&T);
            if (!i) break; if (outro) { struct { u64 q; u8 e, x[7]; } f = {outro, 4, {0}}; avisa(1203, &f); } Mudou m = {i, eu, eu, 4, 0}; avisa(506, &m); }
    } else if (t == 102) { u64 h = FAIXA | n(&l, 4); u32 r = (u32)n(&l, 4); u64 i = n(&l, 8); EnterCriticalSection(&T); foto(&l); LeaveCriticalSection(&T);
        diz("sala criada %llx", i); chegou(h); Criada c = {r, 0, i}; Entrou e = {i, 0, 0, {0}, 1, 0}; resultado(h, &c); avisa(504, &e); Dados d = {i, i, 1, {0}}; avisa(505, &d);
    } else if (t == 103) { u64 h = FAIXA | n(&l, 4); u32 r = (u32)n(&l, 4); u64 i = n(&l, 8); if (r == 1) { EnterCriticalSection(&T); foto(&l); LeaveCriticalSection(&T); }
        diz("entrada na sala %llx: resposta %u", i, r); chegou(h); Entrou e = {i, 0, 0, {0}, r, 0}; resultado(h, &e); avisa(504, &e); if (r == 1) { Dados d = {i, i, 1, {0}}; avisa(505, &d); }
    } else if (t == 104) { EnterCriticalSection(&T); foto(&l); LeaveCriticalSection(&T);
    } else if (t == 105) { Mudou m = {0}; m.sala = n(&l, 8); m.quem = m.por = n(&l, 8); m.o = (u32)n(&l, 4); diz("sala %llx: jogador %llx %s", m.sala, m.quem, m.o == 1 ? "entrou" : "saiu"); avisa(506, &m); Dados d = {m.sala, m.quem, 1, {0}}; avisa(505, &d);
    } else if (t == 106) { u64 h = FAIXA | n(&l, 4); int q = (int)n(&l, 2); EnterCriticalSection(&T); free(achadas); achadas = calloc(q ? q : 1, 8); nachadas = 0;
        while (q-- > 0 && !l.ruim) { int z = (int)n(&l, 2); if (l.f - l.b < z) break; Le s = {l.b, l.b + z, 0}; l.b += z; achadas[nachadas++] = foto(&s)->id; } u32 r = nachadas; LeaveCriticalSection(&T);
        diz("procura: %u sala(s)", r); chegou(h); resultado(h, &r);
    } else if (t == 108) { Conversa c = {0}; c.sala = n(&l, 8); c.quem = n(&l, 8); c.tipo = 1; int z = (int)(l.f - l.b); if (z > 4096) z = 4096; EnterCriticalSection(&T); u32 i = nfala++; fala[i & 255].sala = c.sala; fala[i & 255].de = c.quem; fala[i & 255].n = z; memcpy(fala[i & 255].b, l.b, z); LeaveCriticalSection(&T); c.n = i; avisa(507, &c);
    } else if (t == 109) { Dados d = {0}; d.sala = d.quem = n(&l, 8); d.ok = (u8)n(&l, 1); EnterCriticalSection(&T); if (d.ok) foto(&l); else apaga(d.sala); LeaveCriticalSection(&T); avisa(505, &d);
    } else if (t == 110) { Dados d = {0}; d.sala = n(&l, 8); d.quem = n(&l, 8); d.ok = 1; avisa(505, &d); }
}
// ---------- ISteamMatchmaking009 ----------
typedef struct { u8 t; char k[256], v[8300]; int i, c; } Filtro; static Filtro *filtros; static int nf; static u32 maxr = 50; static char volta[16][16600]; static volatile LONG iv;
static const char *devolve(const char *s) { char *b = volta[InterlockedIncrement(&iv) & 15]; lstrcpynA(b, s, sizeof volta[0]); return b; }
static int zero(void *t) { return 0; }
static u64 mm_lista(void *t) {
    u64 h = nova(); Bufe b = abre(7); mn(&b, (u32)h, 4); mn(&b, maxr, 4); EnterCriticalSection(&T); mn(&b, nf, 1);
    for (int i = 0; i < nf; i++) { Filtro *f = &filtros[i]; mn(&b, f->t, 1); mt(&b, f->k); if (f->t) mt(&b, f->v); else mn(&b, (u32)f->i, 4); mn(&b, (u32)f->c, 4); } nf = 0; maxr = 50; LeaveCriticalSection(&T);
    espera(h, 7); if (!manda(&b)) { u8 z[7] = {106}; u32 q = (u32)h; memcpy(z + 1, &q, 4); guarda(z, 7); } return h;
}
static Filtro *filtro(const char *k, int c) { if (nf >= 32) nf = 31; filtros = realloc(filtros, 32 * sizeof(Filtro)); Filtro *f = &filtros[nf++]; lstrcpynA(f->k, k, 256); f->v[0] = 0; f->c = c; f->i = 0; return f; }
static void mm_ftexto(void *t, const char *k, const char *v, int c) { EnterCriticalSection(&T); Filtro *f = filtro(k, c); f->t = 1; lstrcpynA(f->v, v, sizeof f->v); LeaveCriticalSection(&T); }
static void mm_fnum(void *t, const char *k, int v, int c) { EnterCriticalSection(&T); Filtro *f = filtro(k, c); f->t = 0; f->i = v; LeaveCriticalSection(&T); }
static void nada2(void *t, u64 a, u64 b) {}
static void mm_fmax(void *t, int m) { maxr = m; }
static u64 *mm_indice(void *t, u64 *r, int i) { EnterCriticalSection(&T); *r = i >= 0 && i < nachadas ? achadas[i] : 0; LeaveCriticalSection(&T); return r; }
static u64 mm_cria(void *t, int tipo, int max) { u64 h = nova(); Bufe b = abre(2); mn(&b, (u32)h, 4); mn(&b, tipo, 4); mn(&b, max, 4); espera(h, 2); if (!manda(&b)) { u8 z = 255; guarda(&z, 1); } return h; }
static u64 mm_entra(void *t, u64 s) { u64 h = nova(); Bufe b = abre(3); mn(&b, (u32)h, 4); mn(&b, s, 8); espera(h, 3); if (!manda(&b)) { u8 z = 255; guarda(&z, 1); } return h; }
static void mm_sai(void *t, u64 s) { Bufe b = abre(4); mn(&b, s, 8); manda(&b); EnterCriticalSection(&T); apaga(s); LeaveCriticalSection(&T); diz("sai da sala %llx", s); }
static char mm_convida(void *t, u64 s, u64 q) { return 0; }
static int mm_gente(void *t, u64 s) { EnterCriticalSection(&T); Sala *x = sala(s); int r = x ? x->ng : 0; LeaveCriticalSection(&T); return r; }
static u64 *mm_membro(void *t, u64 *r, u64 s, int i) { EnterCriticalSection(&T); Sala *x = sala(s); *r = x && i >= 0 && i < x->ng ? x->g[i].id : 0; LeaveCriticalSection(&T); return r; }
static const char *mm_dado(void *t, u64 s, const char *k) { EnterCriticalSection(&T); Sala *x = sala(s); const char *r = devolve(x ? acha(&x->d, k) : ""); LeaveCriticalSection(&T); return r; }
static char mm_poe(void *t, u64 s, const char *k, const char *v) {
    EnterCriticalSection(&T); Sala *x = sala(s); int ok = x && x->dono == eu; if (ok) poe(&x->d, k, v); LeaveCriticalSection(&T); if (!ok) return 0;
    Bufe b = abre(5); mn(&b, s, 8); mt(&b, k); mt(&b, v); return manda(&b);
}
static int mm_ndados(void *t, u64 s) { EnterCriticalSection(&T); Sala *x = sala(s); int r = x ? x->d.n : 0; LeaveCriticalSection(&T); return r; }
static char mm_dadoi(void *t, u64 s, int i, char *k, int nk, char *v, int nv) { EnterCriticalSection(&T); Sala *x = sala(s); int ok = x && i >= 0 && i < x->d.n; if (ok) { lstrcpynA(k, x->d.p[i].k, nk); lstrcpynA(v, x->d.p[i].v, nv); } LeaveCriticalSection(&T); return ok; }
static char mm_tira(void *t, u64 s, const char *k) { return mm_poe(t, s, k, ""); }
static const char *mm_mdado(void *t, u64 s, u64 q, const char *k) { const char *r = 0; EnterCriticalSection(&T); Sala *x = sala(s); if (x) for (int i = 0; i < x->ng; i++) if (x->g[i].id == q) r = devolve(acha(&x->g[i].d, k)); LeaveCriticalSection(&T); return r; }
static void mm_mpoe(void *t, u64 s, const char *k, const char *v) { EnterCriticalSection(&T); Sala *x = sala(s); if (x) for (int i = 0; i < x->ng; i++) if (x->g[i].id == eu) poe(&x->g[i].d, k, v); LeaveCriticalSection(&T); Bufe b = abre(6); mn(&b, s, 8); mt(&b, k); mt(&b, v); manda(&b); }
static char mm_fala(void *t, u64 s, const void *p, int k) { if (k < 0 || k > 4096) return 0; Bufe b = abre(9); mn(&b, s, 8); mete(&b, p, k); return manda(&b); }
static int mm_ouve(void *t, u64 s, int i, u64 *q, void *p, int k, int *tipo) { EnterCriticalSection(&T); int r = 0; if (fala[i & 255].sala == s) { r = fala[i & 255].n < k ? fala[i & 255].n : k; memcpy(p, fala[i & 255].b, r); if (q) *q = fala[i & 255].de; if (tipo) *tipo = 1; } LeaveCriticalSection(&T); return r; }
static char mm_pede(void *t, u64 s) { Bufe b = abre(11); mn(&b, s, 8); return manda(&b); }
static char muda(u64 s, int q, u64 v) { Bufe b = abre(10); mn(&b, s, 8); mn(&b, q, 1); mn(&b, v, 8); return manda(&b); }
static char mm_limite(void *t, u64 s, int m) { EnterCriticalSection(&T); Sala *x = sala(s); if (x) x->max = m; LeaveCriticalSection(&T); return muda(s, 1, m); }
static int mm_qlimite(void *t, u64 s) { EnterCriticalSection(&T); Sala *x = sala(s); int r = x ? x->max : 0; LeaveCriticalSection(&T); return r; }
static char mm_tipo(void *t, u64 s, int q) { return muda(s, 2, q); }
static char mm_aberta(void *t, u64 s, char a) { return muda(s, 0, a != 0); }
static u64 *mm_dono(void *t, u64 *r, u64 s) { EnterCriticalSection(&T); Sala *x = sala(s); *r = x ? x->dono : 0; LeaveCriticalSection(&T); return r; }
static char mm_passa(void *t, u64 s, u64 q) { return muda(s, 3, q); }
static void *vmm[] = { zero, zero, zero, zero, mm_lista, mm_ftexto, mm_fnum, nada2, nada2, nada2, mm_fmax, nada2, mm_indice, mm_cria, mm_entra, mm_sai, mm_convida, mm_gente, mm_membro,
    mm_dado, mm_poe, mm_ndados, mm_dadoi, mm_tira, mm_mdado, mm_mpoe, mm_fala, mm_ouve, mm_pede, zero, zero, mm_limite, mm_qlimite, mm_tipo, mm_aberta, mm_dono, mm_passa, zero };
static void *obj_mm = vmm;
// ---------- ISteamNetworking006 ----------
static char np_manda(void *t, u64 d, const void *p, u32 k, int tipo, int canal) { if (!ligado || k > 1u << 20) return 0; Bufe b = abre(8); mn(&b, d, 8); mn(&b, canal, 1); mete(&b, p, k); env_p++; return manda(&b); }
static char np_tem(void *t, u32 *k, int canal) { char r = 0; EnterCriticalSection(&T); for (Pac *p = p0; p; p = p->prox) if (p->canal == canal) { if (k) *k = p->n; r = 1; break; } LeaveCriticalSection(&T); return r; }
static char np_le(void *t, void *d, u32 c, u32 *k, u64 *de, int canal) {
    char r = 0; EnterCriticalSection(&T);
    for (Pac **a = &p0; *a; a = &(*a)->prox) if ((*a)->canal == canal) { Pac *p = *a; u32 z = (u32)p->n < c ? (u32)p->n : c; memcpy(d, p->b, z); if (k) *k = z; if (de) *de = p->de; *a = p->prox; if (!*a) pf = a; free(p); np--; r = 1; break; }
    LeaveCriticalSection(&T); return r;
}
static char np_sim(void *t, u64 q) { return 1; }
static char np_estado(void *t, u64 q, u8 *e) { memset(e, 0, 20); e[0] = ligado != 0; e[3] = 1; return ligado != 0; }
static void *vnp[] = { np_manda, np_tem, np_le, np_sim, np_sim, np_sim, np_estado, np_sim, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero, zero };
static void *obj_np = vnp;
// ---------- ISteamFriends017: so o nome (7) e o pedido de informacao (37) sao nossos, o resto segue para a Steam ----------
#define NFR 96
static void *fr_real, *vfr[NFR], *obj_fr = vfr;
static const char *fr_nome(void *t, u64 q) {
    const char *r = 0; EnterCriticalSection(&T); int i = q == eu ? -1 : visto(q); if (i >= 0) r = devolve(vistos[i].nome); LeaveCriticalSection(&T);
    return r ? r : ((const char *(*)(void *, u64))(*(void ***)fr_real)[7])(fr_real, q);
}
static char fr_pede(void *t, u64 q, char so_nome) {      // 0 = ja temos, nao precisa esperar a Steam
    EnterCriticalSection(&T); int i = q == eu ? -1 : visto(q); LeaveCriticalSection(&T);
    return i >= 0 ? 0 : ((char (*)(void *, u64, char))(*(void ***)fr_real)[37])(fr_real, q, so_nome);
}
static void *amigos(void *real) {
    static u8 *c; if (!real) return real; fr_real = real; if (c) return &obj_fr;
    c = VirtualAlloc(0, NFR * 32, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); if (!c) return real;
    for (int i = 0; i < NFR; i++) {     // mov rcx, real ; mov rax, [rcx] ; jmp [rax + i*8]
        u8 *x = c + i * 32; u32 d = i * 8; void *o = &fr_real; memcpy(x, "\x48\xb8", 2); memcpy(x + 2, &o, 8); memcpy(x + 10, "\x48\x8b\x08\x48\x8b\x01\xff\xa0", 8); memcpy(x + 18, &d, 4); vfr[i] = x;
    }
    DWORD v; VirtualProtect(c, NFR * 32, PAGE_EXECUTE_READ, &v); FlushInstructionCache(GetCurrentProcess(), c, NFR * 32); vfr[7] = fr_nome; vfr[37] = fr_pede; diz("nomes dos jogadores do console: ligado"); return &obj_fr;
}
// ---------- trocas no jogo ----------
static void *(*r_acha)(int, const char *); static void (*r_reg)(CB *, int), (*r_tira)(CB *), (*r_res)(CB *, u64), (*r_tres)(CB *, u64), (*r_roda)(void);
static void identifica(void) {
    HMODULE m = GetModuleHandleA("steam_api64.dll"); static const char *us[] = {"SteamAPI_SteamUser_v021", "SteamAPI_SteamUser_v023", "SteamAPI_SteamUser_v022", "SteamAPI_SteamUser_v020"}; void *(*u)(void) = 0, *(*f)(void) = (void *)GetProcAddress(m, "SteamAPI_SteamFriends_v017");
    for (int i = 0; i < 4 && !u; i++) u = (void *)GetProcAddress(m, us[i]);
    u64 (*id)(void *) = (void *)GetProcAddress(m, "SteamAPI_ISteamUser_GetSteamID"); const char *(*nm)(void *) = (void *)GetProcAddress(m, "SteamAPI_ISteamFriends_GetPersonaName");
    if (f && nm && f()) lstrcpynA(meu_nome, nm(f()), 128);
    if (u && id && u()) { eu = id(u()); diz("identificado na Steam"); } else diz("nao consegui a identificacao da Steam");
}
static void *m_acha(int h, const char *v) {
    if (!eu) identifica();
    if (!strcmp(v, "SteamMatchMaking009")) { diz("salas da Steam trocadas pelas nossas"); return &obj_mm; }
    if (!strcmp(v, "SteamNetworking006")) { diz("conexao da Steam trocada pela nossa"); return &obj_np; }
    if (!strcmp(v, "SteamFriends017")) return amigos(r_acha(h, v));
    return r_acha(h, v);
}
static int nosso(int i) { return (i >= 503 && i <= 516) || i == 1202 || i == 1203; }
static void m_reg(CB *c, int i) { if (!nosso(i)) { r_reg(c, i); return; } c->flags |= 1; c->id = i; EnterCriticalSection(&T); for (int k = 0; k < MAXCB; k++) if (!cbs[k].c) { cbs[k].c = c; cbs[k].id = i; break; } LeaveCriticalSection(&T); }
static void m_tira(CB *c) { int a = 0; EnterCriticalSection(&T); for (int k = 0; k < MAXCB; k++) if (cbs[k].c == c) { cbs[k].c = 0; a = 1; } LeaveCriticalSection(&T); if (a) c->flags &= ~1; else r_tira(c); }
static void m_res(CB *c, u64 h) { if ((h >> 56) != FAIXA >> 56) { r_res(c, h); return; } c->flags |= 1; EnterCriticalSection(&T); for (int k = 0; k < MAXCB; k++) if (!res[k].c) { res[k].c = c; res[k].h = h; break; } LeaveCriticalSection(&T); }
static void m_tres(CB *c, u64 h) { if ((h >> 56) != FAIXA >> 56) { r_tres(c, h); return; } c->flags &= ~1; EnterCriticalSection(&T); for (int k = 0; k < MAXCB; k++) if (res[k].c == c && res[k].h == h) res[k].c = 0; LeaveCriticalSection(&T); }
static void m_roda(void) { r_roda(); for (int i = 0; i < 256; i++) { EnterCriticalSection(&T); Ev *e = ev0; if (e) { ev0 = e->prox; if (!ev0) evf = &ev0; } LeaveCriticalSection(&T); if (!e) break; trata(e->b, e->n); free(e); } }
static void m_url(void *t, int amb) { if ((unsigned)amb > 4) return; snprintf((char *)GetModuleHandleA(0) + RVA_URL_TEXTO, 512, "http://%s:%d/dev/proto/if_cpp/", servidor, porta_http); diz("servidor de contas apontado para %s:%d", servidor, porta_http); }
static int troca(const char *dll, const char *nome, void *novo, void *velho) {
    u8 *m = (u8 *)GetModuleHandleA(0); IMAGE_NT_HEADERS *nt = (void *)(m + ((IMAGE_DOS_HEADER *)m)->e_lfanew); IMAGE_IMPORT_DESCRIPTOR *d = (void *)(m + nt->OptionalHeader.DataDirectory[1].VirtualAddress);
    for (; d->Name; d++) if (!_stricmp((char *)m + d->Name, dll)) {
        IMAGE_THUNK_DATA *o = (void *)(m + d->OriginalFirstThunk), *a = (void *)(m + d->FirstThunk);
        for (; o->u1.AddressOfData; o++, a++) if (!(o->u1.Ordinal >> 63) && !strcmp(((IMAGE_IMPORT_BY_NAME *)(m + o->u1.AddressOfData))->Name, nome)) { DWORD p; VirtualProtect(a, 8, PAGE_READWRITE, &p); *(void **)velho = (void *)a->u1.Function; a->u1.Function = (u64)novo; VirtualProtect(a, 8, p, &p); return 1; }
    }
    diz("nao achei %s", nome); return 0;
}
static void comeca(HMODULE h) {
    char c[MAX_PATH]; GetModuleFileNameA(h, pasta, MAX_PATH); *strrchr(pasta, '\\') = 0; const char *sufixo = getenv("BLEACH_LOG"); snprintf(c, MAX_PATH, "%s\\BLEACH-Online%s.log", pasta, sufixo ? sufixo : ""); arq = fopen(c, "w");
    snprintf(c, MAX_PATH, "%s\\BLEACH-Online.ini", pasta); GetPrivateProfileStringA("servidor", "endereco", servidor, servidor, sizeof servidor, c); porta_http = GetPrivateProfileIntA("servidor", "contas", porta_http, c); porta_salas = GetPrivateProfileIntA("servidor", "salas", porta_salas, c);
    GetModuleFileNameA(0, c, MAX_PATH); WIN32_FILE_ATTRIBUTE_DATA fa = {0}; GetFileAttributesExA(c, GetFileExInfoStandard, &fa); int jogo = strstr(c, "BLEACH_Rebirth_of_Souls.exe") != 0; diz("BLEACH-Online em %s", strrchr(c, '\\') + 1);
    if (jogo) {
        u8 *f = (u8 *)GetModuleHandleA(0) + RVA_URL_FUNC; static const u8 espero[] = {0x83, 0xfa, 0x04, 0x0f, 0x87};
        if (fa.nFileSizeLow != EXE_TAMANHO || memcmp(f, espero, 5)) { diz("versao do jogo diferente da esperada (%u bytes): plugin desligado", fa.nFileSizeLow); return; }
        if (GetModuleHandleA("ReBalanceOfSouls.dll") || GetFileAttributesA("ReBalanceOfSouls\\balance_changes.txt") != INVALID_FILE_ATTRIBUTES) diz("AVISO: arquivos do mod ReBalance na pasta; use o jogo original para jogar com os consoles");
        u8 s[12] = {0x48, 0xb8, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xe0}; void *p = m_url; memcpy(s + 2, &p, 8); DWORD v; VirtualProtect(f, 12, PAGE_EXECUTE_READWRITE, &v); memcpy(f, s, 12); VirtualProtect(f, 12, v, &v); FlushInstructionCache(GetCurrentProcess(), f, 12);
    }
    const char *S = "steam_api64.dll"; int ok = troca(S, "SteamInternal_FindOrCreateUserInterface", m_acha, &r_acha) & troca(S, "SteamAPI_RegisterCallback", m_reg, &r_reg) & troca(S, "SteamAPI_UnregisterCallback", m_tira, &r_tira)
        & troca(S, "SteamAPI_RegisterCallResult", m_res, &r_res) & troca(S, "SteamAPI_UnregisterCallResult", m_tres, &r_tres) & troca(S, "SteamAPI_RunCallbacks", m_roda, &r_roda);
    diz(ok ? "pronto, servidor %s" : "faltou trocar alguma funcao (servidor %s)", servidor); CreateThread(0, 0, rede, 0, 0, 0); CreateThread(0, 0, pulso, 0, 0, 0);
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD m, void *r) { if (m == DLL_PROCESS_ATTACH) { InitializeCriticalSection(&T); InitializeCriticalSection(&TE); InitializeCriticalSection(&TL); DisableThreadLibraryCalls(h); comeca(h); } return TRUE; }
