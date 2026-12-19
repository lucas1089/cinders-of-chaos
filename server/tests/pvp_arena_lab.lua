-- F4 only. Use an isolated database, synthetic players and a protected lobby.
ChaosPassiveCache = ChaosPassiveCache or {}
local start = GlobalEvent('ArenaLab')
local function run()
    local n = tonumber(os.getenv('ARENA_SIZE'))
    local mode = n .. 'v' .. n
    local names = {'Leaf', 'Pond', 'Mist', 'Sky', 'Moon', 'Fern'}
    local players, home, opt = {}, {}, {}
    local s = ChaosArena
    local function check(ok, name)
        if not ok then error('ARENA_FAIL ' .. mode .. ' ' .. name) end
    end
    local function hit(a, b, amount)
        local hp = b:getHealth()
        doTargetCombat(a,b,COMBAT_PHYSICALDAMAGE,-amount,-amount,CONST_ME_NONE,ORIGIN_MELEE)
        return hp - b:getHealth()
    end
    local function spell(a,b)
        local hp=b:getHealth()
        ChaosSpell.damageTarget(a,b,COMBAT_FIREDAMAGE,200,200,CONST_ME_NONE)
        return hp-b:getHealth()
    end
    for i = 1, 2*n do
        local p = assert(Player(names[i]))
        players[i], home[i], opt[i] = p, p:getPosition(), i%2 == 0
        p:setStorageValue(7103330, opt[i] and 1 or 0)
        check(Tile(home[i]):hasFlag(TILESTATE_PROTECTIONZONE),'lobby')
    end
    local a,b = players[1],players[n+1]
    for _,leader in ipairs({1,n+1}) do
        if n > 1 then
            local party = assert(Party(players[leader]))
            for i=leader+1,leader+n-1 do
                party:addInvite(players[i])
                check(party:addMember(players[i]), 'join party')
            end
        end
        check(s.join(players[leader], mode),'join queue')
    end
    print('ARENA_QUEUE',mode, #s.queue)
    local counted, attacked, done, match
    local function poll()
        local m=s.matchOf[a:getId()]
        if m and m.phase=='countdown' and not counted then
            match=m
            check(hit(a,b,200)==0,'early damage')
            check(spell(a,b)==0,'early spell')
            for _,p in ipairs(players) do
                check(s.isInside(p) and s.matchOf[p:getId()]==m and not s.isQueued(p),'entry')
            end
            print('ARENA_COUNTDOWN',mode,m.id,#m.order,ChaosPvpOptIn.place(a))
            counted=true
        elseif m and m.phase=='fight' and not attacked then
            check(counted,'countdown')
            if n>1 then check(hit(a,players[2],200)==0,'ally damage') end
            local amount=hit(a,b,200)
            print('ARENA_FIGHT',mode,amount)
            check(amount>0,'foe damage')
            check(spell(a,b)>0,'foe spell')
            for i=n+1,2*n do
                local target=players[i]
                hit(a,target,100000)
                check(target:getHealth()>0 and m.players[target:getId()].defeated,'defeat')
            end
            attacked=true
        elseif m and m.phase=='done' and not done then
            check(attacked and m.winner==m.players[a:getId()].team,'winner')
            print('ARENA_RESULT',mode,m.winner)
            done=true
        elseif not m and done then
            for i,p in ipairs(players) do
                check(p:getPosition()==home[i], 'home '..i)
                check(not s.isInside(p) and not s.isQueued(p),'state '..i)
                check(ChaosPvpOptIn.isOn(p)==opt[i],'choice '..i)
                check(p:getHealth()==p:getMaxHealth(),'health '..i)
                check(not p:isPzLocked() and not p:hasCondition(CONDITION_INFIGHT),'lock '..i)
                check(p:getSkull()==SKULL_NONE,'skull '..i)
            end
            check(not s.matches[match.slot],'slot release')
            a:teleportTo(Position(1003,1007,7))
            b:teleportTo(Position(1004,1007,7))
            check(hit(a,b,200)==0,'post-match damage')
            check(spell(a,b)==0,'post-match spell')
            print('ARENA_DONE',mode,2*n)
            return
        end
        addEvent(poll,200)
    end
    poll()
end
function start.onStartup()
    addEvent(run,900)
    return true
end
start:register()