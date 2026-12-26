-- Cutscenes (client game_cutscenes; server/README.md "Cutscenes (O1061)"). Numbers and scenes; the rules are in cutscene_core.lua.
-- A scene is a timeline of steps played by the client round the spot the player stands on (dx, dy are tiles from it,
-- inside the part of the map the client already holds). The player cannot walk and takes no damage while it plays.
-- Step kinds (t = ms from the start, ms = how long the step lasts):
--   bars {on}                    the black bars at the top and the bottom
--   fade {to, ms}                the screen to black (to 1) or back (to 0)
--   text {text, pt, ms}          a caption at the bottom (English and pt-BR)
--   camera {dx, dy, ms}          the camera glides to the tile
--   follow {}                    the camera back on the player
--   actor {id, look, dx, dy, dir} a figure of the scene appears (look = outfit; dir 0 north 1 east 2 south 3 west)
--   move {id, dx, dy, ms}        the figure walks to the tile
--   face {id, dir}               the figure turns
--   say {id, text, pt}           the figure speaks (a text over its head)
--   effect {fx, dx, dy}          a magic effect on the tile (client effect id)
--   clear {id}                   the figure goes (no id: every figure)
--   shake {ms, px}               the screen shakes
-- When a scene plays by itself (O1151, cutscene_when.lua): when = {on = MOMENT, of = VALUE}, only with once = true.
--   login                        the first login of a new character
--   level  of = 100              the character reaches the level
--   zone   of = "brenmoor_em_chamas"  the character finds the zone (its waypoint opens)
--   act    of = "prologo"        the character ends the act
--   boss   of = "Name"           the act boss dies and the character has the credit
-- index: the bit that says a character saw the scene. A scene that goes away leaves its number behind: a new one takes
-- nextIndex, which only grows.
return {
	enabled = true,
	opcode = 133,
	storage = 7103410, -- +0 the scenes seen (a bit per scene index 0-29), +1 os.time of the last scene; +2..9 free
	maxScenes = 30,
	nextIndex = 2,
	maxLengthMs = 60000,
	maxSteps = 80,
	maxOffset = {x = 7, y = 5}, -- the client holds 8 x 6 tiles round the player
	graceMs = 3000,             -- the server ends a scene this long after its last step, whatever the client says
	skipAfterMs = 1500,         -- a skip before this is ignored (a key held from the game)
	whenWaitMs = 3000,          -- a scene of a moment starts this long after it, and tries again this often in a fight
	whenForMs = 180000,         -- and is given up after this long
	scenes = {
		{
			id = "ember_omen", index = 0, skip = true, once = false,
			name = "The Ember Omen",
			steps = {
				{t = 0, k = "bars", on = true},
				{t = 0, k = "fade", to = 1, ms = 1},
				{t = 200, k = "fade", to = 0, ms = 900},
				{t = 600, k = "text", ms = 3200, text = "The embers stir. Something answers from the dark.",
					pt = "As brasas se agitam. Algo responde da escuridão."},
				{t = 1200, k = "camera", dx = 4, dy = -1, ms = 1400},
				{t = 2700, k = "effect", fx = 11, dx = 4, dy = -1},
				{t = 3000, k = "actor", id = "seer", look = {type = 130, head = 95, body = 94, legs = 114, feet = 114}, dx = 4,
					dy = -1, dir = 3},
				{t = 3600, k = "say", id = "seer", text = "You carry the last spark. Do not let it die.",
					pt = "Você carrega a última fagulha. Não a deixe morrer."},
				{t = 4400, k = "effect", fx = 7, dx = 5, dy = -2},
				{t = 4600, k = "effect", fx = 7, dx = 3, dy = 0},
				{t = 4700, k = "shake", ms = 500, px = 3},
				{t = 5200, k = "move", id = "seer", dx = 2, dy = -1, ms = 1200},
				{t = 6600, k = "face", id = "seer", dir = 2},
				{t = 6800, k = "say", id = "seer", text = "Find me where the ash falls upward.",
					pt = "Me encontre onde a cinza cai para cima."},
				{t = 8600, k = "effect", fx = 11, dx = 2, dy = -1},
				{t = 8700, k = "clear", id = "seer"},
				{t = 9200, k = "follow"},
				{t = 10200, k = "fade", to = 1, ms = 500},
				{t = 10800, k = "bars", on = false},
				{t = 10800, k = "fade", to = 0, ms = 500}
			}
		},
		{
			id = "rift_tremor", index = 1, skip = true, once = false,
			name = "The Rift Tremor",
			steps = {
				{t = 0, k = "bars", on = true},
				{t = 300, k = "shake", ms = 900, px = 4},
				{t = 300, k = "effect", fx = 18, dx = 0, dy = -3},
				{t = 500, k = "text", ms = 2600, text = "The ground splits. A rift tears open.",
					pt = "O chão se parte. Um rasgo se abre no mundo."},
				{t = 900, k = "camera", dx = 0, dy = -3, ms = 900},
				{t = 1900, k = "effect", fx = 18, dx = -1, dy = -3},
				{t = 2100, k = "effect", fx = 18, dx = 1, dy = -3},
				{t = 2400, k = "actor", id = "brute", look = {type = 35}, dx = 0, dy = -4, dir = 2},
				{t = 2800, k = "say", id = "brute", text = "Kneel.", pt = "Ajoelhe-se."},
				{t = 3800, k = "effect", fx = 50, dx = 0, dy = -4},
				{t = 3900, k = "clear"},
				{t = 4300, k = "follow"},
				{t = 5100, k = "bars", on = false}
			}
		}
	}
}
