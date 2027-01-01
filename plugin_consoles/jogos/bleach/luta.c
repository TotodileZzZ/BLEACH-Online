/*
    luta.c - no jogo original as mensagens da partida vao direto de um console ao outro (Rudp, com o endereco que a PSN
    informa). Aqui elas vao pela ligacao que ja temos com o servidor, que entrega e traduz para quem joga no PC.

    O jogo abre 3 canais por jogador: tipo 0 e 1 (chegada garantida) e um rapido. No quadro 8/107 o canal vai como
    0 = garantido 0, 1 = rapido, 2 = garantido 1.
*/
#include "../../base/np2.h"
#include "luta.h"
#define N_CAN 64
#define N_MSG 384
#define T_MSG 0x1000
#define T_REG 0x1428
static struct { uint32_t id; uint64_t conta, curto; uint8_t canal; uint8_t end[16]; } g_can[N_CAN];
typedef struct { uint64_t de; uint32_t n; uint8_t canal; uint8_t usada; uint64_t quando; uint16_t p; } Msg;                       /* p: primeiro pedaco */
#define N_PED 1024
#define T_PED 256
static uint8_t g_ped[N_PED][T_PED]; static uint16_t g_prox[N_PED], g_livre; static int g_sobra = -1;   /* pedacos encadeados: quase toda mensagem e pequena */
static Msg g_msg[N_MSG]; static uint16_t g_ordem[N_MSG]; static int g_n = 0; static Trava g_t = TRAVA_INI;
static uint32_t g_id = 0x5000; static uint32_t g_env, g_rec; static uint64_t g_quando;

/* guarda n bytes em pedacos; false = nao ha espaco. Chamar com g_t. */
static bool poe(Msg *m, const uint8_t *d, uint32_t n)
{
    int q = (int)((n + T_PED - 1) / T_PED); m->n = n; m->p = 0xffff;
    if (g_sobra < 0) { for (int i = 0; i < N_PED; i++) g_prox[i] = (uint16_t)(i + 1 < N_PED ? i + 1 : 0xffff); g_livre = 0; g_sobra = N_PED; }
    if (q > g_sobra) return false;
    uint16_t *onde = &m->p;
    for (uint32_t i = 0; i < n; i += T_PED) { uint16_t k = g_livre; g_livre = g_prox[k]; g_sobra--; memcpy(g_ped[k], d + i, n - i < T_PED ? n - i : T_PED); *onde = k; onde = &g_prox[k]; }
    *onde = 0xffff; return true;
}
static void tira(Msg *m, uint8_t *o)
{
    uint32_t i = 0;
    for (uint16_t k = m->p, x; k != 0xffff; k = x, i += T_PED) { if (o) memcpy(o + i, g_ped[k], m->n - i < T_PED ? m->n - i : T_PED); x = g_prox[k]; g_prox[k] = g_livre; g_livre = k; g_sobra++; }
    m->p = 0xffff; m->usada = 0;
}

uint32_t luta_abre(void *t, const uint8_t *p)
{
    uint64_t conta, curto; uint32_t tipo, id = 0, ip; (void)t; memcpy(&tipo, p + 4, 4); memcpy(&curto, p + 0x28, 8); memcpy(&ip, p + 0x18 + 4, 4);
    if (!p[0]) { tipo = 9; memcpy(&curto, p + 0x10, 8); }
    conta = np2_dono_do_ip(ip);                          /* o endereco e o que np2.c inventou para esta conexao */
    trava(&g_t);
    for (int i = 0; i < N_CAN && conta; i++) if (!g_can[i].id) { id = g_can[i].id = ++g_id; g_can[i].conta = conta; g_can[i].curto = curto; g_can[i].canal = tipo == 9 ? 1 : tipo == 1 ? 2 : 0; memcpy(g_can[i].end, p + 0x18, 16); break; }
    solta(&g_t);
    lg("canal %u aberto com %llx (numero %u, %s)", id, (unsigned long long)conta, (unsigned)curto, tipo == 9 ? "rapido" : tipo ? "garantido 1" : "garantido 0");
    return id;
}
void luta_fecha(void *t, uint32_t id)
{
    (void)t; if (!id) return;
    trava(&g_t); for (int i = 0; i < N_CAN; i++) if (g_can[i].id == id) { g_can[i].id = 0; g_can[i].conta = 0; } solta(&g_t);
}
int luta_manda(void *t, const uint8_t *inf)
{
    uint32_t id; const uint8_t *b; uint64_t n; uint8_t c[9]; bool tem = false; (void)t;
    memcpy(&id, inf, 4); memcpy(&b, inf + 8, 8); memcpy(&n, inf + 16, 8);
    trava(&g_t); for (int i = 0; i < N_CAN; i++) if (g_can[i].id == id && id) { memcpy(c, &g_can[i].conta, 8); c[8] = g_can[i].canal; tem = true; } solta(&g_t);
    if (!tem) return 0;
    if (!elo_manda(8, c, 9, b, n)) return -1;
    g_env++;
    if (agora_ms() - g_quando > 10000) { g_quando = agora_ms(); VEZES(400, "luta: %u enviadas, %u recebidas", g_env, g_rec); g_env = g_rec = 0; }
    return (int)n;
}
int luta_recebe(void *t, uint8_t *r, int max)
{
    (void)t; int k = 0, j = 0; uint64_t agora = agora_ms(); trava(&g_t);
    for (int i = 0; i < g_n; i++) {
        Msg *m = &g_msg[g_ordem[i]]; int c = -1;
        for (int q = 0; q < N_CAN; q++) if (g_can[q].id && g_can[q].conta == m->de && g_can[q].canal == m->canal) c = q;
        if (c >= 0 && k < max) {
            uint8_t *o = r + (size_t)k++ * T_REG; uint64_t n = m->n; int32_t um = 1;
            memcpy(o + 0x1000, &n, 8); memcpy(o + 0x1008, &um, 4); memcpy(o + 0x100c, &m->n, 4);
            memcpy(o + 0x140c, &g_can[c].id, 4); memcpy(o + 0x1410, g_can[c].end, 16); tira(m, o); g_rec++;
        } else if (c < 0 && agora - m->quando > 8000) tira(m, 0);           /* o canal ainda pode abrir: espera um pouco */
        else g_ordem[j++] = g_ordem[i];
    }
    g_n = j; solta(&g_t); return k;
}
uint8_t luta_existe(void *t, uint64_t curto, uint32_t tipo)
{
    (void)t; (void)tipo; uint8_t r = 0; trava(&g_t); for (int i = 0; i < N_CAN; i++) if (g_can[i].id && g_can[i].curto == curto) r = 1; solta(&g_t); return r;
}
static void ouvir(uint8_t tipo, const uint8_t *d, uint32_t n, bool caiu)
{
    if (caiu) { trava(&g_t); for (int i = 0; i < N_MSG; i++) if (g_msg[i].usada) tira(&g_msg[i], 0); g_n = 0; solta(&g_t); return; }
    if (tipo != 107 || n < 9) return;
    if (n - 9 > T_MSG) { VEZES(5, "mensagem grande demais (%u)", n - 9); return; }
    trava(&g_t); int k = -1;
    if (g_n < N_MSG) for (int i = 0; i < N_MSG && k < 0; i++) if (!g_msg[i].usada) k = i;
    if (k < 0 || !poe(&g_msg[k], d + 9, n - 9)) VEZES(5, "luta: fila cheia");
    else { Msg *m = &g_msg[k]; memcpy(&m->de, d, 8); m->canal = d[8]; m->usada = 1; m->quando = agora_ms(); g_ordem[g_n++] = (uint16_t)k; }
    solta(&g_t);
}
void luta_comeca(void) { elo_inscreve(ouvir); }
