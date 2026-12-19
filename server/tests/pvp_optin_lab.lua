-- F4, only in a disposable engine. See server/README.md, PvP by choice.
-- Never install on a game world. The fixture changes character state and creates fields.
ChaosPassiveCache=ChaosPassiveCache or {}
local direct,area,fire=Combat(),Combat(),Combat()
for _,c in ipairs({direct,area}) do
 c:setParameter(COMBAT_PARAM_TYPE,COMBAT_PHYSICALDAMAGE)
 c:setFormula(COMBAT_FORMULA_DAMAGE,-200,0,-200,0)
end
area:setArea(createCombatArea({{0,1,0},{1,3,1},{0,1,0}}))
fire:setParameter(COMBAT_PARAM_CREATEITEM,1492)
local startup=GlobalEvent('F4')
local effects=0
local watch=CreatureEvent('F4Watch')
function watch.onHealthChange(creature,attacker,p,t,s,u) effects=effects+1; return p,t,s,u end
watch:register()
local function run()
 local a,b=Player('Leaf'),Player('Pond')
 assert(a and b and ChaosPvpOptIn.enabled() and #Game.getPlayers()==2)
 local pvp=Game.getWorldType()==WORLD_TYPE_PVP
 assert(pvp or Game.getWorldType()==WORLD_TYPE_NO_PVP)
 local failures=0
 local function check(label,ok)
  if not ok then failures=failures+1; print('F4_FAIL',label) end
 end
 local home=b:getPosition()
 local function flags(x,y)
  a:setStorageValue(7103330,x); b:setStorageValue(7103330,y)
 end
 local function hit(tag,caster,target,mode)
  local old=target:getHealth()
  if mode=='raw' then doTargetCombat(caster,target,COMBAT_PHYSICALDAMAGE,-200,-200,CONST_ME_NONE,ORIGIN_MELEE)
  elseif mode=='area' then area:execute(caster,Variant(target:getPosition()))
  else direct:execute(caster,Variant(target:getId())) end
  return old-target:getHealth()
 end
 print('F4_BEGIN',Game.getWorldType(),ChaosPvpOptIn.enabled(),a:getLevel(),b:getLevel(),a:hasSecureMode(),b:hasSecureMode())
 local summon=assert(Game.createMonster('Wisp',Position(1002,1005,7),false,true)); summon:setMaster(a)
 local pet=assert(Game.createMonster('Wisp',Position(1005,1005,7),false,true)); pet:setMaster(b)
 local function field(i)
  local pos=Position(1006+i,1007,7)
  fire:execute(a,Variant(pos)); return pos
 end
 local function step(pos)
  local old=b:getHealth(); assert(b:teleportTo(pos)); local lost=old-b:getHealth()
  b:removeCondition(CONDITION_FIRE); b:teleportTo(home); return lost
 end
 local wild=assert(Game.createMonster('Wisp',Position(1004,1007,7),false,true))
 b:registerEvent('F4Watch'); flags(1,1)
 local aged={}
 for i=0,3 do aged[i]=field(i+5) end
 local afterLogout=field(9)
 addEvent(function()
 for i=0,3 do
  flags(math.floor(i/2),i%2)
  local lost=step(aged[i])
  print('F4_OLD',i,lost)
  check('aged field '..i,lost==(pvp and i==3 and 20 or 0))
 end
 for i=0,3 do
  local x,y=math.floor(i/2),i%2; flags(x,y)
  local w=wild:getHealth()
  local allowed=pvp and i==3
  local row={hit('direct',a,b),hit('area',a,b,'area'),hit('summon',summon,b),hit('pet',a,pet),
             hit('raw',a,b,'raw'),step(field(i)),hit('pair',summon,pet)}
  print('F4_ROW',i,table.concat(row,','),w-wild:getHealth())
  for j,amount in ipairs({100,100,200,200,100,10,200}) do
   check('row '..i..' column '..j,row[j]==(allowed and amount or 0))
  end
  check('wild in area',w-wild:getHealth()==200)
  b:setMaxMana(2000); b:addMana(2000); b:setMaxEnergyShield(500); b:setEnergyShield(500)
  effects=0; local h=b:getHealth(); local m=b:getMana(); local e=b:getEnergyShield()
  doTargetCombat(a,b,COMBAT_PHYSICALDAMAGE,-200,-200,CONST_ME_NONE,ORIGIN_CONDITION)
  doTargetCombat(a,b,COMBAT_MANADRAIN,-200,-200,CONST_ME_NONE,ORIGIN_SPELL)
  print('F4_SHIELD',i,h,b:getHealth(),m,b:getMana(),e,b:getEnergyShield(),effects)
  check('shield '..i,h==b:getHealth() and m-b:getMana()==(allowed and 200 or 0)
    and e-b:getEnergyShield()==(allowed and 100 or 0) and effects==(allowed and 1 or 0))
  b:setEnergyShield(0); b:setMaxEnergyShield(0)
 end
 ChaosPassiveCache=ChaosPassiveCache or {}; ChaosPassiveCache[b:getId()]={ksThorns=true}; b:registerEvent('ChaosKeystones')
 for i=0,3 do
  addEvent(function()
   flags(math.floor(i/2),i%2); local old=a:getHealth(); local lost=hit('raw',a,b,'raw')
   addEvent(function()
    print('F4_THORNS',i,lost,old-a:getHealth())
    check('thorns '..i,old-a:getHealth()==(pvp and i==3 and 15 or 0))
   end,180)
  end,300+400*i)
 end
 addEvent(function()
  flags(0,0); ChaosPassiveCache[b:getId()]=nil
  check('wild PvE',hit('wild',wild,b)==200 and hit('wild',a,wild)==200)
  local prev=b:getHealth(); doTargetCombat(a,b,COMBAT_HEALING,100,100,CONST_ME_NONE); print('F4_HEAL',b:getHealth()-prev)
  check('healing',b:getHealth()-prev==100)
  hit('wild',wild,a); local leech=Condition(CONDITION_ATTRIBUTES); leech:setParameter(CONDITION_PARAM_TICKS,10000); leech:setParameter(CONDITION_PARAM_SPECIALSKILL_LIFELEECHCHANCE,100); leech:setParameter(CONDITION_PARAM_SPECIALSKILL_LIFELEECHAMOUNT,25); a:addCondition(leech)
  local hp=a:getHealth(); local loss=hit('pve',a,wild); print('F4_LEECH',loss,a:getHealth()-hp)
  assert(a:teleportTo(Position(1003,1015,7))); assert(b:teleportTo(Position(1004,1015,7)))
  check('leech',loss==200 and a:getHealth()-hp==50)
  check('arena',ChaosPvpOptIn.place(a) and hit('arena',a,b)==100 and hit('raw',a,b,'raw')==100)
  a:teleportTo(Position(1003,1006,7)); b:teleportTo(home); flags(1,1)
  local dot=Condition(CONDITION_FIRE); dot:setParameter(CONDITION_PARAM_OWNER,a:getId()); dot:addDamage(5,1000,-20)
  local before=b:getHealth(); b:addCondition(dot)
  addEvent(function()
   local during=b:getHealth(); flags(0,1)
   addEvent(function()
    print('F4_TICK',before-during,during-b:getHealth())
    check('tick',during==b:getHealth() and ((before>during)==pvp))
    b:removeCondition(CONDITION_FIRE)
    flags(1,1)
    local poison=Condition(CONDITION_POISON)
    poison:setParameter(CONDITION_PARAM_OWNER,a:getId())
    poison:addDamage(6,1000,-20)
    b:addCondition(poison)
    local start=b:getHealth()
    addEvent(function()
     local hp=b:getHealth()
     check('poison before logout',(start>hp)==pvp)
     a:remove()
     addEvent(function()
      check('source gone',not Player('Leaf'))
      local poisonLoss=hp-b:getHealth()
      local fieldLoss=step(afterLogout)
      print('F4_LOGOUT',start-hp,poisonLoss,fieldLoss)
      check('logout',poisonLoss==0 and fieldLoss==0)
      print('F4_DONE',failures)
     end,1700)
    end,1700)
   end,2200)
  end,2200)
 end,2300)
 end,5600)
end
function startup.onStartup() addEvent(run,800); return true end
startup:register()