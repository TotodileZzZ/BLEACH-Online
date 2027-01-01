#pragma once
#include <stdint.h>
/* luta.c - troca de mensagens entre jogadores (Netlib::Transmission do jogo), levada pelo nosso servidor */
void luta_comeca(void);
uint32_t luta_abre(void *t, const uint8_t *par);                     /* 0x1aca5e0 */
void     luta_fecha(void *t, uint32_t canal);                        /* 0x1aca770 */
int      luta_manda(void *t, const uint8_t *inf);                    /* 0x1aca7e0 */
int      luta_recebe(void *t, uint8_t *reg, int max);                /* 0x1aca8b0 */
uint8_t  luta_existe(void *t, uint64_t conta, uint32_t tipo);        /* 0x1acafe0 */
