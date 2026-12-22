# Cinders of Chaos | Status e Handoff

Atualizado em **2026-12-22** (`main` em `a153e32d3`, PR #842).
Consulte também [AGENTS.md](AGENTS.md), [ROADMAP.md](ROADMAP.md), [docs/BETA.md](docs/BETA.md) e [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Estado atual
- Branch `main`: `a153e32d3`. Além deste registro, há um PR aberto: [#840](https://github.com/lucas1089/cinders-of-chaos/pull/840) (S4, ensaio da fila com `loadtest.py`), em revisão.
- Beta previsto para **29/01/2027 às 15h** (encerra **21/02/2027 às 23h**). Congelamento de features: **08/01/2027 23:59**.
- **Continuam abertos: F1, F2, F3, F4, F6, S4, S6, B3, B9 e o par 122.** Nenhum resultado abaixo fecha um deles.
- **Duas execuções pendentes em 22/12**, sem resultado registrado aqui:
  - Live testers F2 com 21 bots, pós-#841: [51113523442](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51113523442) (`51e09fcda`).
  - 4ª Campaign matrix, pós-#842: [51116573334](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51116573334) (`a153e32d3`).
- **Cinders Forge** na `main`. Rode `python3 -I tools/forge/forge.py` e abra `http://127.0.0.1:8765`. Configure `base_dir` e `pair_dir` na aba **Ajustes**. Detalhes em [tools/forge/README.md](tools/forge/README.md).

## PRs integrados desde o último registro (#802 a #842)
O #840 é o único número da faixa ainda aberto.
- **Campanha, mundo e servidor**: #802 (preto além do mar e da rocha), #819 (Ato VI para 150 jogadores), #821 (respawn dos chefes de ato, totens e enrage), #822 (`windows-package` monta a campanha por padrão), #827 (Ysolde em posto aberto, sistemas do mapa base desligados), #828 (teto dos totens restantes), #831 (barracas preservadas, callbacks de monstros).
- **Campanha, bots**: #809, #812, #815, #816, #817, #818, #820 (matrix por ato), #825, #826, #832 (reprova ato com zero conclusões), #839 (conta peças do Gambler equipadas direto) e #842 (retoma após morte e desvia de filas).
- **F2, magias novas**: #813, #823, #824, #829, #830, #833, #834, #835, #836, #837 e #841 (isola curas e repete `297` e `359` com verificação).
- **Prontidão do beta**: #803 e #805 (S6), #804 (S4), #807 (F6 e B9), #811 (B9).
- **F4 e cenas**: #806. Em `no-pvp`, a adesão ao PvP se desliga sozinha. Também corrige cutscenes e o guia de quest.
- **Ferramentas**: #808, #810 e #814 (Forge), #838 (modelos de progressão e de magia no Windows sem `ls`).

## Testes e resultados (servidor descartável / CI)

### Campanha (F1): três matrizes, nenhuma aprovada
Cada matriz usa 105 bots Mystic, 15 por ato. A conclusão é passar por todos os alvos do ato.

| Matriz | Commit | Concluíram | Prólogo | Atos I a VI | Erros Lua |
|---|---|---:|---:|---:|---:|
| 1ª, [50917783128](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50917783128) | `60403c9ac` (#820) | 0/105 | 0/15 | 0/90 | 0 |
| 2ª, [50965396987](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50965396987) | `7d0c4eaec` (#826) | 13/105 | 13/15 | 0/90 | 0 |
| 3ª, [51026080717](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51026080717) | `06bc8a81e` (#832) | 12/105 | 12/15 | 0/90 | 0 |

**A 3ª matriz foi REPROVADA.** Os 7 atos rodaram até o fim. O job `Campaign matrix report` falhou no gate por ato: os Atos I a VI tiveram zero conclusões.
Os jobs verdes por ato só dizem que a infraestrutura funcionou.

| Ato (3ª matriz) | Concluíram | Taxa | Alvos OK | Mortes |
|---|---:|---:|---:|---:|
| Prólogo | 12/15 | 80% | 64/75 | 3 |
| I | 0/15 | 0% | 29/75 | 14 |
| II | 0/15 | 0% | 31/75 | 15 |
| III | 0/15 | 0% | 54/75 | 10 |
| IV | 0/15 | 0% | 29/75 | 15 |
| V | 0/15 | 0% | 37/75 | 13 |
| VI | 0/15 | 0% | 20/75 | 5 |
| **Total** | **12/105** | **11%** | **264/525** | **75** |

- Dos 86 alvos que falharam, 75 foram por morte e 11 por rota. Outros sete bots esgotaram as 4 horas.
- Mortes concentradas em Vilas Dizimadas (13), Catacumbas (10), Salões do Coro (14) e Rios de Lava (10).
- No Ato VI, dez bots pararam na rota do Lago de Fogo.
- O #842 trata a retomada após morte e as filas. A eficácia ao vivo depende da 4ª matriz.
- Sem prova ao vivo: chefes dos Atos I a VI, teto e reinício do enrage (#821) e cópias extras do Ato VI (#819).

### Magias novas (F2): parcial
- **Live testers [51066658829](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51066658829)** (`5bab8ebc7`, 21 bots): `new_spells` com **15 PASS, 1 FAIL e 5 SKIP**, 0 erros Lua.
  - **185/189** magias com prova limpa em ao menos um bot. No critério estrito, em todos os bots que tentaram, são 183/189.
  - Sem prova limpa nesse run: `297` Sight of the Hunt, `359` Final Bow, `408` Shadow Breath e `435` Purifying Light.
  - O job ficou verde mesmo com o FAIL. Verde ali não quer dizer F2 aprovado.
- **Vídeos no par 121**: 21/21 classes e 189/189 magias gravadas, em cliente automatizado. A auditoria não inspecionou os quadros.
  - Runs [50986413165](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986413165), [50986417094](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986417094) (seis classes válidas; o job falhou no Inquisitor), [50986420859](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50986420859), [51005005543](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51005005543) (Inquisitor refeito) e [51055232082](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51055232082) (Beastmaster refeito).
- **Aprovação visual do dono**: só Inquisitor e Beastmaster, **2/21 classes e 18/189 magias**. Os GIFs das outras 19 classes foram entregues e aguardam o dono.
- **Barras de arte** (240 figuras: 216 efeitos e 24 projéteis): `craft_check.py` 240 PASS. `sprite_quality.py` 30 PASS e 186 FAIL, só nos efeitos. `style_check.py` 74 PASS e 166 FAIL. A decisão sobre as receitas é do dono.

### Registros anteriores
- `worldwalk` completo do F1: **171/171 alvos OK**, 0 erros Lua, somando `50702035666`, `50713402316` e [50732129579](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50732129579). Prova o mapa andável, não a quest principal.
- `story:Mystic` nível 8, run [50810312398](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50810312398), antes do #800: 7/35 alvos. Substituído pelas matrizes acima.
- **B6 local** (21/12): 377 arquivos Lua do cliente e 8 checadores Python passaram. Instalação e atualização completas são validadas no CI (`Update from the live code`).

## Chaves e pendências do Beta
- `pvp_optin_config.lua`: `enabled = true` (F4). Falta a sessão humana no pacote do beta.
- `beta_config.lua`: `enabled = true`, janela `2027-01-29 15:00` a `2027-02-21 23:00` (B11: confirmar ao vivo em `chaos_beta_testers`).
- `altar_config.lua`: `enabled = false` (F3, falta a sessão da equipe no cliente).
- `wandering_paths_config.lua`: `enabled = false` (F6). O NPC Pathwarden some junto com a chave (#807). O teste `wandering_paths` ao vivo segue pendente.
- **F2 e par 122**: `PAIR_ASSETS = 121`, `PAIR_MEGA5 = 122`, `PAIR_DONOR2 = 122`. Falta montar, aprovar e publicar o par 122.
- **S4 (fila de espera visível)**: em código (src-patch 0105, módulo `client_chaos_loginqueue`). O #840 traz o ensaio com `loadtest.py` e está aberto. Falta conferir num servidor cheio.
- **S6 (nota de patch do beta)**: rascunho bilíngue `_2027-01-29.md` e `_2027-01-29.pt-br.md` em `server/data/patchnotes/`, oculto por `_` (#803). O CI confere o glossário (#805). Falta revisar após 08/01, renomear e ver abrir na primeira entrada.
- **B9 (pagamentos desligados)**: código pronto. `beta_config.lua` tem `payments = false` (#807) e o `pay-set` sincroniza o item Doar do site (#811). Falta a conferência no app e no site instalado.
- **B3**: decisões do dono em docs/BETA.md, entre elas `beta_mode`.
- **Bloqueios humanos/VPS**: `B1–B3, B5, B7–B16` em [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Próximos passos ao retomar
1. **Auditar os dois runs pendentes** (`51113523442` e `51116573334`). Leia os artefatos, não só a cor do job. Depois atualize este arquivo e o F1 e o F2 de docs/BETA_READINESS.md.
2. **F2**: provar ao vivo `297`, `359`, `408` e `435`. O dono olha os GIFs das 19 classes restantes e decide sobre as barras de arte e o par 122.
3. **F1**: levar a quest principal até o fim do Ato I por um bot, meta mínima do portão.
4. **Sessão humana no cliente** para F1, F3 e F4, além dos bots em servidor descartável.
5. **S4**: concluir a revisão do #840 e conferir a fila num servidor cheio.
6. **Dono**: B3, conferência do B9, F6 fora ou dentro do beta e infraestrutura (B1 a B16).

## Observações do ambiente
- Clientes em `unity/` e `client/android/` estão pausados. App admin em `android/` segue ativo.
- Não commitar `tools/forge/forge.json`, `tools/forge/data/`, `tools/forge/out/`, `tools/forge/backups/` nem binários.
- `server/tests/*_test.lua` completo excede 10 min localmente; use o job de CI `Server and client unit tests (Lua 5.3 and LuaJIT, parallel)`.
