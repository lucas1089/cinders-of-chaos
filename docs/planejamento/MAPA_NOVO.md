# Plano do mapa novo

Escrito em 11/12/2026, com as decisões do dono do mesmo dia. Atualizado em 17/12/2026.
O beta abre em 29/01/2027 às 14h. Os critérios de entrada estão em [BETA.md](../BETA.md).

## Resumo

O mapa novo é um mundo só, feito para a campanha de [campanha principal](CAMPANHA.md): prólogo, 6 atos e epílogo, em três mundos empilhados, Terra, Céu e Inferno. Ele tem que estar jogável no beta do fim de janeiro de 2027, e em 11/12 sobravam cerca de 7 semanas.

- **Escala:** 4 cidades base, cerca de 21 zonas de campanha (3 por ato e 3 no prólogo), um chefe por ato e o endgame ligado ao epílogo.
- **Como se constrói:** gerado pelas nossas ferramentas (gerador de mundo, planejador de áreas, editor) e acabado à mão no editor, zona por zona.
- **Ordem:** Terra primeiro, porque é o que o beta mostra nas primeiras horas. Depois Céu e Inferno, e por último o endgame.
- **Regra:** nada do mapa atual entra no mapa novo sem passar pelas mesmas auditorias de mapa, casas, hunts e bots.

## O que já temos

Quase tudo para gerar o mundo já existe. O que falta é o conceito de ato e o caminho para instalar um mapa novo no servidor.

| Peça | O que faz hoje | O que falta para o mapa novo |
| --- | --- | --- |
| Gerador de mundo (world\_gen.py, O855/O860) | Até 8 continentes de tema Terra, Céu ou Inferno, com cidade, esgoto, sala de teleporte, até 16 hunts ligadas a pé, casas reais, NPCs, estradas e sala de quest. Audita alcance, tiles e casas | Zonas em ordem de ato em vez de um grafo aleatório, mais de 1 cidade por continente, chefe por zona, travas de progresso |
| Planejador de áreas | Uma área de até 200x200 em 1 a 4 andares: rios, lagos, platôs, cascatas, ruínas, prédios, spawns, chefe | Só aceita origens nos blocos de conteúdo; precisa aceitar as posições do mundo novo |
| Editor de mapa | Generate here, Link hunts, Teleport room, construtor de cidades, estilos de masmorra, marcos, auditorias e correções | Nada: é onde cada zona ganha o acabamento à mão |
| Arte (par 119 no ar) | Terra: floresta, caverna, pântano, cripta (kit 105). Céu: céu em ruínas (97), Céu da biblioteca (98), ilhas (104), bordas do vazio (107). Inferno: fosso do Inferno (98), campo de lava (103). Cascatas (116) | Decor dos pares 110-114 só entra pelo editor, à mão |
| Monstros | 829 monstros de hunt e 33 chefes no bounty pool | Faltam monstros acima do nível 1500 (só 16) e os chefes de ato da campanha |
| Conteúdo fora do mapa base | 90 áreas planejadas, anexos, salas importadas, as 9 zonas da Guerra dos Reinos e todas as instâncias (Torre, Rifts, raids, arena) ficam fora do mapa base | Continuam valendo: só mudam os portais que levam até elas |

Não existe hoje um passo do install\_all.py que instale um mundo gerado. O mapa base atual, com 20 cidades e 1.057 casas, entra por uma série de passos que assumem as posições dele.

## Estrutura do mundo

Os três mundos são três continentes separados no mesmo mapa. A campanha liga um ao outro por dois lugares da história, a Escadaria Partida e a Ferida, e cada mundo tem a sua cidade base.


A Escadaria e a Ferida são zonas jogáveis, não portais: a subida e a descida são parte do ato. Depois que o jogador passa por elas, os templos das cidades ligam os mundos direto.

## Zonas por ato

A campanha leva o jogador do nível 1 a cerca de 400 em 13 a 15 horas, com 3 zonas por ato e a do chefe no fim. As faixas de nível saem da curva atual do progression\_model.lua: nível 100 com cerca de 1 hora de caça, 300 com cerca de 9. A campanha tem história e caminhada, então fica um pouco atrás dessa curva.

| Ato | Zona | Níveis | Bioma e arte | Chefe | Tamanho | Minutos |
| --- | --- | --- | --- | --- | --- | --- |
| Prólogo | Brenmoor em chamas | 1-5 | vila de floresta | nenhum | 120x100 | 10 |
| Prólogo | Estrada das Cinzas | 5-10 | floresta | nenhum | 140x80 | 10 |
| Prólogo | Poço de Brenmoor | 10-15 | caverna, 2 andares | O Carniçal do Poço | 80x80 | 10 |
| I | Campos de Varn | 15-35 | floresta e pântano | nenhum | 180x140 | 40 |
| I | Vilas Dizimadas | 35-55 | floresta, ruínas de casas | nenhum | 160x140 | 40 |
| I | Fortaleza do Dízimo | 55-80 | masmorra, 3 andares | Grael, o Coletor de Dízimos | 120x120 | 40 |
| II | Subúrbios de Ostenvale | 80-110 | cidade em ruínas | nenhum | 180x160 | 50 |
| II | Catacumbas da Brasa Negra | 110-140 | cripta (kit 105) | nenhum | 140x140 | 50 |
| II | Catedral de Ostenvale | 140-180 | salão, 3 andares, cripta da ascensão | Velkara, a Alta Sacerdotisa | 120x140 | 50 |
| III | Escadaria Partida | 180-195 | ilhas do céu (104), subida | nenhum | 60x200 | 30 |
| III | Jardins do Firmamento | 195-220 | céu em ruínas (97), cascatas (116) | nenhum | 180x180 | 45 |
| III | Casas dos Servos | 220-240 | céu em ruínas, casas partidas, sangue | Ithrael, o Serafim Caído | 160x140 | 45 |
| IV | Muralhas da Cidadela | 240-260 | céu da biblioteca (98) | nenhum | 180x140 | 50 |
| IV | Salões do Coro | 260-285 | salão celeste, 2 andares | nenhum | 140x140 | 50 |
| IV | Salão do Coro | 285-300 | salão celeste, arena do chefe | Malchior, General da Legião Escarlate | 80x80 | 50 |
| V | A Ferida | 300-320 | fosso do Inferno (98), descida | nenhum | 80x160 | 30 |
| V | Rios de Lava | 320-345 | campo de lava (103) | nenhum | 200x160 | 45 |
| V | Fundo das Fornalhas | 345-365 | caverna de lava, 3 andares | Thraxas, Senhor das Fornalhas | 140x140 | 45 |
| VI | Lago de Fogo | 365-380 | campo de lava, pontes | nenhum | 180x140 | 50 |
| VI | Catedral Invertida | 380-395 | salão do Inferno com pedra do céu | nenhum | 160x160 | 50 |
| VI | Trono sem Rosto | 395-400 | arena de 3 fases | Caelith, o Portador da Chama | 80x80 | 50 |

Os tamanhos e minutos são a primeira estimativa e vão ser medidos com os bots de jornada (O654) antes do beta. Cada zona é ligada à seguinte a pé. Cada cidade base tem um portal para o início de cada zona já visitada, como os waypoints do gênero.

### Capacidade no lançamento

No lançamento muitos jogadores começam juntos. No pior caso, cada spawn do início tem que aguentar pelo menos 400 jogadores ao mesmo tempo.

- **Cópias de zona:** cada zona tem várias cópias iguais lado a lado no mapa, com cerca de 50 jogadores cada uma. O jogador entra na cópia menos cheia. O prólogo e o ato I têm 8 cópias, o ato II tem 4 e os atos seguintes têm 2.
- **Densidade:** cada cópia do prólogo e do ato I tem pelo menos um bloco de spawn para cada 2 jogadores. Assim ninguém fica parado esperando monstro.
- **Escala depois do lançamento:** as cópias fecham quando ficam vazias e reabrem conforme o número de jogadores online.
- **Medição:** os bots de teste enchem uma cópia com 50 jogadores e o prólogo inteiro com 400 antes do beta.

## Cidades base

São 4 cidades, uma por par de atos e mais Ostenvale. Ostenvale é a capital e a cidade principal depois da campanha, no papel que Cinderhold tem hoje.

| Cidade | Mundo | Abre no | Tamanho | Casas | Serviços |
| --- | --- | --- | --- | --- | --- |
| Acampamento de Brenmoor | Terra | Prólogo | 90x80 | 4 | templo, depot, ferreiro (crafting), poções, Oren |
| Ostenvale | Terra | Ato II | 200x200 | 8 bairros, cerca de 120 casas | templo, depot, banco, mercado, todas as lojas, sala de teleporte do endgame, guildas, arena |
| O Mirante | Céu | Ato III | 120x100 | 6 | templo, depot, lojas do Céu, Ysolde depois do ato IV |
| Bastião dos Irredentos | Inferno | Ato V | 140x120 | 8 | templo, depot, lojas do Inferno, fosso de luta (arena), Vorgath depois do ato V |

- Cada cidade tem o portal de waypoint das zonas já visitadas e um portal para cada outra cidade já aberta.
- As casas ficam sobretudo em Ostenvale, que fica aberta para todos depois do ato II. As outras cidades têm poucas casas, para quem gosta de morar no Céu ou no Inferno.
- O gerador hoje faz uma cidade por continente. A Terra precisa de duas, então essa é a primeira mudança no gerador.

## Endgame no mapa

O endgame vai do nível 400 ao 2500, e a maior parte dele já existe fora do mapa base. O mapa novo só precisa dar a cada parte um lugar na história e um portal.

| Parte | Onde fica hoje | Lugar no mapa novo | Como se chega |
| --- | --- | --- | --- |
| Hunts de 400 a 2500 | 90 áreas planejadas e 5 anexos, nos blocos de conteúdo | Divididas pelos três mundos conforme o bioma: as de floresta e cripta na Terra, as de céu no Céu, as de lava no Inferno | Guia das Sendas Errantes em Ostenvale: hunt aleatória perto do nível, com modificadores (sem teleporte direto) |
| Hunts novas para o topo | Faltam: só 16 monstros acima do nível 1500 | Regiões abertas do Inferno, ao redor do Trono | A pé desde o Bastião e pelas Sendas Errantes |
| Rifts | Instâncias a partir de x 20480 | Fendas nos Jardins do Firmamento, onde a campanha as apresenta | NPC das Rifts em cada cidade |
| Torre Infinita | Instância em x 2000 | O topo da Escadaria Partida | Portal no meio da Escadaria |
| Waystones | Caixas no mapa base atual | Um atlas nas três cidades, com mapas de cada mundo. No beta o Waystone Atlas fica desligado (AGENTS.md) | NPC do atlas |
| Chefes de mundo | Posições no mapa base | Versões fortes dos chefes de ato, nas suas próprias arenas, e senhores demônios no Inferno | A pé, com anúncio de horário |
| Raids e masmorras | Instâncias | Entradas no Salão do Coro e no Fundo das Fornalhas | Porta na zona |
| Arena e battleground | Instâncias | Fosso de luta do Bastião e arena de Ostenvale | NPC |
| Guerra dos Reinos (desligada) | 9 zonas de fronteira prontas | A fronteira entre Céu e Inferno, onde a Ferida se abre (O864 §14.1) | Portais dos templos, quando ligada |

As instâncias (Torre, Rifts, raids, arena, masmorras e as outras) usam grades fixas de coordenadas abaixo de x 25000. O mundo novo fica fora delas.

### Sendas Errantes

No endgame não há teleporte direto para as hunts. O Guia das Sendas, um NPC em Ostenvale, manda o jogador para uma hunt aleatória perto do nível dele, com modificadores aleatórios, como uma aposta.

- **Sorteio:** a hunt sai de uma faixa de cerca de 15% abaixo a 15% acima do nível do jogador, entre as hunts do endgame nos três mundos.
- **Modificadores:** cada hunt sai com 1 a 3 modificadores, como monstros mais rápidos, mais vida, elemento extra, mais monstros ou pouca cura. Cada um aumenta a experiência, o loot ou as duas coisas.
- **Gold para apostar alto:** o jogador pode pagar gold para subir o nível da hunt, garantir um modificador a mais ou mais difícil, ou sortear de novo. Quanto mais difícil, maior a recompensa. O gold gasto aqui é um sumidouro de gold do endgame.
- **Sem sair caro demais:** a hunt dura um tempo fixo ou até o jogador sair, e a volta é pelo Portal da Cidade. Morrer encerra a hunt.
- **Base que já existe:** o sistema reaproveita as regras de modificadores e níveis das Waystones e o cálculo de experiência e loot das hunts. O modelo de balanceamento vai garantir que a recompensa extra fique na mesma proporção do risco.

#### Modificadores das Sendas

As Sendas usam os 25 modificadores das Waystones e mais 9 que hoje só existem nas Rifts, num total de 34. Os outros 3 das Rifts ficam de fora porque dependem do guardião ou das vidas da Rift (Twin Guardians, Wrathful Guardian e Fragile).

| Modificador | Efeito na Senda | Tipo |
| --- | --- | --- |
| Swarm | +1 a 5 monstros em cada grupo | prefixo |
| Teeming | +20 a 70% de grupos de monstros | prefixo |
| Warbands | 10 a 40% dos grupos vêm como bandos raros | prefixo |
| Single Brood | Todos os grupos são do tipo mais forte da hunt | prefixo |
| Frayed Wards | Resistência máxima dos jogadores 5 a 25 pontos menor | sufixo |
| Waning Veil | A Senda fecha 15 a 40% mais cedo | sufixo |
| Gilded Trail | 30 a 100% de chance de um Goblin do Tesouro fugindo | bônus |
| Sealed Coffer | 40 a 100% de chance de um baú guardado | bônus |
| Echoing Spoils | 5 a 25% de chance de loot dobrado | bônus |

Os bônus não dificultam nada e aparecem em dourado. Eles só saem por sorteio ou pelo gold extra mais caro, nunca de graça.

## O mapa atual

A recomendação é trocar o mapa base inteiro e fazer um wipe no beta. Assim não há personagem, casa ou item preso a um lugar que deixou de existir.

- **Personagens e casas:** o beta começa do zero com a ferramenta de wipe que já existe (O438). As 1.057 casas e as 20 cidades atuais deixam de existir.
- **Configurações com posição:** cerca de 60 arquivos de configuração do servidor têm coordenadas do mapa atual. Os maiores são a decoração de Natal (cerca de 1.200 linhas), os avisos de hunt (230, gerados), os chefes e covis (50), a sala de teleporte (44) e a quest principal (37). Cada um é refeito para o mapa novo, e os gerados voltam a ser gerados.
- **Gerados a partir do mapa:** o bounty pool, o bestiário, os pontos do radar e os avisos de hunt são lidos do arquivo de spawns. O mapa novo precisa ter todos os monstros que esses sistemas usam, senão o pool encolhe.
- **Quest principal:** os 8 capítulos atuais (níveis 8 a 2000) viram os atos da campanha. Os capítulos depois do 6 passam a ser o endgame.
- **O que continua igual:** as 90 áreas planejadas, os anexos, as salas importadas, a Guerra dos Reinos e todas as instâncias. Elas ficam fora do mapa base, e só os portais até elas mudam.
- **Cópia do mapa atual:** fica guardada no branch windows-assets, como hoje. Uma parte boa dela pode voltar depois como região do endgame.

## Cronograma até o beta

O mapa fica pronto em 7 semanas se cada mundo levar cerca de 10 dias e as fases se sobrepuserem. A arte dos chefes de ato corre em paralelo desde a segunda semana.


1. **Gerador e instalação:** o gerador aprende atos, zonas em ordem, duas cidades por continente e chefes; o install\_all.py ganha o passo que instala o mundo gerado; checagem de coordenadas na CI.
2. **Cada mundo:** gerar as zonas, dar acabamento no editor, colocar os NPCs e a quest do ato, e passar nas auditorias de mapa, casas e alcance.
3. **Endgame e posições:** refazer as cerca de 60 configurações com coordenadas, gerar de novo o bounty pool e o bestiário, colocar o Guia das Sendas Errantes em Ostenvale.
4. **Bots e balanceamento:** a jornada dos bots do nível 1 ao 400 em cada classe, os minutos por zona contra a curva e os 10 testes de sistemas.

O beta abre na sexta, 29/01/2027, às 14h. O congelamento de features é em 08/01/2027 (BETA.md).

## Riscos e decisões

O maior risco é o prazo: 7 semanas para 21 zonas, 4 cidades e 7 chefes, além de refazer as configurações presas ao mapa atual.

### Riscos

| Risco | O que fazemos |
| --- | --- |
| Zonas geradas parecem genéricas | Cada zona ganha acabamento à mão no editor e uma ou duas peças únicas (marco, chefe, cena da história) |
| O pool de monstros encolhe com o mapa novo | Uma checagem compara o pool novo com o atual antes de trocar o mapa, e lista o que falta |
| Faltam monstros e chefes de ato | 7 chefes de ato com arte nova pelo método da CLAUDE.md, e monstros acima de 1500 no Inferno |
| A campanha fica curta ou longa demais | Os bots de jornada medem minutos por nível em cada zona, contra a curva do progression\_model.lua |
| Uma posição esquecida aponta para o mapa antigo | Uma checagem na CI falha se uma configuração citar uma coordenada fora do mapa novo e das grades de instância |
| Não dá tempo para tudo | O beta precisa da Terra completa e do Céu jogável. O Inferno pode entrar com menos acabamento, e o endgame continua pelas Sendas Errantes |

### Decisões para o dono

- [x] Trocar o mapa base inteiro e fazer wipe no beta (recomendado), ou manter o mapa atual como um continente a mais
- [x] A campanha termina por volta do nível 400 (recomendado), ou mais alto
- [x] Os atos são lineares, com o mundo seguinte travado até vencer o chefe (recomendado), ou abertos
- [x] Ostenvale é a cidade principal do endgame (recomendado), no lugar de Cinderhold
- [x] Os 8 capítulos da quest principal viram os atos, e o resto vai para o endgame (recomendado)
- [x] Personagens que já terminaram a campanha podem pular para o ato que quiserem num segundo personagem

Decidido em 11 de dezembro de 2026: todas as recomendações aprovadas pelo dono. A fase 1 começou.

**Conflito a confirmar:** a decisão de 11/12 trava o mundo seguinte até vencer o chefe.
O AGENTS.md de 16/12 pede regiões ligadas a pé, sem portões obrigatórios entre atos.
O texto mais novo é o do AGENTS.md. Confirme qual vale.

**No beta (AGENTS.md):** PvP por adesão, só o Rift Atlas a partir do nível 100.
Waystone Atlas e Ember Atlas ficam desligados.

