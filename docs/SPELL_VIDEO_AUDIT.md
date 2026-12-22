# Vídeo das novas magias com um inimigo

Auditoria estática dos 189 IDs do modo `new`. A coluna de distância indica casas no mesmo andar, inclusive nas cenas de suporte. A posição é inicial. Empurrões, puxões e avanços podem mudar a distância após o lançamento.

Nenhuma magia base exige dois inimigos para iniciar. Áreas, linhas e cones podem atingir só uma vítima. Isso limita a demonstração da cobertura. A tabela destaca perdas de mecânicas específicas e também condições independentes da contagem, como a ausência de aliados, mortes e corpos. Um traço indica que não encontrei uma dependência adicional. As auras de grupo e curas coletivas mostram apenas o próprio personagem e eventuais lobos elegíveis. Recarga e conclusão do lançamento não comprovam dano, cura, Forma, despertar ou imagem correta.

## Formas

A última coluna considera as duas opções de Forma I do roteiro e a Forma II escolhida explicitamente para o Beastmaster. CHAIN perde os saltos. PIERCE perde os acertos atrás do alvo. PULL não pode atrair outros inimigos atingidos. CASCADE precisa de morte e outra vítima. SPLIT concentra os acertos na vítima única e preserva o total, sem mostrar distribuição. Outras opções de Forma II do catálogo ficam fora desse roteiro.

## Palco descartável

O servidor usa um Rat de teste e conserva os lobos do Beastmaster. Antes da partida, o modo `new` remove os pontos nativos de monstros até 32 casas da entrada na caverna e dois andares acima e abaixo, só no XML descartável. Na [gravação do Templar](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51139016551), os ratos laterais de 4,6 e 24,8 s coincidem com os pontos de 20 s nas colunas −7, −6 e +5. A limpeza a cada 250 ms chegava depois do desenho.

Antes da gravação, o servidor leva o personagem para uma sala de 33×33 casas com apenas piso de mármore escuro. A construção exige espaço vazio no andar e nos dois andares acima e abaixo. Na [gravação anterior](https://github.com/lucas1089/cinders-of-chaos/actions/runs/51155302437), a criação do rato à vista enviava o efeito de teleporte a cada legenda. Agora ele nasce a 32 casas do centro e entra por movimento. As magias mantêm seus efeitos. A aura 423 ocupa 60 s, com pulsos a cada 2 s. O roteiro reserva 62,5 s após cada variante.

Nenhuma das magias 382 a 390 invoca criaturas, inclusive com as Formas e despertares do roteiro. A 382 usa esqueletos existentes e a 385 desenha uma linha. As invocações disponíveis ao Bone Lord ficam fora do filme. São Raise Dead (180), Raise Bone Warrior (192), Raise Bone Archer (40), Raise Bone Mage (176) e Bone Golem (186). Assim, um esqueleto até do próprio jogador invalida a cena de 382. Wild Bond (248) continua sendo a preparação legítima do Beastmaster.

O cliente de vídeo desenha apenas o mapa e a legenda. Isso preserva os efeitos no mapa e exclui os painéis, inclusive a mensagem de história enviada também por texto após 30 s de sessão. Antes de desenhar cada quadro, inclusive nas esperas e trocas, conta os monstros conhecidos na área do cliente. Exige um Rat vivo entre uma e três casas no mesmo andar e permite somente os lobos próprios do Beastmaster. Uma falha invalida o filme inteiro. A gravação termina antes da saída do cliente. A verificação usa o estado de desenho e não analisa os pixels do MP4. O cliente confere um único inimigo vivo antes de cada lançamento. As três cenas direcionais 257, 344 e 440 viram o personagem para ele. O modo `forms` conserva seu grupo original.

No processo de vídeo, `test_spelltour/spelltour.lua` usa `game_chaosweather/chaosweather.lua` e `chaosambient.lua` para desligar chuva, brasas, poeira e partículas. Em `game_visualfx/visualfx.lua`, a opção `atmosphere` em 1 desliga névoa, fachos, grão e partículas do bioma. A opção `screenGrade` em falso desliga vinheta e cor por região. A fila de `game_chaosnotify/notifications.lua` fica vazia e sem novos avisos. Luz das magias, efeitos de combate, áudio e legenda permanecem. Nenhuma preferência é gravada.

Fontes para revisão incluem `server/data/scripts/chaos/new_spells_*_config.lua`, `spell_shapes_core.lua`, `spell_forms_core.lua`, os lançamentos em `server/data/spells/chaos/`, `game_chaosspells/spelldata.lua` e `game_spellranks/forms_data.lua`.

## Conferência por magia

| ID | Nome | Classe | Casas | Limite da cena ou requisito | Formas |
|---:|---|---|---:|---|---|
| 256 | Chain Haul | Warrior | 3 | - | CHAIN |
| 257 | Shieldwall Charge | Warrior | 3 | - | PIERCE |
| 258 | Siege Ram | Warrior | 2 | - | - |
| 259 | Warbrand Cleave | Warrior | 2 | - | - |
| 260 | Fall of the Iron Keep | Warrior | 1 | - | - |
| 261 | Banner of the Iron Band | Warrior | 2 | - | - |
| 262 | Forge Rhythm | Warrior | 2 | - | - |
| 263 | Sunder Cry | Warrior | 2 | - | - |
| 264 | Field Dressing | Warrior | 2 | - | - |
| 265 | Anvil Toss | Juggernaut | 2 | - | CHAIN |
| 266 | Rampart Shove | Juggernaut | 2 | - | - |
| 267 | Quake Stride | Juggernaut | 1 | - | PULL |
| 268 | Colossus Rebound | Juggernaut | 2 | Só o primeiro impacto. Faltam até 3 saltos. | SPLIT |
| 269 | Unbreakable Siege | Juggernaut | 1 | - | - |
| 270 | Aura of the Wall | Juggernaut | 2 | - | - |
| 271 | Anvilheart | Juggernaut | 2 | - | - |
| 272 | Challenging Roar | Juggernaut | 2 | - | - |
| 273 | Steel Recovery | Juggernaut | 2 | - | - |
| 274 | Frenzied Whirl | Berserker | 1 | - | PULL |
| 275 | Blood Arc | Berserker | 2 | - | - |
| 276 | Ravager Leap | Berserker | 3 | - | PIERCE |
| 277 | Red Maelstrom | Berserker | 1 | - | PULL |
| 278 | Last Rampage | Berserker | 1 | - | - |
| 279 | War Drums | Berserker | 2 | - | - |
| 280 | Blood Oath | Berserker | 2 | - | - |
| 281 | Terrifying Howl | Berserker | 2 | - | - |
| 282 | Bloodfeast | Berserker | 2 | - | - |
| 283 | Split Arrow | Ranger | 2 | Os dois fragmentos passam atrás da vítima sem outro inimigo para atingir. | CHAIN |
| 284 | Dawn Ricochet | Ranger | 2 | Só o primeiro impacto. Faltam até 2 saltos. | SPLIT |
| 285 | Sunflare Trap | Ranger | 2 | - | PULL |
| 286 | Lance of Morning | Ranger | 2 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 287 | Dawnfall Barrage | Ranger | 2 | As 12 quedas aleatórias podem errar o único inimigo. A conjuração continua válida. | PULL |
| 288 | Hunter's Vigil | Ranger | 2 | - | - |
| 289 | Quiver of Dawn | Ranger | 2 | - | - |
| 290 | Pinning Shot | Ranger | 2 | - | - |
| 291 | Sunlit Salve | Ranger | 2 | - | - |
| 292 | Bolt Through | Deadeye | 2 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 293 | Mark Detonation | Deadeye | 2 | Cada tomada começa sem marcas anteriores. Não há bônus de detonação. | CHAIN |
| 294 | Heartseeker | Deadeye | 2 | O bônus exige vida cheia. Um ataque automático pode removê-lo. | PULL |
| 295 | Crossfire | Deadeye | 2 | - | - |
| 296 | Execution Bolt | Deadeye | 2 | Sem bônus de execução abaixo de 30% no alvo saudável. | - |
| 297 | Sight of the Hunt | Deadeye | 2 | - | - |
| 298 | Dead Calm | Deadeye | 2 | - | - |
| 299 | Expose Weakness | Deadeye | 2 | - | - |
| 300 | Field Tourniquet | Deadeye | 2 | - | - |
| 301 | Wolf Lunge | Beastmaster | 3 | Requer lobos vivos. O vídeo mantém Wild Bond e verifica o companheiro. | PULL, CASCADE |
| 302 | Thorned Net | Beastmaster | 2 | - | PULL |
| 303 | Alpha's Call | Beastmaster | 3 | Requer lobos vivos. O cone de cada lobo pode atingir o mesmo alvo. | - |
| 304 | Hawk Dive | Beastmaster | 2 | Só o primeiro impacto. Faltam até 3 saltos. | SPLIT |
| 305 | Wild Hunt | Beastmaster | 2 | - | - |
| 306 | Pack Bond | Beastmaster | 2 | - | - |
| 307 | Feral Fury | Beastmaster | 2 | - | - |
| 308 | Hunter's Scent | Beastmaster | 2 | - | - |
| 309 | Den Rest | Beastmaster | 2 | - | - |
| 310 | Ember Darts | Mystic | 2 | Só o primeiro impacto. Faltam até 2 saltos. | SPLIT |
| 311 | Frost Lattice | Mystic | 2 | - | - |
| 312 | Static Orb | Mystic | 2 | - | PIERCE, SPLIT |
| 313 | Weave Rupture | Mystic | 2 | - | PULL |
| 314 | Four Winds of the Weave | Mystic | 2 | - | - |
| 315 | Arcane Resonance | Mystic | 2 | - | - |
| 316 | Arcane Surge | Mystic | 2 | - | - |
| 317 | Elemental Unravel | Mystic | 2 | - | - |
| 318 | Weave Mend | Mystic | 2 | - | - |
| 319 | Magma Spout | Elementalist | 2 | - | PULL |
| 320 | Hailstorm Spiral | Elementalist | 2 | - | PULL |
| 321 | Thunder Cage | Elementalist | 2 | - | PULL |
| 322 | Elemental Convergence | Elementalist | 2 | - | PULL |
| 323 | Cataclysm Rain | Elementalist | 2 | - | - |
| 324 | Elemental Attunement | Elementalist | 2 | - | - |
| 325 | Overflow | Elementalist | 2 | O bônus de 12% só vale após a primeira vítima distinta. O buff aparece sem amplificar o dano. | - |
| 326 | Brittle Frost | Elementalist | 2 | - | - |
| 327 | Cinder Cocoon | Elementalist | 2 | - | - |
| 328 | Mirror Needle | Illusionist | 2 | A cópia de 50% procura outro monstro a até três casas. | CHAIN |
| 329 | Phantasm Swirl | Illusionist | 2 | - | PULL |
| 330 | False Floor | Illusionist | 2 | - | PULL |
| 331 | Kaleidoscope Ray | Illusionist | 2 | - | PIERCE, SPLIT |
| 332 | Hall of Endless Reflections | Illusionist | 2 | - | - |
| 333 | Lucid Haven | Illusionist | 2 | - | - |
| 334 | Muse's Grace | Illusionist | 2 | - | - |
| 335 | Mind Fog | Illusionist | 2 | - | - |
| 336 | Prismatic Renewal | Illusionist | 2 | Só o próprio personagem participa da seleção dos três feridos. | - |
| 337 | Venom Dart | Thief | 2 | - | CHAIN |
| 338 | Backstab Rush | Thief | 2 | - | PIERCE |
| 339 | Caltrop Scatter | Thief | 2 | - | PULL |
| 340 | Shadow Cut Cross | Thief | 2 | - | - |
| 341 | Thousand Cuts | Thief | 2 | Só o primeiro impacto. Faltam até 5 saltos. | - |
| 342 | Cloak of the Guild | Thief | 2 | - | - |
| 343 | Quickhand | Thief | 2 | - | - |
| 344 | Blinding Powder | Thief | 2 | - | - |
| 345 | Bandit's Tonic | Thief | 2 | - | - |
| 346 | Kunai Fan | Ninja | 2 | - | - |
| 347 | Shadow Clone Strike | Ninja | 2 | - | CHAIN |
| 348 | Smoke Serpent | Ninja | 2 | - | PIERCE, SPLIT |
| 349 | Moonless Drop | Ninja | 2 | - | PULL |
| 350 | Hundred Shadows | Ninja | 2 | - | - |
| 351 | Silent Step | Ninja | 2 | - | - |
| 352 | Killing Intent | Ninja | 2 | - | - |
| 353 | Shadow Bind | Ninja | 2 | - | - |
| 354 | Shadow Recovery | Ninja | 2 | - | - |
| 355 | Rising Draw | Samurai | 2 | - | CHAIN |
| 356 | Crescent Moon Wave | Samurai | 2 | - | - |
| 357 | Wind Path Blade | Samurai | 2 | - | PIERCE |
| 358 | Falling Petal Counter | Samurai | 1 | Sem sofrer um golpe durante a guarda, mostra um corte em vez de dois. | PULL |
| 359 | Final Bow | Samurai | 2 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | - |
| 360 | Code of the Blade | Samurai | 2 | - | - |
| 361 | Unwavering Focus | Samurai | 2 | - | - |
| 362 | Challenge of Honor | Samurai | 2 | - | - |
| 363 | Breath of Steel | Samurai | 2 | - | - |
| 364 | Grave Hand | Necromancer | 2 | - | PULL |
| 365 | Bone Chain | Necromancer | 2 | Só o primeiro impacto. Faltam até 2 saltos. | SPLIT |
| 366 | Plague Pit | Necromancer | 2 | - | PULL |
| 367 | Soul Lance | Necromancer | 2 | - | PIERCE, SPLIT |
| 368 | Requiem of the Hollow | Necromancer | 2 | Sem corpos, perde 8% por corpo, até cinco. | - |
| 369 | Graveyard Chill | Necromancer | 2 | Sem lacaios para receber o bônus de dano. | - |
| 370 | Dark Pact | Necromancer | 2 | - | - |
| 371 | Enfeeble | Necromancer | 2 | - | - |
| 372 | Corpse Feast | Necromancer | 2 | Sem corpo, cura 6% em vez de 12% da vida máxima, além dos termos de nível e magia. | - |
| 373 | Frost Wraith Bolt | Lich | 2 | - | CHAIN |
| 374 | Soul Tether | Lich | 2 | Só o primeiro impacto. Faltam até 2 saltos. | SPLIT |
| 375 | Withering Field | Lich | 2 | - | PULL |
| 376 | Phylactery Burst | Lich | 2 | - | PULL |
| 377 | Eternal Winter of the Grave | Lich | 2 | - | - |
| 378 | Necrotic Presence | Lich | 2 | - | - |
| 379 | Soul Harvest | Lich | 2 | Sem mortes, não acumula bônus de dano. | - |
| 380 | Curse of Frailty | Lich | 2 | - | - |
| 381 | Grave Restoration | Lich | 2 | Sem sombra para receber a cura adicional. | - |
| 382 | Skeletal Volley | Bone Lord | 2 | Sem esqueletos lançando ossos. O golpe da magia permanece. | CHAIN |
| 383 | Ossuary Wall | Bone Lord | 2 | - | PIERCE, SPLIT |
| 384 | Marrow Quake | Bone Lord | 2 | Sem golem, a área parte do personagem. | PULL |
| 385 | Legion March | Bone Lord | 2 | - | PIERCE |
| 386 | Throne of Bones | Bone Lord | 2 | - | - |
| 387 | Marrow Ward | Bone Lord | 2 | - | - |
| 388 | Calcify | Bone Lord | 2 | Sem lacaios, o bônus de vida e proteção fica sem beneficiário. | - |
| 389 | Bone Cage | Bone Lord | 2 | - | - |
| 390 | Bone Mending | Bone Lord | 2 | Sem lacaios para a cura adicional. | - |
| 391 | Ember Palm Strike | Monk | 1 | - | CHAIN |
| 392 | Rising Dragon Kick | Monk | 1 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 393 | Mist Ring | Monk | 2 | O alvo fixo só recebe um dos três anéis. A expansão continua visível. | PULL |
| 394 | Seven Point Strike | Monk | 1 | Exige chi. O servidor de vídeo fornece cinco antes de cada tomada. | CHAIN |
| 395 | Ascending Ash Lotus | Monk | 2 | - | - |
| 396 | Still Mind | Monk | 2 | - | - |
| 397 | Inner Fire | Monk | 2 | - | - |
| 398 | Nerve Strike | Monk | 2 | - | - |
| 399 | Breath of the Mountain | Monk | 2 | - | - |
| 400 | Shadow Jab | Shadowfist | 1 | - | CHAIN |
| 401 | Vanishing Kick | Shadowfist | 1 | Sem segunda vítima atrás do alvo para o chute. | PIERCE |
| 402 | Dark Meridian | Shadowfist | 2 | - | PULL |
| 403 | Eclipse Fists | Shadowfist | 2 | - | - |
| 404 | Void Palm | Shadowfist | 1 | A atração exclui a vítima central e procura outros monstros a duas casas. | - |
| 405 | Shade Discipline | Shadowfist | 2 | - | - |
| 406 | Hollow Momentum | Shadowfist | 2 | - | - |
| 407 | Pressure Lock | Shadowfist | 2 | - | - |
| 408 | Shadow Breath | Shadowfist | 2 | - | - |
| 409 | Tempered Palm | Iron Sage | 1 | - | CHAIN |
| 410 | Chi Wave | Iron Sage | 2 | Sem aliados no cone para a cura. | - |
| 411 | Mountain Stomp | Iron Sage | 2 | - | PULL |
| 412 | Five Element Chain | Iron Sage | 2 | Só o primeiro impacto. Faltam até 4 saltos. Só aparece o elo físico. | SPLIT |
| 413 | Gate of the Iron Heaven | Iron Sage | 2 | - | - |
| 414 | Mantra of Flowing Chi | Iron Sage | 2 | - | - |
| 415 | Iron Body | Iron Sage | 2 | - | - |
| 416 | Sealing Palm | Iron Sage | 2 | - | - |
| 417 | Harmony of Breath | Iron Sage | 2 | - | - |
| 418 | Gleaming Strike | Templar | 2 | - | CHAIN |
| 419 | Censer Flare | Templar | 1 | - | PULL |
| 420 | Hallowed Spear | Templar | 3 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 421 | Dawn Seal | Templar | 3 | - | PULL |
| 422 | Ember Dawn Judgment | Templar | 3 | - | - |
| 423 | Aura of Kindled Faith | Templar | 2 | - | - |
| 424 | Oath of the Pyre | Templar | 2 | - | - |
| 425 | Brand of Penance | Templar | 2 | - | - |
| 426 | Prayer of Dawn | Templar | 2 | - | - |
| 427 | Purging Brand | Inquisitor | 2 | Sem morte, o dano periódico não migra para outro inimigo. | CHAIN |
| 428 | Wheel of Judgement | Inquisitor | 2 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 429 | Pillars of Wrath | Inquisitor | 2 | - | - |
| 430 | Inquest Fire | Inquisitor | 2 | - | - |
| 431 | Last Rite | Inquisitor | 2 | Sem bônus de execução abaixo de 25% no alvo saudável. | - |
| 432 | Aura of Fervor | Inquisitor | 2 | - | - |
| 433 | Righteous Fury | Inquisitor | 2 | - | - |
| 434 | Heretic's Doubt | Inquisitor | 2 | - | - |
| 435 | Purifying Light | Inquisitor | 2 | - | - |
| 436 | Aegis Slam | Sentinel | 1 | - | CHAIN |
| 437 | Bastion Ring | Sentinel | 2 | - | PULL |
| 438 | Guardian's Lance | Sentinel | 2 | Sem vítima atrás do primeiro alvo para demonstrar perfuração. | PIERCE, SPLIT |
| 439 | Sanctuary Quake | Sentinel | 2 | - | PULL |
| 440 | Wall of Dawn | Sentinel | 1 | - | - |
| 441 | Aura of the Unbroken | Sentinel | 2 | - | - |
| 442 | Sentinel's Oath | Sentinel | 2 | - | - |
| 443 | Judgment Chains | Sentinel | 2 | - | - |
| 444 | Guardian's Embrace | Sentinel | 2 | - | - |
