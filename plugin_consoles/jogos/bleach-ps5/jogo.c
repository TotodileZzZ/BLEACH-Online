/* BLEACH Rebirth of Souls NATIVO de PS5 (PPSA03639, 01.040.003) - conta, salas e luta pelo nosso servidor.
   O codigo do jogo nativo so executa: tudo e feito pela tabela de importacao (trocas.h com --com-http --com-rudp).
   - conta (Bandai): sceHttp (base/http.c), porta 30900 ; salas: base/np2.c, porta 30901 ; luta: base/rudp.c, mesma ligacao */
#include <stdio.h>
#include <string.h>
#include "trocas.h"
#define PORTA_CONTA 30900
#define PORTA_SALAS 30901
static const char *const TITULOS[]  = { "PPSA03639", 0 };
static const char *const DOMINIOS[] = { ".channel.or.jp", 0 };

static int32_t usuario(void)
{
    int32_t u = -1; int (*f)(int32_t *) = (int (*)(int32_t *))verdadeira(&r_usuario_inicial);
    return f && f(&u) == 0 ? u : -1;
}
/* apresentacao: conta u64, nome, plataforma 3 (PS5) */
static size_t ola(uint8_t *b, size_t cap)
{
    char nome[20]; uint64_t conta = 0; int32_t u = usuario(); (void)cap; memset(nome, 0, sizeof(nome));
    psn_online_id(u, nome); psn_account_a(u, &conta);
    uint8_t *p = e_n(b, conta, 8); p = e_t(p, nome); *p++ = 3;
    return (size_t)(p - b);
}
/* o servico de usuarios so responde depois que o jogo o liga; sem ele nao ha nome nem conta */
static void *apresenta(void *x)
{
    (void)x; int i = 0;
    while (usuario() < 0) { if (++i == 120) lg("ainda sem usuario do console"); dorme(500000); }
    np2_comeca(); rudp_comeca(); elo_comeca(g_servidor_ip, PORTA_SALAS, ola);
    return 0;
}
static void extra(uint64_t b)
{
    (void)b;
    if (!g_servidor_ip) { lg("server.txt precisa ser um IP"); notificar("NAO redirecionado (ver plugin.log)"); return; }
    elo_log(g_servidor_ip, PORTA_SALAS);
    if (!abre_linha(apresenta, "online_inicio")) lg("nao consegui abrir a linha de inicio");
}
const Jogo JOGO = {
    .nome = "BLEACH", .pasta = "/data/GoldHEN/BLEACH", .versao = "01.040.003",
    .titulos = TITULOS, .dominios = DOMINIOS,
    .http_porta = PORTA_CONTA, .servidor_padrao = "192.168.1.19", .extra = extra,
};
