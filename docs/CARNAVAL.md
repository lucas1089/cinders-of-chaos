# Carnaval das Brasas (O923)

Evento de temporada para o Carnaval. Em inglês: Ember Carnival. Chave no código: `carnaval`.

Ligado: `carnaval_config.lua` `enabled = true`.
Mas o evento só roda dentro da janela do Carnaval.
No resto do ano nada muda no live.

## A janela

- Começa na sexta antes da terça de Carnaval, às 00:00.
- Termina na Quarta-feira de Cinzas, às 14:00.
- Hora de Brasília, sempre UTC-3.
- A terça de Carnaval é a Páscoa menos 47 dias.
- A Páscoa vem de `data/lib/chaos_easter.lua`.

| Ano | Abre | Fecha |
|---|---|---|
| 2026 | sexta 13/02 00:00 | quarta 18/02 14:00 |
| 2027 | sexta 05/02 00:00 | quarta 10/02 14:00 |
| 2028 | sexta 25/02 00:00 | quarta 01/03 14:00 |
| 2029 | sexta 09/02 00:00 | quarta 14/02 14:00 |

## Foliões mascarados

1. Nas hunts, 1 em 40 respawns vira um folião.
2. É o mesmo monstro, com as cores da faixa de nível.
   São seis faixas de cores, do nível 8 ao 2500.
3. No máximo 80 foliões no servidor.
   No máximo 2 num quadrado de 64 por 64 SQM.
4. Quem deu 10% do dano ganha de 3 a 6 confete.
5. Os foliões somem quando o evento fecha.

## O desfile

1. Todo dia às 20:00 sai um desfile de cada templo.
2. Aviso 5 minutos antes.
3. Seis Ember Revelers andam uma volta de 37 SQM.
   Um passo a cada 0,9 segundo, com fogos.
4. Siga perto da frente, até 4 SQM.
   Fique junto em 60% dos passos.
5. No fim, esteja a até 5 SQM do último passo.
6. Presente, uma vez por dia por personagem:
   - 25 confete;
   - 1 Orb of Awakening;
   - um pouco de gold no banco (0,03 hora de hunt do nível).
7. Nível mínimo: 8.

## Rei Momo

Fica ao lado do templo de Cinderhold enquanto o evento está aberto.
Diga "trade", "troco" ou "confete" para abrir a janela.
Para comprar, fique a até 4 SQM dele.

| Oferta | Confete |
|---|---|
| Crow Skull Mask (peça de cabeça) | 350 |
| Feather Crest (peça de cabeça) | 400 |
| Flower Crown (peça de cabeça) | 350 |
| Petal Cape (capa) | 450 |
| 10 fogos de artifício | 15 |
| 3 Orbs of Awakening | 20 |
| 1 Orb of Upheaval | 40 |
| 2 Whetstones | 30 |

As máscaras e a capa são cosméticos que já existem no jogo.
Não tem arte nova.
Os fogos soltam um anel de efeitos em volta do personagem.
Um fogo a cada 3 segundos.

## Fim do evento

O confete que sobrar vira gold no banco.
Taxa: 0,0005 hora de hunt do nível por confete.
A troca acontece no primeiro login depois da janela.

## Testadores

Os bots testadores ficam de fora.
Não ganham confete, presente nem compram do Rei Momo.

## Comandos da equipe

- `/carnaval status`: estado, janela e desfiles.
- `/carnaval on`: abre agora.
- `/carnaval off`: fecha agora.
- `/carnaval auto`: volta a seguir a janela.
- `/carnaval parade`: começa o desfile de hoje agora.

No painel de admin: Eventos > Ember Carnival.

## Equilíbrio

- O presente do desfile vale 0,18 da curva de gold da hunt.
- O confete dos foliões, virado em gold, soma 0,05 a 0,09.
- Hunt com foliões: 1,05 a 1,09 da curva.
- O limite é 1,5. Modelo: `tools/gold_faucets_model.lua`.

## Cliente

Módulo `game_carnaval`.
Um chip no alto do mapa mostra o confete e o tempo do próximo desfile.
Clique no chip para abrir a janela.
Sem card no menu: é um evento de temporada.

## Arquivos

- Servidor: `carnaval_core.lua`, `carnaval_config.lua`, `carnaval.lua`.
- NPCs: `King Momo.xml`, `Ember Reveler.xml` (passo de instalação `carnaval`).
- Opcode 134. Storages 7103260 - 7103269.
- Testes: `tests/carnaval_test.lua`, `carnavallogic_test.lua`, `install_carnaval_test.py`.
- Detalhes em inglês: server/README.md "Ember Carnival (O923)".

Ainda não rodou num cliente nem no servidor live.
