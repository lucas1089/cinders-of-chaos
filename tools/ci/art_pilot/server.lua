-- Installed only as zz_spell_showcase.lua on the throwaway film server.
local action = TalkAction("/artpilot")
local effects = {7, 11, 5}
local function pulse(id, effect, dx, dy)
    local p = Player(id)
    if not p then return end
    local pos = p:getPosition()
    Position(pos.x + dx, pos.y + dy, pos.z):sendMagicEffect(effect)
end

function action.onSay(player, words, param)
    if player:getName() ~= "Showcase Elementalist" then return false end
    if param == "origin" then
        player:teleportTo(Position(32369, 32214, 8))
        player:setDirection(DIRECTION_SOUTH)
    elseif param == "w8" then
        local outfit = player:getOutfit()
        outfit.lookType = 1551
        outfit.lookAddons = 0
        outfit.lookMount = 0
        player:setOutfit(outfit)
    else
        local n = tonumber(param)
        local fx = n and effects[n]
        if fx then
            for i = 0, 3 do
                addEvent(pulse, 100 + 950 * i, player:getId(), fx, i % 2 == 0 and -2 or 2, 0)
            end
        end
    end
    return false
end
action:separator(" ")
action:register()
