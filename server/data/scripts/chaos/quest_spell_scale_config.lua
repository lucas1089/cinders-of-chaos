-- quest_spell_scale_config.lua: the class factor of the line spell quest spells (server/README.md "Line spell quests",
-- server/data/spells/README.md "Line spell quests, level 1200 ultimates"). A quest spell is shared by the base class and both
-- ascensions, whose best sets differ, so one coefficient adds 3% to one class and 12% to the next. Each class has its own factor,
-- applied to the hit by the attack kit (data/spells/chaos/_attackkit.lua A.classFactor): Q1 (level 500) fitted so it adds about 4.5% to
-- the class's baseline best set at levels 500 to 800, Q3 (level 1200) so the ultimate adds about 9% on top. The spell factor
-- of spell_factor_config.lua is NOT touched: a character without the quests keeps the damage it always had.
-- Measured and checked by server/tools/rotation_sim.py --quest / --check. A class or spell not listed has factor 1.
-- A factor is a number, or a curve {{level, factor}, ...} (flat below the first point, linear between points, the last point's
-- value above it) for a class whose best set drifts away from the spell as the level grows: the Necromancer and the Bone Lord
-- (Soulflay Wave finds a slot at 500 and none from 880-900 on with one number: the Bone Lord's best set changes there) and the
-- Beastmaster (Moonshard Rain gained 3% at 500 and 10% at 1200). Class identity pass (2026-10-28): every class now gets about
-- 4.5% from Q1 at every level from 500 to 1200 (1.5-9% is checked) and 12-15% from both quests at 1200.
-- O474 (2026-11-10): the damage over time rule (side dots 0.30 x the hit, Blightbrand x1.25, Martyr's Pyre x1.1, Soul Rot x1.5) moved the
-- best sets of four classes and took the gain of their quest spells out of bounds; refitted with rotation_sim.py --check (the old
-- value in brackets): Elementalist Prismatic Rupture 1.25 (1.06), Eclipse of Ruin 1.60 (1.29); Lich Funeral of Kings 1.20 (1.01);
-- Templar Pyre of Absolution 0.90 (0.85), Hammer of Ember Dawn 1.00 (0.97); Sentinel Pyre of Absolution a curve (0.78: its
-- gain fell from 4.7% at 500 to 0.1% at 1200 with one number), Hammer of Ember Dawn 0.95 (0.84).
-- O1123: the Bone Lord's Gravewail got a factor (spell_factor_config.lua), so Soulflay Wave was refitted for that class at 500-800
-- (0.18 / 0.23 / 1.21 before: it found no slot any more).
-- O982: the gain is measured on the kit before the new spell blocks (rotation_sim.py quest_gain), so the new spells move no
-- factor here (the Thief and Templar lots' refits against the new kit were taken back).
-- Plain table, Lua 5.1 / LuaJIT and Lua 5.3 compatible.
ChaosQuestSpellScale = {
	["Keepfall"] = {["Warrior"] = 0.95, ["Juggernaut"] = 0.89, ["Berserker"] = {{500, 1.04}, {600, 1.05}, {800, 1.07}, {1000, 1.08}, {1200, 1.03}}},
	["Judgment of Iron"] = {["Warrior"] = 0.86, ["Juggernaut"] = 0.84, ["Berserker"] = 0.85},
	["Moonshard Rain"] = {["Ranger"] = {{500, 0.93}, {600, 0.93}, {800, 0.91}, {1000, 0.91}, {1200, 0.82}}, ["Deadeye"] = {{500, 1.89}, {600, 1.88}, {800, 1.86}, {1000, 1.88}, {1200, 1.71}}, ["Beastmaster"] = {{500, 0.70}, {800, 0.61}, {1000, 0.57}, {1200, 0.54}}},
	["Dawnbreaker Shot"] = {["Ranger"] = 1.14, ["Deadeye"] = 1.66, ["Beastmaster"] = 0.43},
	["Prismatic Rupture"] = {["Mystic"] = {{500, 1.11}, {600, 1.13}, {800, 0.91}, {1000, 0.93}, {1200, 0.96}}, ["Elementalist"] = {{500, 1.50}, {600, 1.51}, {800, 1.53}, {1000, 1.55}, {1200, 1.59}}, ["Illusionist"] = 1.18},
	["Eclipse of Ruin"] = {["Mystic"] = 0.78, ["Elementalist"] = 1.40, ["Illusionist"] = 0.87},
	["Eclipse Edge"] = {["Thief"] = {{500, 1.46}, {600, 1.47}, {800, 1.50}, {1000, 1.52}, {1200, 1.56}}, ["Ninja"] = {{500, 0.80}, {600, 0.81}, {800, 0.83}, {1000, 0.84}, {1200, 0.87}}, ["Samurai"] = {{500, 1.19}, {600, 1.20}, {800, 1.22}, {1000, 1.24}, {1200, 1.27}}},
	["Death Between Heartbeats"] = {["Thief"] = 1.19, ["Ninja"] = 1.08, ["Samurai"] = 1.27},
	["Soulflay Wave"] = {["Necromancer"] = {{500, 0.29}, {800, 0.44}, {1000, 0.53}, {1200, 0.65}}, ["Lich"] = {{500, 0.95}, {600, 0.96}, {800, 0.99}, {1000, 1.50}, {1200, 1.56}}, ["Bone Lord"] = {{500, 0.84}, {600, 0.90}, {800, 1.23}, {1000, 1.31}, {1200, 1.41}}},
	["Funeral of Kings"] = {["Necromancer"] = 0.88, ["Lich"] = 1.20, ["Bone Lord"] = 1.03},
	["Thousand-Echo Palm"] = {["Monk"] = {{500, 0.92}, {600, 0.93}, {800, 0.96}, {1000, 0.99}, {1200, 1.01}}, ["Shadowfist"] = 0.25, ["Iron Sage"] = 1.01},
	["Heaven's Ninth Gate"] = {["Monk"] = 0.95, ["Shadowfist"] = 0.81, ["Iron Sage"] = 0.82},
	["Pyre of Absolution"] = {["Templar"] = 0.90, ["Inquisitor"] = {{500, 0.26}, {600, 0.26}, {800, 0.26}, {1000, 0.25}, {1200, 0.26}}, ["Sentinel"] = {{500, 0.78}, {800, 0.78}, {1000, 0.84}, {1200, 0.87}}},
	["Hammer of Ember Dawn"] = {["Templar"] = 1.00, ["Inquisitor"] = 0.71, ["Sentinel"] = 0.95},
}

return ChaosQuestSpellScale
