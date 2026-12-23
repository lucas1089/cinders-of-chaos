# Levantamento das hunts do mapa antigo (O1051)

Data: 2026-12-17. Pedido do dono: usar as hunts do mapa antigo no pós-campanha.

## 1. O mapa antigo foi destruído?

Não. Nada foi apagado.

- O mapa base continua no branch privado `windows-assets`, pasta `world/`.
- Ele ainda é o mundo padrão do CI (`UL_WORLD=base`).
- O beta usa o mundo da campanha (O985). O mapa antigo só saiu do beta.
- Os planos do planejador de áreas estão todos no repositório.

## 2. O que existe

### 2.1 Hunts planejadas (planejador de áreas)

90 planos em `server/tools/areaplan/plans/`. São nossos, portáteis.
Cada um compila em qualquer mundo pelo `world_gen.py` ou pelo editor.
Tamanho típico: 160 a 280 tiles de lado. Alguns têm 2 andares.

| Faixa de nível | Planos |
|---|---|
| abaixo de 370 | 15 |
| 370 a 1000 | 45 |
| 1000 a 1500 | 14 |
| 1500 a 2000 | 10 |
| 2000 a 2500 | 6 |

Os 75 planos de 370 a 2500 cobrem a faixa sem buraco.
Biomas: cripta, catacumba, caverna, lava, gelo, pântano, floresta, abismo, deserto, salão, cofre, santuário.

### 2.2 Hunts do mapa base

`server/tools/hall_hunts.csv`: 55 linhas do salão de teleportes.
37 são hunts, faixa de nível 5 a 305.
Elas caem dentro da faixa da campanha (1 a 400).
Para usar, é preciso cortar do mapa base com `area_import.py`.
O mapa fonte está só no `windows-assets`.

### 2.3 Mapas de waystone

12 mapas em `waystone_tiers_config.lua` (`layouts`), dois por tier I a VI.
São áreas do mapa base, marcadas `world-places: old-map-only`.
No mundo da campanha eles não existem. O beta usa só o Atlas de Fendas (O984).

### 2.4 Rifts

As rifts são geradas. Não precisam de mapa. Funcionam em qualquer mundo.

## 3. O que falta no mundo da campanha

- A campanha vai até o nível 400 (ato 6: 365 a 400).
- De 400 a 2500 não há hunt de mapa no mundo da campanha.
- As Sendas Errantes (O964) pedem hunts de 400+. No mundo da campanha quase não acham nenhuma.
- A tabela NEEDS de `world_places.py` lista 21 lugares sem sala. Entre eles:
  - os 12 mapas de waystone e suas chegadas;
  - covis de boss;
  - pontos de coleta;
  - invasões;
  - hunts da guildhall (650 a 900);
  - rumores e contos.

## 4. Recomendação

1. **Região pós-campanha.** Compilar os 75 planos de 370 a 2500 no mundo da campanha.
   - Uma região nova, por continente ou por bioma.
   - Acesso pelos waypoints, como as zonas da campanha.
   - O `world_gen.py` já compila planos do planejador. É o caminho mais curto.
   - Isso também alimenta as Sendas Errantes, as hunts da guildhall e os contos.
2. **Waystones.** Trocar os 12 mapas do mapa base por planos.
   - Dois planos por tier, faixa e bioma parecidos.
   - Remove o `old-map-only` das waystones.
3. **Hunts do mapa base (5 a 305).** Valor menor: a campanha já cobre a faixa.
   - Uso possível: hunts laterais ou tiers baixos de waystone.
   - Corte com `area_import.py` a partir do `windows-assets`.
4. **Rifts.** Nada a fazer.

## 5. O que já foi feito

- Capítulo I dos Confins: níveis 400 a 700, 8 caçadas (O1052).
- Capítulos II a V dos Confins: níveis 700 a 2500, 26 caçadas (O1083).
- Cada caçada usa o bioma, a faixa e os monstros de um plano antigo (campo `from`), com um desenho novo.
- Os planos que sobraram continuam disponíveis para caçadas extras.
- Faltam os itens 2 e 3 da recomendação.
