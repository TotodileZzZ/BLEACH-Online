/* BLEACH Rebirth of Souls 1.43 (CUSA25090) - PSN nova (sceNpWebApi2 / SessionSignaling), salas e luta pelo nosso servidor.
   - conta (Bandai): sceHttp (base/http.c), porta 30900 ; o corpo ja vai cifrado pelo jogo
   - salas: base/np2.c, porta 30901 ; luta: luta.c (a classe Netlib::Transmission inteira e trocada), mesma ligacao
   - a copia do PS4 e adaptada para sistema antigo e veio com as funcoes de sala desligadas: trocas.h religa (ver Religa) */
#include <stdio.h>
#include <string.h>
#include "trocas.h"
#include "luta.h"
#define PORTA_CONTA 30900
#define PORTA_SALAS 30901
static const char *const TITULOS[]  = { "CUSA25090", 0 };
/* as funcoes de sala do jogo; tem de entrar antes de ele a iniciar, o que acontece logo depois de sceNpWebApi2Initialize */
static const char *const CARREGAR[] = { "/app0/sce_module/libSceNpCppWebApi.prx", 0 };
static const char *const DOMINIOS[] = { ".channel.or.jp", 0 };

static int32_t usuario(void)
{
    int32_t u = -1; int (*f)(int32_t *) = (int (*)(int32_t *))verdadeira(&r_usuario_inicial);
    return f && f(&u) == 0 ? u : -1;
}
/* apresentacao: conta u64, nome, plataforma 2 (PS4) */
static size_t ola(uint8_t *b, size_t cap)
{
    char nome[20]; uint64_t conta = 0; int32_t u = usuario(); (void)cap; memset(nome, 0, sizeof(nome));
    psn_online_id(u, nome); psn_account_a(u, &conta);
    uint8_t *p = e_n(b, conta, 8); p = e_t(p, nome); *p++ = 2;
    return (size_t)(p - b);
}
/* o servico de usuarios so responde depois que o jogo o liga; sem ele nao ha nome nem conta */
static void *apresenta(void *x)
{
    (void)x; int i = 0;
    while (usuario() < 0) { if (++i == 120) lg("ainda sem usuario do console"); dorme(500000); }
    np2_comeca(); luta_comeca(); elo_comeca(g_servidor_ip, PORTA_SALAS, ola);
    return 0;
}
static void extra(uint64_t b)
{
    static const struct { uint32_t onde; void *nossa; uint8_t ini[14]; } L[] = {
        { 0x1aca5e0, (void *)luta_abre,   { 0x55, 0x48, 0x89, 0xe5, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48 } },
        { 0x1aca770, (void *)luta_fecha,  { 0x48, 0x8b, 0x47, 0x08, 0x48, 0x8b, 0x88, 0x20, 0x08, 0x00, 0x00, 0x48, 0x8b, 0x11 } },
        { 0x1aca7e0, (void *)luta_manda,  { 0x55, 0x48, 0x89, 0xe5, 0x41, 0x57, 0x41, 0x56, 0x41, 0x54, 0x53, 0x48, 0x8b, 0x47 } },
        { 0x1aca8b0, (void *)luta_recebe, { 0x55, 0x48, 0x89, 0xe5, 0x41, 0x57, 0x41, 0x56, 0x41, 0x55, 0x41, 0x54, 0x53, 0x48 } },
        { 0x1acafe0, (void *)luta_existe, { 0x48, 0x8b, 0x47, 0x08, 0x48, 0x8b, 0x88, 0x20, 0x08, 0x00, 0x00, 0x48, 0x89, 0xcf } },
    };
    bool ok = g_servidor_ip != 0;
    for (unsigned i = 0; i < 5; i++) ok = ok && memcmp((void *)(b + L[i].onde), L[i].ini, 14) == 0;      /* tudo ou nada */
    for (unsigned i = 0; i < 5; i++) ok = ok && desviar_funcao(b + L[i].onde, L[i].ini, 14, L[i].nossa);
    lg("luta -> servidor: %s", ok ? "OK" : "FALHOU (server.txt precisa ser um IP)");
    if (!ok) { notificar("NAO redirecionado (ver plugin.log)"); return; }
    if (!abre_linha(apresenta, "online_inicio")) lg("nao consegui abrir a linha de inicio");
}
const Jogo JOGO = {
    .nome = "BLEACH", .pasta = "/data/GoldHEN/BLEACH", .versao = "1.43",
    .titulos = TITULOS, .dominios = DOMINIOS,
    .http_porta = PORTA_CONTA, .carregar = CARREGAR, .extra = extra,
};
