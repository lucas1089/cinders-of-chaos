# Masmorras, a Torre e o Descent

Conteúdo em instância para jogar sozinho ou em grupo.

## Masmorras

- Há {{dungeon.count}} [masmorras](wiki:dungeon:about) com {{dungeon.difficulties}} dificuldades cada.
- Pise na entrada ou abra Adventure > Dungeons, escolha a dificuldade e entre na fila. O grupo entra junto.
- Mate a maior parte dos monstros (85%) para liberar o chefe e depois mate o chefe. Cada dificuldade vencida abre a próxima.
- Dificuldades maiores dão mais experiência, ouro e loot.
- Desafios de velocidade e sem mortes dão pontos e entram nos rankings.
- Toda corrida de masmorra dura no máximo 15 minutos e tem pelo menos 100 monstros em grupos: puxe um grupo e mate todos juntos.
- As masmorras geradas são corridas solo. Três são para subir de nível: [The Dim Cellars](wiki:dungeon:11) a partir do nível 50, [The Sporebound Cloister](wiki:dungeon:12) (100) e [The Unlit Priory](wiki:dungeon:13) (300). O fim de jogo tem [The Hollow Vault](wiki:dungeon:5) a partir do nível 800, depois as quatro masmorras profundas, [The Marrow Crypts](wiki:dungeon:6) (1000), [The Iron Crucible](wiki:dungeon:7) (1300), [The Fallen Sanctum](wiki:dungeon:8) (1600) e [The Pyre Throne](wiki:dungeon:9) (2000). Cada uma é uma corrida curta de uns 10-15 minutos com grupos de monstros; a sala do chefe abre quando 85% deles estão mortos e o mecanismo da masmorra está concluído. Cada chefe tem suas [mecânicas](wiki:boss:mechanics), e as masmorras de subir de nível e as profundas dão um baú do chefe: ouro, equipamento do chefe com raridade e nível de item maiores a cada dificuldade, e orbes.
- O baú do chefe das masmorras de subir de nível tem limite: nível 150 em The Dim Cellars, 250 em The Sporebound Cloister e 500 em The Unlit Priory. Vale o nível com que você entra. Acima do limite você ainda pode concluir a corrida, mas o baú não abre. A janela da masmorra mostra o limite.

### O mecanismo antes do chefe

Cada masmorra gerada pede uma tarefa própria no caminho até o chefe. O painel de objetivos mostra o andamento.

- **The Dim Cellars:** acenda três braseiros frios. Cada um chama monstros.
- **The Sporebound Cloister:** quebre três totens que curam os monstros por perto.
- **The Unlit Priory:** leve a chama da fonte até três lareiras. Ela se apaga depois de 60 segundos, e você pode pegá-la de novo.
- **The Hollow Vault:** puxe três alavancas coloridas na ordem dita na entrada. A errada machuca e reinicia todas.
- **The Marrow Crypts:** fique junto de cada um dos três selos de osso até ele quebrar, 18 segundos no total. Vêm duas ondas de monstros.
- **The Iron Crucible:** feche três válvulas em salas onde o chão queima. Saia do chão marcado.
- **The Fallen Sanctum:** ache e mate dois Keybearers, líderes de grupo mais fortes que levam as metades da chave.
- **The Pyre Throne:** opcional. Cada um dos três altares que você quebra antes de o chefe acordar tira um décimo da vida dele.

Nenhuma corrida trava: com 85% dos monstros mortos, 120 segundos sem avanço no mecanismo fazem o portão ceder sozinho. Mais mortes e erros não reiniciam a espera. O Weekly Challenge não tem mecanismo.

## A Infinity Tower

A [Infinity Tower](wiki:dungeon:tower) é uma subida de andar em andar, com ondas e andares de chefe. Cada andar vale {{tower.pointsPerFloor}} pontos. As temporadas da torre duram {{tower.seasonDays}} dias, com marcos de recompensa e baús para os três primeiros.

## The Ember Descent

::: if descent.on
[{{descent.name}}](wiki:dungeon:descent) é uma corrida roguelike: salas geradas, uma escolha de bênção depois de cada sala e um chefe no fim. Para 1 a {{descent.maxPlayers}} jogadores a partir do nível {{descent.minLevel}}. Há uma corrida grátis por dia e uma corrida semanal com ranking próprio.
::: end
