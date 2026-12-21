# Cinders of Chaos | Status e Handoff

Atualizado em **2026-12-21** (`main` em `80e1872b6`).
Consulte também [AGENTS.md](AGENTS.md), [ROADMAP.md](ROADMAP.md), [docs/BETA.md](docs/BETA.md) e [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Estado atual
- Branch `main`: `80e1872b6` (árvore limpa, zero PRs abertos antes deste registro).
- Beta previsto para **29/01/2027 às 15h** (encerra **21/02/2027 às 23h**). Congelamento de features: **08/01/2027 23:59**.
- **Cinders Forge** pronto na `main` (PRs #779 a #791). Rode `python3 -I tools/forge/forge.py` e abra `http://127.0.0.1:8765`. Configure `base_dir` e `pair_dir` na aba **Ajustes**. Detalhes em [tools/forge/README.md](tools/forge/README.md).
- Nenhum teste `live-testers.yml` está em andamento (pausado a pedido de Lucas após integrar o PR #800).

## Últimos PRs integrados nesta sessão
- **#793** (`2adf93fb4`): removeu falsos `floorchg` por nome em `tester_worldroute.py`, penalizou fendas diagonais (`SQUEEZE_PENALTY = 40`) e protegeu registros após fuga em `tester_worldwalk.py`.
- **#795** (`06a99f9a7`): restaurou `from itemdb import C` em `tester_worldroute.py` e adicionou teste de `Router._load()`.
- **#798** (`f8b6da993`): corrigiu `loadtest.py` (`class_stats` negativo abaixo do nível 8) e `newplayer_core.lua` (loop em `addMana` dentro de `int32`).
- **#800** (`80e1872b6`): limitou o `melee` de `Mechanical Fighter` (`-500` → `-130`) em `server/tools/patch_base_monsters.py` e `server/data/spells/guardian_hits.csv`; adicionou esquiva lateral/diagonal (`foot_retreat_escape`) em `tester_core.py` e `testers.py` quando o recuo direto está bloqueado, sem gastar cota quando `gone == 0`.
- Integrados em paralelo na `main`: **#794** (`b82a8d982`, cutscenes O1061), **#796** (`7ae80af35`, monstros donor2 par 122 O1062), **#797** (`4a942b6c1`, gemini redraw donor2) e **#799** (`55c14f83d`, objetivo de quest no minimapa).

## Testes e resultados confirmados (servidor descartável / CI)
- **Beta F1 `worldwalk` completo: 171/171 OK (`MISSING: []`), 0 erros Lua** (somando as execuções `50702035666`, `50713402316` e o foco aprovado [50732129579](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50732129579) `17/17 PASS`, 0 mortes, 0 erros Lua).
- **`story:Mystic` nível 8 (antes do #800)** — run [50810312398](https://github.com/lucas1089/cinders-of-chaos/actions/runs/50810312398) (`f8b6da993`, `52m27s`):
  - `server-errors.txt`: **0 erros Lua** (PR #798 confirmado ao vivo).
  - **7/35 alvos OK** (Prólogo 100%: `Warden Ysolde`, `Brenmoor em chamas`, `Estrada das Cinzas`, `Poço de Brenmoor`, `The Well Ghoul`; Ato 1: `Warden Ysolde`, `Campos de Varn`).
  - Falhou no nível 35 em `Vilas Dizimadas` (`40359,41683,7`): morto por `Mechanical Fighter` (invocado por `Furious Troll` com melee `-500`) com tile atrás ocupado no recuo. **Ambas as causas foram corrigidas no PR #800.**
- **PR #800 testes locais e CI**:
  - `patch_base_monsters_test.py` OK (e cópia real de `mechanical_fighter.xml`: `-500 -> -130`, idempotente na 2ª execução).
  - `testers_test.py`: `1002/0`. `tester_worldwalk_test.py`: `498/0`. `survey_guardian_hits_test.py`: OK.
  - `onehit_model.py --check`, `guardian_model.py --check`, `descent_model.py --check`: OK.
  - `check_names.py`: OK.
  - CI do PR #800: **20/20 checks aprovados** (`Native checks` pulado), incluindo `Update from the live code` (`15m14s`), `Campaign world audit`, `Balance models`, `Server and client unit tests` e CodeQL.
- **B6 local**: 377 arquivos Lua do cliente passaram (`luajit` + `lua5.3`) e os 8 checadores Python de CI passaram. Instalação limpa local (`/tmp/cinders_live_test/`) tem árvore parcial do servidor; instalação/atualização completa validada no CI (`Update from the live code`).

## Chaves e pendências do Beta
- `pvp_optin_config.lua`: `enabled = true` (PvP por adesão).
- `beta_config.lua`: `enabled = true`, janela `2027-01-29 15:00` a `2027-02-21 23:00` (B11: confirmar ao vivo em `chaos_beta_testers`).
- `altar_config.lua`: `enabled = false` (F3 pendente sessão humana da equipe).
- `wandering_paths_config.lua`: `enabled = false` (F6 desligado).
- **F2 (`new_spells`)**: `PAIR_ASSETS = 121`, `PAIR_MEGA5 = 122`, `PAIR_DONOR2 = 122` (aguardando build do par 122 e checagem `new_spells` ao vivo).
- **S4 (fila de espera visível)**: em código (src-patch 0105, módulo `client_chaos_loginqueue`); falta build da engine e teste num servidor cheio.
- **S6 (nota de patch do beta)**: última nota em `server/data/patchnotes/` é `2026-12-09.pt-br.md`.
- **Bloqueios humanos/VPS**: `B1–B3, B5, B7–B16` em [docs/BETA_READINESS.md](docs/BETA_READINESS.md).

## Próximos passos ao retomar
1. **Reexecutar `live-testers.yml` na `main` (pós-#800)** para validar Prólogo + Ato 1 (`Grael`) com `story:Mystic`:
   - `world=campaign`, `mode=worldwalk`, `only=story:Mystic`, `bots=1`, `minutes=90`, `levels=8`, `switch_on=false`.
   - Conferir `server-errors.txt` (0 erros Lua) e se `Vilas Dizimadas`, `Fortaleza do Dízimo` e `Grael` passam sem morte.
2. **Sessão humana no cliente** (obrigatória para fechar F1, F3 e F4 além dos bots em servidor descartável).
3. **Itens S/F restantes** conforme prioridade de Lucas: `F2 new_spells` ao vivo, rascunho da nota de patch do beta (`S6`), UI da fila de login (`S4`) ou `ui-tour` na `main`.

## Observações do ambiente
- Clientes em `unity/` e `client/android/` estão pausados (falhas de build Android no CI são esperadas). App admin em `android/` segue ativo.
- Artefatos baixados de runs anteriores ficam em `/tmp/lt_50702035666/`, `/tmp/lt_50713402316/`, `/tmp/lt_50724556910/`, `/tmp/lt_50732129579/`, `/tmp/lt_50804149003/` e `/tmp/lt_50810312398/`.
- Não commitar `tools/forge/forge.json`, `tools/forge/data/`, `tools/forge/out/`, `tools/forge/backups/` nem binários.
- `server/tests/*_test.lua` completo excede 10 min localmente; use o job de CI `Server and client unit tests (Lua 5.3 and LuaJIT, parallel)`.
