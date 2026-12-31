#!/usr/bin/env python3
"""Small, idempotent fixes to the base server's NPC library (data/npc/lib, not part of this repository).

usage: python3 -I patch_base_npcs.py DATA_DIR [--dry-run]

The NPC scripts of the base server were written for a newer library than the one it ships (TFS 1.4 Jiddo system):

1. Replies given as a list of lines. 50 keyword replies in 20 scripts (every "twist of fate" priest such as Yberius,
   Chondur, A Bearded Woman, Myra, ...) and the greetings of Al Dee and Umar are tables of lines.
   NpcHandler:say already talks a table line by line (doNPCTalkALot), but NpcHandler:parseMessage ran string.gsub on
   it first: "npchandler.lua:311: bad argument #1 to 'gsub' (string expected, got table)" and no answer.
   parseMessage now fills the tags of every line of a table and hands anything that is not a string back unchanged;
   NpcHandler:say says nothing for a nil message (Seymour's "dead rat" and "destiny" nodes and Pydar's "heal" have no
   text: their reply comes from the node's action or is missing, which used to stop the dialogue with a gsub error).
   NpcHandler:say also fills |PLAYERNAME| itself, with the same parseMessage (O1336): 35 scripts hand it a line with the
   tag from their own talk callback, which only greetings and StdModule.say filled, so the player read the tag.
   unGreet and onWalkAway give their callback the player (O1337), as greet and onCreatureDisappear do: the callback of
   ChaosI18n.npcMessages picks the language of the farewell by it, and without it a pt-BR player read the English one.

2. Tags no parseInfo filled: |BLESSCOST| and |PVPBLESSCOST| (the blessing priests, 21 replies) and |TIME| (18 replies)
   were printed as they are. StdModule.say now fills them (the blessing cost for the player's level, the world time).

3. StdModule.bless got the cost as the string '|BLESSCOST|' / '|PVPBLESSCOST|' from those scripts and compared it with
   numbers in Player.removeTotalMoney ("attempt to compare string with number", no blessing). The tag is now turned
   into the cost for the player's level first (a number cost is unchanged).
   Costs (10.98 rules): a blessing 2000 gold up to level 30, then 200 per level above 20, at most 20000 (level 120);
   the twist of fate the same, at most 50000 (level 270). A base lib that defines getBlessingsCost /
   getPvpBlessingCost is used instead.

4. data/npc/lib/npc.lua: the delayed lines of a table reply (doCreatureSayWithDelay) indexed Player(pcid) without a
   check, so a player who logged out (or an NPC removed) during a long reply raised "attempt to index a nil value".

5. data/npc/*.xml: an NPC whose script="..." names a file of data/npc/scripts only in another letter case (the base
   Addoner.xml asks for addoner.lua, the file is Addoner.lua) loads on Windows and fails on Linux ("Can not load script:
   addoner.lua" at every start, the NPC without its dialogue). The attribute gets the file's real name.

6. data/npc/scripts/*.lua: an ordering comparison (<, >, <=, >=) of talkState[NAME] raised "attempt to compare number
   with nil" when the player had no talk state yet (Quentin.lua:101 on "yes", estherya.lua:115 and :160). Each such
   operand becomes (talkState[NAME] or 0); == and ~= are left alone.

7. data/npc/lib/npc.lua: two Player methods the scripts call are defined by no library and no engine function:
   player:hasRookgaardShield() (the "monster" answer of the village guard script Zerbrus.lua, NPC Redmont: his greeting
   links {monsters}, so every player who asked raised "attempt to call a nil value (method 'hasRookgaardShield')")
   and player:getCookiesDelivered() (12 scripts, after a cookie of the jester quest is handed over: no achievement,
   an error). npc.lua gets both, each only when nothing defines it yet: a wooden, studded, brass, plate or copper
   shield carried, and the count of Storage.WhatAFoolishQuest.CookieDelivery keys at 1.

8. Marriage (O935, server/README.md "Marriage (O935)"): the priest Melys runs data/npc/scripts/Lynda.lua, which calls
   getPlayerMarriageStatus, getPlayerSpouse, setPlayerMarriageStatus, setPlayerSpouse, getPlayerNameById and the
   constants PROPOSED_STATUS, PROPACCEPT_STATUS, MARRIED_STATUS, ITEM_WEDDING_RING, ITEM_ENGRAVED_WEDDING_RING that
   nothing defined ("wedding", "marry", "remove", "divorce" raised Lua errors). npc.lua loads data/lib/chaos_marriage.lua
   at its end (the files step copies it; it defines them on the table chaos_marriage). Lynda.lua itself:
   - the "wedding" / "marriage" reply began with the player's own words ("wedding I see that you are ..."): it no longer
     repeats them;
   - a proposal to a character of the same account is refused (ChaosMarriage.refusal) before the items are taken;
   - the divorce question names the fee and the divorce takes it (marriage_config.lua divorceFee, carried coins then
     the bank); without the gold the priest says so and nothing changes.

9. data/npc/scripts/Cael.lua: his "trade" answer called setNewTradeTable, a local function of other shop scripts
   (Black Bert, Pompan, Carlos, ...) that Cael.lua never defines ("attempt to call a nil value (global
   'setNewTradeTable')", no shop window). The script gets the same local function before its talk callback. Its shop
   table wrote the prices as buy=5,000 and buy=1,000, which Lua reads as buy=5 and buy=1 (the ",000" is a list entry):
   the didgeridoo and the war drum sold for 5 and 1 gold. They become 5000 and 1000.

10. data/npc/scripts/Hjaern.lua: the first frostheart shard turn-in called layer:removeItem (a typo of player): "attempt
    to index a nil value (global 'layer')" on "yes", the quest stuck at that step. It reads player:removeItem.

11. data/npc/scripts/*.lua: MESSAGE_TRADE and MESSAGE_FAILURE are message classes of a newer protocol; this engine
    (10.98) registers neither, so sendTextMessage got nil (taerar.lua and Toffee.lua shop messages). A script that does
    not define them itself gets MESSAGE_INFO_DESCR for MESSAGE_TRADE and MESSAGE_STATUS_SMALL for MESSAGE_FAILURE.

12. data/npc/scripts/Eruaran.lua: the Dream Warden addon answers say the globals newaddon, noitems and already, which
    only other addon scripts (Cranky Lizard Crone.lua, Addoner.lua) set. All NPC scripts share one Lua state, so the
    text depended on the load order: nil (an empty line) when Eruaran loaded first. The script gets its own local texts
    (the same words) after its "dream = 23042" line.

13. data/npc/scripts/Eruaran.lua: the Dream Warden addons were crossed. His "outfit" answer says the first addon takes
    a Dream Warden Claw (item 22609) and the second a Dream Warden Mask (22610), and so do the two node texts, but the
    keyword "dream warden mask" opened the first-addon node and "dream warden claw" the second, and dreamFirst took the
    mask while dreamSecond took the claw. Now "dream warden claw" opens the first-addon node and dreamFirst takes the
    claw; "dream warden mask" opens the second and dreamSecond takes the mask. All or none, marker before node1.

14. data/npc/scripts/Black Bert.lua: his shop table (setNewTradeTable) names the prices buyPrice and sellPrice, but the
    buy and sell callbacks read items[item].buybuy and items[item].sellbuy (nil): "attempt to compare nil with number"
    on every purchase. They read buyPrice and sellPrice (his table lists no sell price, so he still buys nothing).

Exact match on the stock lines; anything else is reported and left alone. Idempotent: every change carries a marker
(step 5 needs none: a name that matches a file is left alone; step 6 neither: a wrapped operand no longer matches;
steps 10, 11 and 14 neither: the fixed line or name no longer matches). Steps 9-14 keep a script's CRLF line ends; a
script that differs gets a WARNING and is left alone.
"""
import os, re, sys

MARK = 'Chaos: (patch_base_npcs.py)'

# ---------------------------------------------------------------- 1. npchandler.lua
PARSE_OLD = (
    '\tfunction NpcHandler:parseMessage(msg, parseInfo)\n'
    '\t\tlocal ret = msg\n'
    '\t\tfor search, replace in pairs(parseInfo) do\n'
    '\t\t\tret = string.gsub(ret, search, replace)\n'
    '\t\tend\n'
    '\t\treturn ret\n'
    '\tend\n'
)
PARSE_MARK = '-- Chaos: a reply may be a table of lines; nil stays nil (patch_base_npcs.py)'
PARSE_NEW = (
    '\tfunction NpcHandler:parseMessage(msg, parseInfo)\n'
    '\t\t' + PARSE_MARK + '\n'
    '\t\tif type(msg) == "table" then\n'
    '\t\t\tlocal lines = {}\n'
    '\t\t\tfor i, line in ipairs(msg) do\n'
    '\t\t\t\tlines[i] = self:parseMessage(line, parseInfo)\n'
    '\t\t\tend\n'
    '\t\t\treturn lines\n'
    '\t\telseif type(msg) ~= "string" then\n'
    '\t\t\treturn msg\n'
    '\t\tend\n'
    '\t\tlocal ret = msg\n'
    '\t\tfor search, replace in pairs(parseInfo) do\n'
    '\t\t\tret = string.gsub(ret, search, (tostring(replace):gsub("%%", "%%%%")))\n'
    '\t\tend\n'
    '\t\treturn ret\n'
    '\tend\n'
)
SAY_OLD = (
    '\tfunction NpcHandler:say(message, focus, publicize, shallDelay, delay)\n'
    '\t\tif type(message) == "table" then\n'
)
SAY_MARK = '-- Chaos: nothing to say for a node without text (patch_base_npcs.py)'
SAY_NEW = (
    '\tfunction NpcHandler:say(message, focus, publicize, shallDelay, delay)\n'
    '\t\t' + SAY_MARK + '\n'
    '\t\tif message == nil then\n'
    '\t\t\treturn\n'
    '\t\tend\n'
    '\t\tif type(message) == "table" then\n'
)
# the name of the player, for every line said (a table keeps its lines; a delayed line has the name before it waits)
NAME_MARK = '-- Chaos: the player\'s name in a line a script says itself (patch_base_npcs.py, O1336)'
NAME_NEW = SAY_NEW.replace(
    '\t\tif type(message) == "table" then\n',
    '\t\t' + NAME_MARK + '\n'
    '\t\tlocal named = Player(focus)\n'
    '\t\tif named then\n'
    '\t\t\tmessage = self:parseMessage(message, {[TAG_PLAYERNAME] = named:getName()})\n'
    '\t\tend\n'
    '\t\tif type(message) == "table" then\n')
# the player for the farewell callbacks (O1337): (function, stock lines, new lines); looked for in the code of that function only:
# the same lines in another function, a comment or a string count for nothing
BYE = [(func, head + 'if callback == nil or callback() then\n', head + 'if callback == nil or callback(cid) then\n') for func, head in (
    ('\tfunction NpcHandler:unGreet(cid)\n', '\t\tlocal callback = self:getCallback(CALLBACK_FAREWELL)\n\t\t'),
    ('\tfunction NpcHandler:onWalkAway(cid)\n', '\t\t\tlocal callback = self:getCallback(CALLBACK_CREATURE_DISAPPEAR)\n\t\t\t'))]


LUA_NOT_CODE = re.compile(r'''--\[(=*)\[.*?\]\1\]|--[^\n]*|\[(=*)\[.*?\]\2\]|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*\'''', re.S)


def lua_code(text):
    """the text with its comments and strings blanked, every other character at its place"""
    return LUA_NOT_CODE.sub(lambda m: re.sub(r'[^\n]', ' ', m.group(0)), text)


def patch_bye(text, func, old, new):
    """the text with the player in the callback of one farewell function, or None when that function is not the known one"""
    code = lua_code(text)
    start = code.find(func)
    end = code.find('\n\tend\n', start)
    if start < 0 or end < 0 or code.count(func) != 1 or code.count(old, start, end) + code.count(new, start, end) != 1:
        return None
    at = code.find(old, start, end)
    return text if at < 0 else text[:at] + new + text[at + len(old):]


def patch_npchandler(text):
    """returns (new text, status) with status 'patched', 'already' or an error message; a file of an earlier install
    (without the name or the player of a farewell) gets the part it lacks"""
    stock = text
    done = [PARSE_MARK in text, SAY_MARK in text, NAME_MARK in text]
    if not done[0] and text.count(PARSE_OLD) != 1:
        return text, 'unexpected npchandler.lua (the stock NpcHandler:parseMessage not found once)'
    if not done[1] and text.count(SAY_OLD) != 1:
        return text, 'unexpected npchandler.lua (the stock NpcHandler:say opening not found once)'
    if not done[0]:
        text = text.replace(PARSE_OLD, PARSE_NEW, 1)
    if not done[1]:
        text = text.replace(SAY_OLD, SAY_NEW, 1)
    if not done[2]:
        if text.count(SAY_NEW) != 1:
            return stock, 'unexpected npchandler.lua (the opening of NpcHandler:say not found once)'
        text = text.replace(SAY_NEW, NAME_NEW, 1)
    for func, old, new in BYE:
        text = patch_bye(text, func, old, new)
        if text is None:
            return stock, 'unexpected npchandler.lua (the callback of a farewell or of a player who walks away not found once)'
    return text, 'already' if text == stock else 'patched'


# ---------------------------------------------------------------- 2. + 3. modules.lua
HELPERS_MARK = '-- Chaos: blessing costs and the |TIME| tag for the base NPC scripts (patch_base_npcs.py)'
HELPERS = (
    '\t' + HELPERS_MARK + '\n'
    '\tfunction StdModule.chaosBlessCost(level, twist)\n'
    '\t\tlocal own = twist and getPvpBlessingCost or getBlessingsCost\n'
    '\t\tif type(own) == "function" then\n'
    '\t\t\treturn own(level)\n'
    '\t\tend\n'
    '\t\tlevel = tonumber(level) or 1\n'
    '\t\tif level <= 30 then\n'
    '\t\t\treturn 2000\n'
    '\t\tend\n'
    '\t\treturn math.min(twist and 50000 or 20000, (math.floor(level) - 20) * 200)\n'
    '\tend\n'
    '\n'
    '\tfunction StdModule.chaosTags(player, parseInfo)\n'
    '\t\tlocal level = player and player:getLevel() or 1\n'
    '\t\tparseInfo["|BLESSCOST|"] = StdModule.chaosBlessCost(level, false)\n'
    '\t\tparseInfo["|PVPBLESSCOST|"] = StdModule.chaosBlessCost(level, true)\n'
    '\t\tif type(getFormattedWorldTime) == "function" then\n'
    '\t\t\tparseInfo["|TIME|"] = getFormattedWorldTime()\n'
    '\t\tend\n'
    '\t\treturn parseInfo\n'
    '\tend\n'
    '\n'
    '\t-- a cost given as a tag (\'|BLESSCOST|\', \'|PVPBLESSCOST|\') for this player; a number stays as it is\n'
    '\tfunction StdModule.chaosCost(player, cost)\n'
    '\t\tif type(cost) ~= "string" then\n'
    '\t\t\treturn cost\n'
    '\t\tend\n'
    '\t\tlocal tags = StdModule.chaosTags(player, {})\n'
    '\t\treturn tonumber(tags[cost]) or tonumber(cost) or cost\n'
    '\tend\n'
    '\n'
)
STDSAY_HEAD = '\tfunction StdModule.say(cid, message, keywords, parameters, node)\n'
STDSAY_OLD = '\t\tlocal parseInfo = {[TAG_PLAYERNAME] = Player(cid):getName()}\n'
STDSAY_NEW = ('\t\tlocal parseInfo = StdModule.chaosTags(Player(cid), {[TAG_PLAYERNAME] = Player(cid):getName()}) '
              '-- Chaos: (patch_base_npcs.py)\n')
BLESS_HEAD = '\tfunction StdModule.bless(cid, message, keywords, parameters, node)\n'
BLESS_OLD = '\t\t\telseif not player:removeTotalMoney(parameters.cost) then\n'
BLESS_NEW = ('\t\t\telseif not player:removeTotalMoney(StdModule.chaosCost(player, parameters.cost)) then '
             '-- Chaos: (patch_base_npcs.py)\n')


def _in_function(text, head, old):
    """index of `old` inside the function that starts with `head` (up to the next top-level function), or -1"""
    start = text.find(head)
    if start < 0 or text.count(head) != 1:
        return -1
    end = text.find('\n\tfunction ', start + len(head))
    end = len(text) if end < 0 else end
    at = text.find(old, start, end)
    if at < 0 or text.find(old, at + 1, end) >= 0:
        return -1
    return at


def patch_modules(text):
    """returns (new text, status)"""
    done = [HELPERS_MARK in text, STDSAY_NEW in text, BLESS_NEW in text]
    if all(done):
        return text, 'already'
    say_at = -1 if done[1] else _in_function(text, STDSAY_HEAD, STDSAY_OLD)
    if not done[1] and say_at < 0:
        return text, 'unexpected modules.lua (the stock parseInfo line of StdModule.say not found once)'
    bless_at = -1 if done[2] else _in_function(text, BLESS_HEAD, BLESS_OLD)
    if not done[2] and bless_at < 0:
        return text, 'unexpected modules.lua (the stock cost line of StdModule.bless not found once)'
    if not done[0] and text.count(STDSAY_HEAD) != 1:
        return text, 'unexpected modules.lua (StdModule.say not found once)'
    # the later edits first so the earlier offsets stay valid
    edits = []
    if bless_at >= 0:
        edits.append((bless_at, len(BLESS_OLD), BLESS_NEW))
    if say_at >= 0:
        edits.append((say_at, len(STDSAY_OLD), STDSAY_NEW))
    if not done[0]:
        edits.append((text.find(STDSAY_HEAD), 0, HELPERS))
    for at, n, new in sorted(edits, key=lambda e: e[0], reverse=True):
        text = text[:at] + new + text[at + n:]
    return text, 'patched'


# ---------------------------------------------------------------- 4. npc.lua
DELAY_FUNC_OLD = (
    'local func = function(cid, text, type, e, pcid)\n'
    '\tif Player(pcid):isPlayer() then\n'
    '\t\tlocal creature = Creature(cid)\n'
    '\t\tcreature:say(text, type, false, pcid, creature:getPosition())\n'
)
DELAY_MARK = '-- Chaos: the player may have logged out, the NPC may be gone (patch_base_npcs.py)'
DELAY_FUNC_NEW = (
    'local func = function(cid, text, type, e, pcid)\n'
    '\t' + DELAY_MARK + '\n'
    '\tlocal creature = Creature(cid)\n'
    '\tif Player(pcid) and creature then\n'
    '\t\tcreature:say(text, type, false, pcid, creature:getPosition())\n'
)
DELAY_ADD_OLD = (
    'function doCreatureSayWithDelay(cid, text, type, delay, e, pcid)\n'
    '\tif Player(pcid):isPlayer() then\n'
)
DELAY_ADD_NEW = (
    'function doCreatureSayWithDelay(cid, text, type, delay, e, pcid)\n'
    '\tif Player(pcid) then -- Chaos: (patch_base_npcs.py)\n'
)


def patch_npc_lib(text):
    """returns (new text, status)"""
    done = [DELAY_MARK in text, DELAY_ADD_NEW in text]
    if all(done):
        return text, 'already'
    if not done[0] and text.count(DELAY_FUNC_OLD) != 1:
        return text, 'unexpected npc.lua (the stock delayed-say function not found once)'
    if not done[1] and text.count(DELAY_ADD_OLD) != 1:
        return text, 'unexpected npc.lua (the stock doCreatureSayWithDelay not found once)'
    if not done[0]:
        text = text.replace(DELAY_FUNC_OLD, DELAY_FUNC_NEW, 1)
    if not done[1]:
        text = text.replace(DELAY_ADD_OLD, DELAY_ADD_NEW, 1)
    return text, 'patched'


# ---------------------------------------------------------------- 7. Player methods no library defines
METHODS_MARK = '-- Chaos: Player methods the base NPC scripts call that no library defines (patch_base_npcs.py)'
METHODS_BLOCK = (
    '\n' + METHODS_MARK + '\n'
    '-- a wooden, studded, brass, plate or copper shield anywhere on the player (the guard\'s "monster" answer)\n'
    'if not Player.hasRookgaardShield then\n'
    '\tfunction Player.hasRookgaardShield(self)\n'
    '\t\tfor _, id in ipairs({2512, 2526, 2511, 2510, 2530}) do\n'
    '\t\t\tif self:getItemCount(id) > 0 then\n'
    '\t\t\t\treturn true\n'
    '\t\t\tend\n'
    '\t\tend\n'
    '\t\treturn false\n'
    '\tend\n'
    'end\n'
    '-- the cookies of the jester quest handed over (one storage per receiver, 1 = delivered)\n'
    'if not Player.getCookiesDelivered then\n'
    '\tfunction Player.getCookiesDelivered(self)\n'
    '\t\tlocal quest = Storage and Storage.WhatAFoolishQuest\n'
    '\t\tlocal count = 0\n'
    '\t\tfor _, key in pairs(quest and quest.CookieDelivery or {}) do\n'
    '\t\t\tif self:getStorageValue(key) == 1 then\n'
    '\t\t\t\tcount = count + 1\n'
    '\t\t\tend\n'
    '\t\tend\n'
    '\t\treturn count\n'
    '\tend\n'
    'end\n'
)


def patch_npc_methods(text):
    """returns (new text, status): the method block appended to npc.lua once"""
    if METHODS_MARK in text:
        return text, 'already'
    if 'function msgcontains(' not in text:
        return text, 'unexpected npc.lua (msgcontains not found)'
    if not text.endswith('\n'):
        text += '\n'
    return text + METHODS_BLOCK, 'patched'


# ---------------------------------------------------------------- 8. marriage (O935)
MARRIAGE_LOAD_MARK = '-- Chaos: the marriage functions of the priest script Lynda.lua (patch_base_npcs.py, O935)'
MARRIAGE_LOAD = "dofile('data/lib/chaos_marriage.lua')"


def patch_npc_marriage(text):
    """npc.lua: load chaos_marriage.lua at the end, once. -> (new text, status)"""
    if MARRIAGE_LOAD_MARK in text:
        return text, 'already'
    if 'function msgcontains(' not in text:
        return text, 'unexpected npc.lua (msgcontains not found)'
    if not text.endswith('\n'):
        text += '\n'
    return text + '\n' + MARRIAGE_LOAD_MARK + '\n' + MARRIAGE_LOAD + '\n', 'patched'


LYNDA_MARK = '-- Chaos: marriage rules of our own (marriage_core.lua; patch_base_npcs.py step 8)'
LYNDA_EDITS = [
    # the reply no longer starts with the player's own words
    ("            msg = msg .. ' I see that you are a happily married '",
     "            msg = 'I see that you are a happily married '"),
    ("            msg = msg .. ' You are still waiting for the wedding proposal you made to {'",
     "            msg = 'You are still waiting for the wedding proposal you made to {'"),
    ("            msg = msg .. ' So this is a good news! You want to {marry} someone?'",
     "            msg = 'So this is a good news! You want to {marry} someone?'"),
    # a character of the same account is refused before anything is taken
    ("        local candidate = getPlayerGUIDByName(message)\n",
     "        local candidate = getPlayerGUIDByName(message)\n"
     "        " + LYNDA_MARK + "\n"
     "        local chaosRefusal = ChaosMarriage and ChaosMarriage.refusal(player, candidate)\n"
     "        if chaosRefusal then\n"
     "            npcHandler:say(chaosRefusal, cid)\n"
     "            keywordHandler:moveUp(1)\n"
     "            return false\n"
     "        end\n"),
    # the divorce names its fee and takes it
    ("        npcHandler:say('Are you sure you want to divorce of {' .. getPlayerNameById(playerSpouse) .. '}?', cid)",
     "        npcHandler:say('Are you sure you want to divorce of {' .. getPlayerNameById(playerSpouse) .. '}?' .. "
     "(ChaosMarriage and ChaosMarriage.divorceFeeNote(player) or ''), cid)"),
    ("            local player = Player(cid)\n            local spouse = getPlayerSpouse(player:getGuid())\n",
     "            local player = Player(cid)\n"
     "            if ChaosMarriage and not ChaosMarriage.payDivorce(player) then\n"
     "                npcHandler:say(ChaosMarriage.divorceFeeMissing(player), cid)\n"
     "                keywordHandler:moveUp(parameters.moveup)\n"
     "                return\n"
     "            end\n"
     "            local spouse = getPlayerSpouse(player:getGuid())\n"),
]


# The base dialog added a new "yes" to the shared "remove" and "divorce" keywords at every question, and the old ones stayed and ran
# too: rings and boxes came back again and again, and each divorce took the fee once per question asked before it. The answers are
# added once, at the load, and each asks the character's state again before it gives or takes anything (O1168).
LYNDA_DIALOG_MARK = '-- Chaos: one answer a question for remove and divorce (patch_base_npcs.py step 8, O1168)'
LYNDA_DIALOG_START = 'local function confirmRemoveEngage(cid, message, keywords, parameters, node)'
LYNDA_DIALOG_END = "local node1 = keywordHandler:addKeyword({'marry'}"
LYNDA_DIALOG = LYNDA_DIALOG_MARK + """
local function confirmRemoveEngage(cid, message, keywords, parameters, node)
    if not npcHandler:isFocused(cid) then
        return false
    end
    local guid = Player(cid):getGuid()
    if getPlayerMarriageStatus(guid) == PROPOSED_STATUS then
        npcHandler:say('Are you sure you want to remove your wedding proposal with {' .. getPlayerNameById(getPlayerSpouse(guid)) .. '}?', cid)
    else
        npcHandler:say('You don\\'t have any pending proposal to be removed.', cid)
        keywordHandler:moveUp(cid, 1)
    end
    return true
end

local function removeEngage(cid, message, keywords, parameters, node)
    if not npcHandler:isFocused(cid) then
        return false
    end
    local guid = Player(cid):getGuid()
    if getPlayerMarriageStatus(guid) == PROPOSED_STATUS then
        local name = getPlayerNameById(getPlayerSpouse(guid))
        setPlayerMarriageStatus(guid, 0)
        setPlayerSpouse(guid, -1)
        doPlayerAddItem(cid, ITEM_WEDDING_RING, 1)
        doPlayerAddItem(cid, 10503, 1)
        npcHandler:say('Ok, your marriage proposal to {' .. name .. '} has been removed. Take your wedding ring back.', cid)
    else
        npcHandler:say('You don\\'t have any pending proposal to be removed.', cid)
    end
    keywordHandler:moveUp(cid, 2)
    return true
end

local function confirmDivorce(cid, message, keywords, parameters, node)
    if not npcHandler:isFocused(cid) then
        return false
    end
    local player = Player(cid)
    local guid = player:getGuid()
    if getPlayerMarriageStatus(guid) == MARRIED_STATUS then
        npcHandler:say('Are you sure you want to divorce of {' .. getPlayerNameById(getPlayerSpouse(guid)) .. '}?' .. (ChaosMarriage and ChaosMarriage.divorceFeeNote(player) or ''), cid)
    else
        npcHandler:say('You aren\\'t married to get a divorce.', cid)
        keywordHandler:moveUp(cid, 1)
    end
    return true
end

local function divorce(cid, message, keywords, parameters, node)
    if not npcHandler:isFocused(cid) then
        return false
    end
    local player = Player(cid)
    local guid = player:getGuid()
    if getPlayerMarriageStatus(guid) ~= MARRIED_STATUS then
        npcHandler:say('You aren\\'t married to get a divorce.', cid)
    elseif ChaosMarriage and not ChaosMarriage.payDivorce(player) then
        npcHandler:say(ChaosMarriage.divorceFeeMissing(player), cid)
    else
        local spouse = getPlayerSpouse(guid)
        setPlayerMarriageStatus(guid, 0)
        setPlayerSpouse(guid, -1)
        setPlayerMarriageStatus(spouse, 0)
        setPlayerSpouse(spouse, -1)
        npcHandler:say('Ok, you are now divorced of {' .. getPlayerNameById(spouse) .. '}. Think better next time after marrying someone.', cid)
    end
    keywordHandler:moveUp(cid, 2)
    return true
end

"""
LYNDA_NODES = [
    ("keywordHandler:addKeyword({'remove'}, confirmRemoveEngage, {})\n",
     "local chaosRemove = keywordHandler:addKeyword({'remove'}, confirmRemoveEngage, {})\n"
     "chaosRemove:addChildKeyword({'no'}, StdModule.say, {npcHandler = npcHandler, onlyFocus = true, moveup = 2, "
     "text = 'Ok, let\\'s keep it then.'})\n"
     "chaosRemove:addChildKeyword({'yes'}, removeEngage, {})\n"),
    ("keywordHandler:addKeyword({'divorce'}, confirmDivorce, {})\n",
     "local chaosDivorce = keywordHandler:addKeyword({'divorce'}, confirmDivorce, {})\n"
     "chaosDivorce:addChildKeyword({'no'}, StdModule.say, {npcHandler = npcHandler, onlyFocus = true, moveup = 2, "
     "text = 'Great! Marriages should be an eternal commitment.'})\n"
     "chaosDivorce:addChildKeyword({'yes'}, divorce, {})\n"),
]


def patch_lynda_dialog(text):
    """Lynda.lua after the edits of step 8: the remove and divorce questions with one answer each. -> (new text, status)"""
    if LYNDA_DIALOG_MARK in text:
        return text, 'already'
    crlf = '\r\n' in text
    text = text.replace('\r\n', '\n')
    for part in [LYNDA_DIALOG_START, LYNDA_DIALOG_END] + [old for old, _ in LYNDA_NODES]:
        if text.count(part) != 1:
            return text, 'unexpected Lynda.lua (not found once: %s)' % part.strip()[:60]
    a, b = text.index(LYNDA_DIALOG_START), text.index(LYNDA_DIALOG_END)
    old = text[a:b]
    if b < a or 'payDivorce(player)' not in old or 'removeEngage' not in old or old.count('local function ') != 4:
        return text, 'unexpected Lynda.lua (the remove and divorce dialog)'
    text = text[:a] + LYNDA_DIALOG + text[b:]
    for o, n in LYNDA_NODES:
        text = text.replace(o, n, 1)
    return (text.replace('\n', '\r\n') if crlf else text), 'patched'


def patch_lynda(text):
    """Lynda.lua, step 8: the words and the fee, then the dialog; a script of an earlier install gets the part it lacks.
    -> (new text, status)"""
    first, status = patch_lynda_words(text)
    if status not in ('patched', 'already'):
        return text, status
    new, status2 = patch_lynda_dialog(first)
    if status2 not in ('patched', 'already'):
        return text, status2
    return new, 'already' if status == status2 == 'already' else 'patched'


def patch_lynda_words(text):
    """the edits of LYNDA_EDITS, all or none. -> (new text, status)"""
    if LYNDA_MARK in text:
        return text, 'already'
    crlf = '\r\n' in text
    if crlf:
        text = text.replace('\r\n', '\n')
    for old, _ in LYNDA_EDITS:
        if text.count(old) != 1:
            return text, 'unexpected Lynda.lua (not found once: %s)' % old.strip().split('\n')[0][:60]
    for old, new in LYNDA_EDITS:
        text = text.replace(old, new, 1)
    if crlf:
        text = text.replace('\n', '\r\n')
    return text, 'patched'


# ---------------------------------------------------------------- 9.-12. single NPC scripts
def _lf(text):
    """(text with LF line ends, whether it had CRLF)"""
    return text.replace('\r\n', '\n'), '\r\n' in text


def _back(text, crlf):
    return text.replace('\n', '\r\n') if crlf else text


CAEL_MARK = '-- Chaos: the shop table the trade answer needs (patch_base_npcs.py step 9)'
CAEL_FUNC = (
    CAEL_MARK + '\n'
    'local function setNewTradeTable(table)\n'
    '\tlocal items, item = {}\n'
    '\tfor i = 1, #table do\n'
    '\t\titem = table[i]\n'
    '\t\titems[item.id] = {itemId = item.id, buyPrice = item.buy, sellPrice = item.sell, subType = 0, '
    'realName = item.name}\n'
    '\tend\n'
    '\treturn items\n'
    'end\n'
    '\n'
)
CAEL_CALLBACK = 'local function creatureSayCallback(cid, type, msg)\n'
CAEL_PRICES = [
    ('{name="Didgeridoo", id=3952, buy=5,000}', '{name="Didgeridoo", id=3952, buy=5000}'),
    ('{name="War Drum", id=3953, buy=1,000}', '{name="War Drum", id=3953, buy=1000}'),
]


def patch_cael(text):
    """Cael.lua: setNewTradeTable defined, the prices read as written. -> (new text, status)"""
    text, crlf = _lf(text)
    if CAEL_MARK in text:
        return _back(text, crlf), 'already'
    if 'setNewTradeTable(' not in text or re.search(r'function\s+setNewTradeTable\b|setNewTradeTable\s*=', text):
        return _back(text, crlf), 'unexpected Cael.lua (no call of an undefined setNewTradeTable)'
    if text.count(CAEL_CALLBACK) != 1:
        return _back(text, crlf), 'unexpected Cael.lua (the talk callback not found once)'
    for old, new in CAEL_PRICES:
        if text.count(old) + text.count(new) != 1:
            return _back(text, crlf), 'unexpected Cael.lua (shop row not found once: %s)' % old
    for old, new in CAEL_PRICES:
        text = text.replace(old, new, 1)
    text = text.replace(CAEL_CALLBACK, CAEL_FUNC + CAEL_CALLBACK, 1)
    return _back(text, crlf), 'patched'


HJAERN_OLD = 'if layer:removeItem(7290, 5) then'
HJAERN_NEW = 'if player:removeItem(7290, 5) then'


def patch_hjaern(text):
    """Hjaern.lua: layer -> player. -> (new text, status)"""
    if HJAERN_OLD not in text:
        return text, ('already' if HJAERN_NEW in text else 'unexpected Hjaern.lua (the shard turn-in line not found)')
    if text.count(HJAERN_OLD) != 1:
        return text, 'unexpected Hjaern.lua (the layer:removeItem line found more than once)'
    return text.replace(HJAERN_OLD, HJAERN_NEW, 1), 'patched'


MESSAGE_CLASSES = {'MESSAGE_TRADE': 'MESSAGE_INFO_DESCR', 'MESSAGE_FAILURE': 'MESSAGE_STATUS_SMALL'}
MESSAGE_RE = re.compile(r'(?<![\w.])(MESSAGE_TRADE|MESSAGE_FAILURE)(?!\w)')
MESSAGE_DEF_RE = re.compile(r'(?<![\w.])(MESSAGE_TRADE|MESSAGE_FAILURE)\s*=(?!=)')


def fix_message_classes(text):
    """(new text, count): MESSAGE_TRADE / MESSAGE_FAILURE -> classes this engine has, unless the script defines them"""
    if MESSAGE_DEF_RE.search(text):
        return text, 0
    return MESSAGE_RE.subn(lambda m: MESSAGE_CLASSES[m.group(1)], text)


def patch_message_classes(npc_dir, dry):
    scripts = os.path.join(npc_dir, 'scripts')
    if not os.path.isdir(scripts):
        return
    for f in sorted(os.listdir(scripts)):
        path = os.path.join(scripts, f)
        if not f.endswith('.lua') or not os.path.isfile(path):
            continue
        text = open(path, encoding='utf-8', errors='surrogateescape', newline='').read()
        new, n = fix_message_classes(text)
        if n:
            if not dry:
                open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
            print(f'{path}: {n} MESSAGE_TRADE / MESSAGE_FAILURE read as a message class of this engine')


ERUARAN_MARK = '-- Chaos: the addon texts, not the globals of other scripts (patch_base_npcs.py step 12)'
ERUARAN_TEXTS = (
    ERUARAN_MARK + '\n'
    "local newaddon = 'Here you are, enjoy your brand new addon!'\n"
    "local noitems = 'You do not have all the required items.'\n"
    "local already = 'It seems you already have this addon, don\\'t you try to mock me son!'\n"
)
ERUARAN_ANCHOR_RE = re.compile(r'^dream[ \t]*=[ \t]*23042[ \t]*\n', re.M)


def patch_eruaran(text):
    """Eruaran.lua: local addon texts after the dream storage line. -> (new text, status)"""
    text, crlf = _lf(text)
    if ERUARAN_MARK in text:
        return _back(text, crlf), 'already'
    if 'selfSay(newaddon' not in text or re.search(r'^\s*(local\s+)?newaddon\s*=', text, re.M):
        return _back(text, crlf), 'unexpected Eruaran.lua (no selfSay of an undefined newaddon)'
    found = list(ERUARAN_ANCHOR_RE.finditer(text))
    if len(found) != 1:
        return _back(text, crlf), 'unexpected Eruaran.lua (the "dream = 23042" line not found once)'
    at = found[0].end()
    return _back(text[:at] + ERUARAN_TEXTS + text[at:], crlf), 'patched'


DREAM_MARK = '-- Chaos: claw for the first addon, mask for the second (patch_base_npcs.py step 13)'
DREAM_NODE1 = "node1 = keywordHandler:addKeyword({'dream warden "
DREAM_FIRST_TEXT = "text = 'To achieve the first Dream addon you need to give me 1 Dream Warden Claw."
DREAM_SECOND_TEXT = "text = 'To achieve the second Dream addon you need to give me 1 Dream Warden Mask."
DREAM_KEYWORDS = [
    ("node1 = keywordHandler:addKeyword({'dream warden mask'}, StdModule.say, {npcHandler = npcHandler, "
     "onlyFocus = true, " + DREAM_FIRST_TEXT,
     "node1 = keywordHandler:addKeyword({'dream warden claw'}, StdModule.say, {npcHandler = npcHandler, "
     "onlyFocus = true, " + DREAM_FIRST_TEXT),
    ("node2 = keywordHandler:addKeyword({'dream warden claw'}, StdModule.say, {npcHandler = npcHandler, "
     "onlyFocus = true, " + DREAM_SECOND_TEXT,
     "node2 = keywordHandler:addKeyword({'dream warden mask'}, StdModule.say, {npcHandler = npcHandler, "
     "onlyFocus = true, " + DREAM_SECOND_TEXT),
]
DREAM_CLAW, DREAM_MASK = '22609', '22610'
DREAM_ITEM_LINES = ['getPlayerItemCount(cid,%s)', 'PlayerRemoveItem(cid,%s,1)']


def _function_span(text, name):
    """(start, end) of `function NAME(` up to the next top-level function, or None when not found once"""
    head = 'function %s(' % name
    if text.count(head) != 1:
        return None
    start = text.find(head)
    nxt = re.compile(r'^(local\s+)?function\s', re.M).search(text, start + len(head))
    return start, (nxt.start() if nxt else len(text))


def patch_eruaran_addons(text):
    """Eruaran.lua: the keywords and items of the two Dream Warden addons uncrossed. -> (new text, status)"""
    text, crlf = _lf(text)
    if DREAM_MARK in text:
        return _back(text, crlf), 'already'
    for old, _ in DREAM_KEYWORDS:
        if text.count(old) != 1:
            return _back(text, crlf), 'unexpected Eruaran.lua (addon keyword not found once: %s)' % old[:40]
    spans = {}
    for name, took in (('dreamFirst', DREAM_MASK), ('dreamSecond', DREAM_CLAW)):
        span = _function_span(text, name)
        if not span:
            return _back(text, crlf), 'unexpected Eruaran.lua (%s not found once)' % name
        body = text[span[0]:span[1]]
        if any(body.count(line % took) != 1 for line in DREAM_ITEM_LINES):
            return _back(text, crlf), 'unexpected Eruaran.lua (%s does not take item %s)' % (name, took)
        spans[name] = span
    # the later function first so the earlier offsets stay valid
    for name, took, gives in sorted((('dreamFirst', DREAM_MASK, DREAM_CLAW), ('dreamSecond', DREAM_CLAW, DREAM_MASK)),
                                    key=lambda e: spans[e[0]][0], reverse=True):
        start, end = spans[name]
        body = text[start:end]
        for line in DREAM_ITEM_LINES:
            body = body.replace(line % took, line % gives, 1)
        text = text[:start] + body + text[end:]
    for old, new in DREAM_KEYWORDS:
        text = text.replace(old, new, 1)
    at = text.find(DREAM_NODE1)
    at = text.rfind('\n', 0, at) + 1
    text = text[:at] + DREAM_MARK + '\n' + text[at:]
    return _back(text, crlf), 'patched'


BERT_TABLE = 'buyPrice = item.buy, sellPrice = item.sell'
BERT_RE = re.compile(r'(items\[item\]\.)(buybuy|sellbuy)\b')
BERT_FIELDS = {'buybuy': 'buyPrice', 'sellbuy': 'sellPrice'}


def patch_black_bert(text):
    """Black Bert.lua: items[item].buybuy / sellbuy -> buyPrice / sellPrice. -> (new text, status)"""
    if not BERT_RE.search(text):
        return text, ('already' if 'items[item].buyPrice' in text and BERT_TABLE in text
                      else 'unexpected Black Bert.lua (no items[item].buybuy found)')
    if text.count(BERT_TABLE) != 1:
        return text, 'unexpected Black Bert.lua (the shop table does not name buyPrice and sellPrice once)'
    return BERT_RE.sub(lambda m: m.group(1) + BERT_FIELDS[m.group(2)], text), 'patched'


def apply_script(path, fn, dry):
    """a step on one script of data/npc/scripts, its line ends kept; a missing or different script is reported and
    left alone (a WARNING, not a failure of the run). -> the status"""
    if not os.path.isfile(path):
        print(f'{path}: not there')
        return 'missing'
    text = open(path, encoding='utf-8', errors='surrogateescape', newline='').read()
    new, status = fn(text)
    if status == 'patched' and not dry:
        open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
    print(f'{path}: ' + ('WARNING: %s, left alone' % status if status.startswith('unexpected') else status))
    return status


SCRIPT_RE = re.compile(r'(<npc\b[^>]*?\bscript=")([^"]+)(")')


def fix_script_case(text, names):
    """(new text, the old script name or None): script="x" set to the file of `names` (the file names of
    data/npc/scripts) that matches x but for the letter case, when x itself is not one of them"""
    m = SCRIPT_RE.search(text)
    if not m or m.group(2) in names:
        return text, None
    real = [n for n in names if n.lower() == m.group(2).lower()]
    if len(real) != 1:
        return text, None
    return text[:m.start(2)] + real[0] + text[m.end(2):], m.group(2)


def patch_script_case(npc_dir, dry):
    scripts = os.path.join(npc_dir, 'scripts')
    if not os.path.isdir(scripts):
        return
    names = set(os.listdir(scripts))
    for f in sorted(os.listdir(npc_dir)):
        path = os.path.join(npc_dir, f)
        if not f.endswith('.xml') or not os.path.isfile(path):
            continue
        text = open(path, encoding='utf-8', errors='surrogateescape').read()
        new, old = fix_script_case(text, names)
        if old:
            if not dry:
                open(path, 'w', encoding='utf-8', errors='surrogateescape').write(new)
            print(f'{path}: script {old} -> {SCRIPT_RE.search(new).group(2)} (letter case of the file)')


# ---------------------------------------------------------------- 6. talkState comparisons
_TS = r'talkState\[([A-Za-z_]\w*)\]'
TS_LEFT_RE = re.compile(r'(?<![\w.:])' + _TS + r'(?=\s*[<>])')
TS_RIGHT_RE = re.compile(r'([<>]=?\s*)' + _TS + r'(?![\w.:\[(])')


def fix_talkstate(text):
    """(new text, count): every talkState[NAME] on either side of <, >, <= or >= becomes (talkState[NAME] or 0)"""
    text, n1 = TS_LEFT_RE.subn(lambda m: '(talkState[%s] or 0)' % m.group(1), text)
    text, n2 = TS_RIGHT_RE.subn(lambda m: '%s(talkState[%s] or 0)' % (m.group(1), m.group(2)), text)
    return text, n1 + n2


def patch_talkstate(npc_dir, dry):
    scripts = os.path.join(npc_dir, 'scripts')
    if not os.path.isdir(scripts):
        return
    for f in sorted(os.listdir(scripts)):
        path = os.path.join(scripts, f)
        if not f.endswith('.lua') or not os.path.isfile(path):
            continue
        text = open(path, encoding='utf-8', errors='surrogateescape', newline='').read()
        new, n = fix_talkstate(text)
        if n:
            if not dry:
                open(path, 'w', encoding='utf-8', errors='surrogateescape', newline='').write(new)
            print(f'{path}: {n} talkState comparison(s) read as (talkState[...] or 0)')


def apply(path, fn, dry):
    text = open(path, encoding='utf-8', errors='surrogateescape').read()
    new, status = fn(text)
    if status == 'patched' and not dry:
        open(path, 'w', encoding='utf-8', errors='surrogateescape').write(new)
    print(f'{path}: {status}')
    return status in ('patched', 'already')


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 1
    dry = '--dry-run' in sys.argv
    lib = os.path.join(args[0], 'npc', 'lib')
    ok = apply(os.path.join(lib, 'npcsystem', 'npchandler.lua'), patch_npchandler, dry)
    ok = apply(os.path.join(lib, 'npcsystem', 'modules.lua'), patch_modules, dry) and ok
    ok = apply(os.path.join(lib, 'npc.lua'), patch_npc_lib, dry) and ok
    ok = apply(os.path.join(lib, 'npc.lua'), patch_npc_methods, dry) and ok
    ok = apply(os.path.join(lib, 'npc.lua'), patch_npc_marriage, dry) and ok
    lynda = os.path.join(args[0], 'npc', 'scripts', 'Lynda.lua')
    if os.path.isfile(lynda):
        ok = apply(lynda, patch_lynda, dry) and ok
    else:
        print(f'{lynda}: not there (no marriage priest script)')
    patch_script_case(os.path.join(args[0], 'npc'), dry)
    patch_talkstate(os.path.join(args[0], 'npc'), dry)
    scripts = os.path.join(args[0], 'npc', 'scripts')
    apply_script(os.path.join(scripts, 'Cael.lua'), patch_cael, dry)
    apply_script(os.path.join(scripts, 'Hjaern.lua'), patch_hjaern, dry)
    patch_message_classes(os.path.join(args[0], 'npc'), dry)
    apply_script(os.path.join(scripts, 'Eruaran.lua'), patch_eruaran, dry)
    apply_script(os.path.join(scripts, 'Eruaran.lua'), patch_eruaran_addons, dry)
    apply_script(os.path.join(scripts, 'Black Bert.lua'), patch_black_bert, dry)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
