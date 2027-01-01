# BLEACH-Online: online próprio do BLEACH Rebirth of Souls no PC, PS4 e PS5

Servidor e plugins para jogar as salas online do *BLEACH Rebirth of Souls* entre amigos, sem depender dos servidores oficiais,
com **crossplay entre PC, PS4 e PS5**, que o jogo original não tem entre PC e consoles. No PS5 roda o **jogo nativo**, sem PSN.

> Projeto pessoal, para cópias próprias do jogo e consoles com jailbreak. Não inclui nenhum arquivo do jogo.

## Situação (01/01/2027)

| Quem cria a sala | Quem entra | Luta até o fim |
|---|---|---|
| PC | PS4 | ✅ |
| PS4 | PC | ✅ |
| PS4 | PS5 | ✅ |
| PS5 | PS4 | ✅ |
| PC | PS5 | ✅ |
| PS5 (virou dono quando o PC saiu) | PC | ✅ |

Depois da luta os dois voltam para a sala e podem começar outra. As salas do jogo são só de **2 pessoas**.

**Falta testar:** partida livre (casual), ranqueada, dois aparelhos da mesma plataforma e pela internet com VPN (ZeroTier).
**Ainda não tem:** pontos e classificação. O servidor responde tudo zerado.

**Versões:**

| | Jogo | Versão |
|---|---|---|
| PC | Steam | programa de 28.283.464 bytes |
| PS4 (GoldHEN) | `CUSA25090` | **1.43**, na cópia adaptada para sistema antigo |
| PS5 (nexHEN) | `PPSA03639` | **01.040.003** |

Em outra versão os plugins não devem funcionar.

Os arquivos prontos estão na [release](https://github.com/TotodileZzZ/BLEACH-Online/releases), em três zips: PC, PS4 e PS5. Baixe só o do seu aparelho.

## 1. Servidor (Windows ou Linux)
Python 3.10 ou mais novo, sem instalar pacotes.

1. O jogo cifra a conversa com o servidor de contas. A chave não está aqui: este programa a encontra na **sua** cópia do jogo do PC
   e grava em `servidor/chave.txt`. Ele só lê o jogo.
   ```
   python -X utf8 tools/pega_chave.py "C:\...\steamapps\common\BLEACH Rebirth of Souls"
   ```
2. Ligue o servidor:
   ```
   python -X utf8 servidor/servidor_bleach.py
   ```

| Porta | Para quê |
|---|---|
| TCP 30900 | contas (login do jogo) |
| TCP 30901 | salas e luta |

A luta também passa pelo servidor, então os jogadores não precisam abrir portas: só quem hospeda. As contas ficam em `dados/contas.db`.

Para ligar sozinho no Linux, use `servidor/servico/bleach.service` como serviço do usuário, com esta pasta em `~/bleach-online`.

**Use em rede de casa ou VPN.** O servidor não pede senha: quem alcança as portas consegue entrar.

## 2. PC
1. Descompacte o zip do PC em qualquer pasta, **fora** da pasta do jogo.
2. Em `BLEACH-Online.ini`, escreva o IP do servidor e a pasta do jogo.
3. Abra a Steam e depois o `BLEACH-Online.exe`.

Nenhum arquivo do jogo é alterado. O programa abre o jogo direto, sem o EasyAntiCheat, por isso **só serve para o nosso servidor**.
Para jogar no oficial, feche e abra pela Steam, como sempre. Não use junto com mods que mudam a luta.

## 3. PS4
1. Ponha o `bleach.prx` em `/data/GoldHEN/plugins/`.
2. Crie a pasta `/data/GoldHEN/BLEACH/` com o `server.txt`, só com o IP do servidor.
3. Em `/data/GoldHEN/plugins.ini`:
   ```
   [CUSA25090]
   /data/GoldHEN/plugins/bleach.prx
   ```

## 4. PS5
1. Ponha o `bleach-ps5.prx` em `/data/GoldHEN/plugins/`.
2. Crie a pasta `/data/GoldHEN/BLEACH/` com o `server.txt`, só com o IP do servidor.
3. Em `/data/nexHEN/plugins.ini`:
   ```
   [PPSA03639]
   /data/GoldHEN/plugins/bleach-ps5.prx?autoload
   ```

Ao abrir o jogo aparece o aviso "online proprio ligado" com o IP. **Confira o IP:** se o `server.txt` não puder ser lido, o plugin do PS5
usa um endereço reserva, `192.168.1.19`. Para mudar, troque `servidor_padrao` em `plugin_consoles/jogos/bleach-ps5/jogo.c` e compile.

Nos dois consoles não precisa mudar o DNS. O plugin responde no lugar da PSN, inclusive na assinatura Plus, e isso só vale com o
plugin ligado. O que ele fez fica em `/data/GoldHEN/BLEACH/plugin.log`.

## Como funciona
- **PC:** o plugin troca, na memória, as salas e a conexão da Steam pelas nossas. A Steam continua cuidando do login e dos nomes.
- **PS4 e PS5:** o plugin faz o papel da PSN (conta, salas, avisos e conexão entre jogadores) e leva tudo ao servidor. No PS5 o código
  do jogo não pode ser lido nem alterado, então só a tabela de funções do sistema é trocada.
- **Tradução:** PC, PS4 e PS5 mandam os dados da sala e do jogador em formatos diferentes: a Steam usa um número de 64 bits, o PS4
  um de 16 e o PS5 a conta inteira. O servidor converte na passagem (`servidor/traduz.py` e `servidor/ponte.py`).
- **Nomes iguais:** os consoles separam os jogadores pelo nome. Se um PC tem o mesmo nome de um console, ele aparece lá com `_PC` no
  fim. Dois **consoles** com o mesmo nome na mesma sala não funcionam.

## Compilar
- **PC:** `bash plugin_pc/build.sh` (LLVM e as bibliotecas do Visual Studio). Sai em `out/pc`.
- **Consoles:** `BLEACH_DEPS=pasta bash plugin_consoles/tools/build.sh bleach` (ou `bleach-ps5`). Precisa do OpenOrbis, do SDK de plugins
  do GoldHEN e do LLVM. Sai em `plugin_consoles/out`.
- **Testes:** `python -X utf8 servidor/teste.py` confere a tradução e as salas com jogadores de mentira.

## Se der problema
| O que aparece | Causa provável |
|---|---|
| `falta servidor/chave.txt` ao ligar o servidor | rode o `tools/pega_chave.py` (parte 1) |
| "Nao achei o jogo" no PC | `pasta=` errada no `BLEACH-Online.ini` |
| Aviso "falta o server.txt" no console | arquivo ausente ou com algo além do IP |
| Nenhum aviso no console | plugin desligado no `plugins.ini`, ou jogo em outra versão |
| O plugin parou de abrir no PS4 | outro programa reescreveu o `plugins.ini` (o XeMo faz isso): ponha a seção `[CUSA25090]` de volta |
| A luta engasga | Wi-Fi: prefira cabo |

O `BLEACH-Online.log` (PC), o `plugin.log` (consoles) e a pasta `dados/` têm nomes e números de conta: **não publique**.

## Créditos
- OpenOrbis e GoldHEN Plugins SDK.
- Servidor e plugins: TotodileZ.
