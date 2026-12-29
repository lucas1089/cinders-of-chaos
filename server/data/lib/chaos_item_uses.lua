-- What a plain item is for, in one or two sentences (O1242, owner 2026-12-28: "quando a gente dá um hover num item na loja,
-- mostre a descrição do item"). The item types of the base have no description for runes, the first potions, food, tools,
-- light and decoration, so their tooltip was a name and a weight. item_tooltip_core.lua T.build shows U.textOf(id) when the
-- type has no text of its own: in the inventory and in an NPC's shop.
--   A text says what the server's scripts do. An item whose use is not known has no row here: no text is better than a guess.
--   Every text has its pt-BR entry in data/scripts/chaos/i18n_strings.lua (tests/item_uses_test.lua). A number in a text
--   is translated through its "%d" form (itemdesc_i18n_core.lua).
-- Must parse in Lua 5.3 and LuaJIT; no engine calls at load time.

local U = {text = {}, magic = {}}

local function same(ids, text)
	for _, id in ipairs(ids) do
		U.text[id] = text
	end
end

-- ---------------------------------------------------------------- runes
-- id -> the magic level the rune asks (base spells.xml `maglv`; every rune is level 1, add_vocations.py)
U.magic = {
	[2261] = 3, [2262] = 10, [2265] = 1, [2268] = 15, [2269] = 8, [2271] = 4, [2273] = 4, [2274] = 4, [2277] = 3, [2278] = 18,
	[2279] = 9, [2286] = 4, [2288] = 4, [2289] = 5, [2290] = 5, [2291] = 4, [2292] = 3, [2293] = 9, [2295] = 4, [2301] = 1,
	[2302] = 4, [2303] = 6, [2304] = 4, [2305] = 5, [2308] = 7, [2310] = 4, [2311] = 3, [2313] = 6, [2315] = 4, [2316] = 4,
}
local GROWS = " It grows with your level and magic level."
local SOME = " Only some classes can use it."
local function area(element) return "Deals " .. element .. " damage in a large area." .. GROWS end
local function hit(element) return "Deals " .. element .. " damage to one target." .. GROWS end
same({2274}, area("ice"))
same({2304}, area("fire"))
same({2288}, area("earth"))
same({2315}, area("energy"))
same({23722}, "Deals earth damage in a small area." .. GROWS)
same({2313}, "Deals physical damage in a small area." .. GROWS)
same({2302}, hit("fire"))
same({2287, 2311, 19392, 23723}, hit("energy"))
same({2271}, hit("ice"))
same({2292}, hit("earth"))
same({2268}, hit("death"))
same({2295}, hit("holy") .. SOME)
same({2308}, "Sets one target on fire: it burns over time.")
same({2277}, "Leaves a field of energy on one square. It hurts whoever steps on it.")
same({2301}, "Leaves a field of fire on one square. It hurts whoever steps on it.")
same({2285}, "Leaves a field of poison on one square. It hurts whoever steps on it.")
same({2262}, "Covers nine squares with fields of energy. They hurt whoever steps on them.")
same({2305}, "Covers nine squares with fields of fire. They hurt whoever steps on them.")
same({2286}, "Covers nine squares with fields of poison. They hurt whoever steps on them.")
same({2279}, "Raises a line of energy fields. They hurt whoever steps on them.")
same({2303}, "Raises a line of fire fields. They hurt whoever steps on them.")
same({2289}, "Raises a line of poison fields. They hurt whoever steps on them.")
same({2293}, "Raises a magic wall on one square. Nobody can pass until it fades.")
same({2269}, "Grows thick plants on one square. Nobody can pass until they wither." .. SOME)
same({2278}, "Slows one target for a while." .. SOME)
same({2261}, "Removes a magic field from the ground.")
same({2266}, "Cures poison.")
same({2265}, "Heals you or another player and removes paralysis." .. GROWS)
same({2273}, "Heals you or another player for a large amount and removes paralysis." .. GROWS)
same({2316}, "Raises a corpse as a skeleton that fights for you.")
same({2290}, "Makes a monster fight on your side. It costs mana.")
same({2291}, "Makes you look like the item you use it on for a while.")
same({2310}, "Destroys the loose items on a square next to you.")
same({2260}, "A rune with no spell in it. Crafting tables turn it into other runes.")

-- ---------------------------------------------------------------- potions
same({8704}, "Restores a little health.")
same({7618}, "Restores health.")
same({7620}, "Restores mana.")
same({8474}, "Cures poison.")
same({26733, 26734, 26735}, "Restores a large amount of health.")
same({26736, 26737, 26738}, "Restores a large amount of mana.")
same({28085, 28086, 28087}, "Restores a large amount of health and mana.")

-- id -> the character level the potion asks (its use script; the engine does not know it)
U.level = {[26733] = 100, [26734] = 150, [26735] = 200, [26736] = 100, [26737] = 150, [26738] = 200, [28085] = 100, [28086] = 150,
	[28087] = 200}

-- ---------------------------------------------------------------- food: id -> its value, 12 seconds of regeneration each
U.food = {
	[2666] = 15, [2667] = 12, [2668] = 10, [2671] = 30, [2673] = 5, [2674] = 6, [2675] = 13, [2677] = 1, [2679] = 1, [2680] = 2,
	[2681] = 9, [2682] = 20, [2683] = 17, [2684] = 5, [2685] = 6, [2686] = 9, [2687] = 2, [2689] = 10, [2690] = 3, [2691] = 8,
	[2695] = 6, [2696] = 9, [2787] = 9, [2788] = 4, [2789] = 22, [5097] = 4, [6278] = 10, [6393] = 12, [8838] = 10, [8839] = 5,
	[8840] = 1, [8841] = 1, [8842] = 7, [8843] = 5, [8844] = 1, [8845] = 5, [9114] = 5, [11246] = 15, [12417] = 8, [12418] = 9,
	[12638] = 18, [12639] = 2, [18397] = 33, [23514] = 15, [23515] = 7, [23516] = 6, [23517] = 25,
}
U.FOOD_SECONDS = 12
for id, value in pairs(U.food) do
	U.text[id] = string.format("Food: you recover health and mana over time for %d seconds.", value * U.FOOD_SECONDS)
end

-- ---------------------------------------------------------------- tools
same({2120}, "Climbs out of a hole at a rope spot, and pulls up what lies in a hole below.")
same({2554}, "Opens loose stone piles and holes in the ground.")
same({2553}, "Breaks thin ground and opens the way down.")
same({2580}, "Catches fish in the water. It needs worms.")
same({3976}, "Bait for the fishing rod.")
same({2578}, "Set it on the ground: it hurts whoever steps on it.")
same({2036}, "Tells the time.")
same({5865}, "Turns fruit into juice. It needs an empty vial.")

-- ---------------------------------------------------------------- rings and amulets (the time runs while they are worn)
local WORN = " Its time runs only while you wear it."
same({2165}, "Makes you invisible while you wear it." .. WORN)
same({2166}, "Raises your fist fighting while you wear it." .. WORN)
same({2167}, "Damage takes your mana before your health while you wear it." .. WORN)
same({2168}, "You recover health and mana faster while you wear it." .. WORN)
same({2214, 2216}, "You recover health and mana much faster while you wear it." .. WORN)
same({2169}, "You walk faster while you wear it." .. WORN)
same({2207}, "Raises your sword fighting while you wear it." .. WORN)
same({2208}, "Raises your axe fighting while you wear it." .. WORN)
same({2209}, "Raises your club fighting while you wear it." .. WORN)
same({2213}, "Drink does not make you drunk while you wear it." .. WORN)
same({2173}, "If you die wearing it, your items stay with you and the amulet is used up. It does not work with a red or black skull.")

-- ---------------------------------------------------------------- light, instruments, vessels, letters
same({2041, 2044, 2047, 2050, 2057, 2162}, "Gives light. It burns down with time.")
same({2071, 2072, 2073, 2075, 3952, 3953}, "An instrument: use it to play a few notes.")
same({2005, 2006, 2007, 2008, 2012, 2013, 2023, 2031, 2562, 10150}, "Holds a liquid, such as water.")
same({1950, 1951, 1952, 1968, 1969, 1971, 1972, 1973, 6538}, "You can write on it.")
same({2597}, "Write the name and the town of the player on it, then your message, and put it in a mailbox.")
same({2599}, "Write the name and the town of the player on it and put it in a parcel.")
same({2595}, "Put items and a label with a name and a town in it, then put it in a mailbox.")

-- ---------------------------------------------------------------- decoration
local decor = {1845, 1848, 1851, 1852, 1853, 1854, 1857, 1860, 1863, 1866, 1869, 1872, 1877, 1880, 2099, 2100, 2102, 2103, 2104,
	2107, 5616, 5805, 5806, 5807, 5928, 7936, 11264}
for id = 1678, 1693 do
	decor[#decor + 1] = id
end
same(decor, "Decoration for your house.")

U.HOLDS = "Holds up to %d items."

-- the text of an item, nil when there is none. capacity: how many items a container holds (nil for any other item)
function U.textOf(id, capacity)
	local text = U.text[id]
	if capacity and capacity > 0 then
		local holds = string.format(U.HOLDS, capacity)
		return text and (text .. " " .. holds) or holds
	end
	return text
end

ChaosItemUses = U
return U
