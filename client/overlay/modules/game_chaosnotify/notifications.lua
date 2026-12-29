-- Sistema de Notificações Moderno para TFS 1.3 / OTClient - VERSÃO CORRIGIDA
-- CORREÇÕES: Party invite notifications integradas ao sistema de catacomb + POPUPS CORRIGIDOS
local function tr(s, ...) local g = (rawget(_G, 'tr') or (rawget(_G, 'ChaosLocale') or {}).tr) if g then return g(s, ...) end if select('#', ...) > 0 then return string.format(s, ...) end return s end -- i18n (client_chaos_locale)

local opcode = 79
local notificationQueue = {}
local activeNotifications = {}
local pinnedNotifications = {}
local maxPinnedNotifications = 1
local notificationDuration = 30000 -- 30 segundos para convites
local isInitialized = false
-- Tipos de notificação com configurações melhoradas + CATACOMB
-- the look of each type (plate tone and title colour) is a kit token: notifyview.lua V.tone (UI revamp batch 1)
local NOTIFICATION_TYPES = {
    GM_BROADCAST = {
        icon = "images/toast/announce.png",
        title = "GAMEMASTER NOTIFICATION",
        duration = 30000, -- 10 segundos
    },
    TASK_COMPLETE = {
        icon = "images/toast/task.png",
        title = "TASK COMPLETED",
        duration = 10000, -- 10 segundos
    },
    BATTLE_PASS = {
        icon = "images/toast/season_pass.png",
        title = "BATTLE PASS REWARD",
        duration = 10000, -- 10 segundos
    },
    PARTY_INVITE = {
        icon = "images/toast/party_invite.png",
        title = "PARTY INVITATION",
        duration = 30000, -- 30 segundos
    },
    BOUNTY = {
        icon = "images/toast/bounty.png",
        title = "BOUNTY BOARD",
        duration = 8000,
    },
    NEW_PLAYER = {
        icon = "images/toast/new_player.png",
        title = "NEW ADVENTURER",
        duration = 12000,
    },
    -- bestiary and kill tasks (server data/scripts/chaos/bestiary.lua): new stages, completed tasks
    BESTIARY = {
        icon = "images/toast/bestiary.png",
        title = "BESTIARY",
        duration = 7000,
    },
    -- achievements (server data/scripts/chaos/achievements.lua): one toast per unlock (name, points, title, reward), one
    -- summary for the unlocks of the login check; the reward track and class unlocks
    ACHIEVEMENT = {
        icon = "/images/chaos/topbutton_ranking",
        title = "ACHIEVEMENT UNLOCKED",
        duration = 8000,
    },
    -- ascension quest (server data/scripts/chaos/ascension_quest.lua): Proof, Trial and the ascension itself
    ASCENSION = {
        icon = "images/toast/ascension.png",
        title = "ASCENSION",
        duration = 10000,
    },
    -- a Vocation Trial is open to the player (client game_passivetree/trials.lua, O559): once for every new availability
    TRIAL = {
        icon = "images/toast/ascension.png",
        title = "TRIAL OPEN",
        duration = 10000,
    },
    -- invasions and world events (server data/scripts/chaos/invasion.lua, worldevents.lua): warnings, waves, the end
    -- the market (server data/scripts/chaos/market.lua): a sale, a purchase, items and gold delivered
    MARKET = {
        icon = "images/toast/market.png",
        title = "MARKET",
        duration = 9000,
    },
    -- a listing of the player sold (server market.lua, orbexchange.lua; kind "sale"): item, price, fee and proceeds, or
    -- "While you were away: 3 items sold for 4.2M gold: ..." at login
    SALE = {
        icon = "images/toast/market.png",
        title = "ITEM SOLD",
        duration = 12000,
    },
    INVASION = {
        icon = "images/toast/invasion.png",
        title = "INVASION",
        duration = 9000,
    },
    -- world events (server data/scripts/chaos/worldevents.lua): the Wandering Merchant moves, a Chaos Storm, a Golden Hour
    WORLD_EVENT = {
        icon = "images/toast/announce.png",
        title = "WORLD EVENT",
        duration = 9000,
    },
    -- Realm War (server data/scripts/chaos/realmwar.lua, O864; game_realmwar): a zone near its flip, a flip, a realm
    -- boss, the week's result
    REALM_WAR = {
        icon = "images/toast/announce.png",
        title = tr("REALM WAR"),
        duration = 9000,
    },
    -- the level band of a campaign zone the character is below (server campaign.lua, owner 2026-12-15): informative,
    -- so it waits its turn and under an open window like any ordinary toast (never the urgent danger slot)
    LEVEL_HINT = {
        icon = "images/toast/announce.png",
        title = tr("CAUTION"),
        duration = 8000,
    },
    -- the first corpse that kept loot (server data/scripts/chaos/lootfilter.lua, O1309): once a character, time to read three lines
    LOOT_HINT = {
        icon = "images/toast/announce.png",
        title = tr("LOOT ON THE CORPSE"),
        duration = 10000,
    },
    -- Cursed Chest (server data/scripts/chaos/cursedchest.lua, O244): the chest rises, the hordes, the loot
    CURSED_CHEST = {
        icon = "images/toast/invasion.png",
        title = "CURSED CHEST",
        duration = 9000,
    },
    -- Weekly Chest (server data/scripts/chaos/weeklychest.lua, O261): the chest opens, the bonus roll
    WEEKLY_CHEST = {
        icon = "images/toast/task.png",
        title = "WEEKLY CHEST",
        duration = 9000,
    },
    -- level milestones (server data/scripts/chaos/milestones.lua, O378): every 100 levels from 800 to 2200
    MILESTONE = {
        icon = "images/toast/ascension.png",
        title = "LEVEL MILESTONE",
        duration = 10000,
    },
    -- a card new to the Deck of Cards (server data/scripts/chaos/cards.lua, O570)
    NEW_CARD = {
        icon = "images/toast/season_pass.png",
        title = "NEW CARD",
        duration = 7000,
    },
    -- an instance's time runs out soon (server data/scripts/chaos/instance_limits.lua): "Floor 57: 1 minute left",
    -- "Infinity Tower: Whole run: 1 minute left" (O484), a rift, an arena, a boss room
    TIME_LEFT = {
        icon = "images/toast/pact.png",
        title = "TIME LEFT",
        duration = 8000,
    },
    -- the waiting line of an instance: a place is free now (server instance_limits.lua)
    YOUR_TURN = {
        icon = "images/toast/announce.png",
        title = "YOUR TURN",
        duration = 9000,
    },
    -- season pass (server data/scripts/chaos/seasonpass.lua): tier up, challenge done, premium and packs
    SEASON_PASS = {
        icon = "images/toast/season_pass.png",
        title = "SEASON PASS",
        duration = 9000,
    },
    -- Chaos Pact (server data/scripts/chaos/pact.lua, O317): the Pact (or the Pacto Completo) ends in 3 days / 1 day
    PACT = {
        icon = "images/toast/pact.png",
        title = "CHAOS PACT",
        duration = 12000,
    },
    -- Seasonal Journey (server data/scripts/chaos/season_journey.lua): an objective done, a chapter complete
    JOURNEY = {
        icon = "images/toast/journey.png",
        title = "SEASONAL JOURNEY",
        duration = 8000,
    },
    -- boss passive points (server data/scripts/chaos/bosspoints.lua): first kill of a major boss, +1 passive point
    BOSS_POINT = {
        icon = "images/toast/boss_point.png",
        title = "BOSS PASSIVE POINT",
        duration = 10000,
    },
    -- automatic screenshots (game_chaosshots, O411): where the picture went
    SCREENSHOT = {
        icon = "images/toast/announce.png",
        title = tr("SCREENSHOT"),
        duration = 5000,
    },
    CATACOMB_FREE = {
        icon = "images/toast/catacomb_invite.png",
        title = "CATACOMB AVAILABLE",
        duration = 30000, -- 30 segundos
    },
    -- spell quests (server data/scripts/chaos/spellquest.lua): hunt complete and new line spell unlocked
    SPELL_QUEST = {
        icon = "images/toast/announce.png",
        title = "SPELL UNLOCKED",
        duration = 9000,
    }
}


-- Função para verificar se widget é válido
local function isWidgetValid(widget)
    if not widget then return false end
    
    local success, result = pcall(function()
        return widget:getId() ~= nil
    end)
    
    return success and result
end

-- A single slot in the toast strip top right (ChaosNotifyView.toastPlace, UI audit 2026-12-16: the top-centre slot
-- covered the title rows and close buttons of the windows), clear of the menu and independent of the side panels.
function repositionNotifications()
    local entry = pinnedNotifications[1] or activeNotifications[1]
    if not entry or not isWidgetValid(entry.widget) then return end
    local root = g_ui.getRootWidget()
    local bar = root:recursiveGetChildById('chaosMenuBar')
    local bottom
    if bar and bar:isVisible() then
        local r = bar:getRect()
        bottom = r.y + r.height
    end
    local mm = modules.game_minimap
    local mini = mm and rawget(mm, 'minimapWindow')
    local miniRect = nil
    if mini and isWidgetValid(mini) and mini:isVisible() then miniRect = mini:getRect() end
    local right, top = ChaosNotifyView.toastPlace(root:getRect(), miniRect, bottom)
    local side = modules.game_sidepanel
    local fixed = side and side.rect and side.rect()
    if fixed then right, top = ChaosNotifyView.toastBeside(root:getRect(), fixed) end
    entry.widget:setMarginRight(right)
    entry.widget:setMarginTop(top)
    entry.widget:raise()
end

-- Função para processar fila de notificações
local function processNotificationQueue()
    if #notificationQueue == 0 then return end
    
    local slot = findFreeNotificationSlot()
    if not slot then return end
    
    local notificationData = table.remove(notificationQueue, 1)
    if notificationData then
        showNotification(notificationData, slot)
    end
end

-- Função para animar saída da notificação
-- Retire synchronously so the old timer or a second close cannot evict its successor.
local function animateNotificationOut(entry, slot, isPinned)
    local list = isPinned and pinnedNotifications or activeNotifications
    if not entry or list[slot] ~= entry then return end
    list[slot] = nil
    if isWidgetValid(entry.widget) then entry.widget:destroy() end
    processNotificationQueue()
end

-- Função para inicializar o módulo
function init()
    if isInitialized then
        return
    end
    
    -- Conectar eventos do jogo
    connect(g_game, {
        onGameStart = onGameStart,
        onGameEnd = onGameEnd
    })
    -- the toast styles on the kit (notifications.otui: plate, icon well, title, text, close, timer, answer buttons)
    pcall(function() g_ui.importStyle('notifications') end)

    -- Registrar opcode
    if ProtocolGame and ProtocolGame.registerExtendedOpcode then
        ProtocolGame.registerExtendedOpcode(opcode, onExtendedOpcode)
    end
    
    isInitialized = true
end

-- Função para finalizar o módulo
function terminate()
    if not isInitialized then return end
    
    -- Esconder todas as notificações
    hideAllNotifications()
    
    -- Desconectar eventos
    disconnect(g_game, {
        onGameStart = onGameStart,
        onGameEnd = onGameEnd
    })
    
    -- Desregistrar opcode
    if ProtocolGame and ProtocolGame.unregisterExtendedOpcode then
        ProtocolGame.unregisterExtendedOpcode(opcode)
    end
    
    -- Limpar variáveis
    notificationQueue = {}
    activeNotifications = {}
    pinnedNotifications = {}
    isInitialized = false
end

-- Função chamada quando o jogo inicia
function onGameStart()
    hideAllNotifications()
end

-- Função chamada quando o jogo termina
function onGameEnd()
    hideAllNotifications()
end

-- Função para esconder todas as notificações
function hideAllNotifications()
    notificationQueue = {}
    
    -- Remover todas as notificações ativas
    for slot, data in pairs(activeNotifications) do
        if data and data.widget then
            pcall(function()
                data.widget:destroy()
            end)
        end
    end
    activeNotifications = {}
    
    -- Remover todas as notificações fixadas
    for slot, data in pairs(pinnedNotifications) do
        if data and data.widget then
            pcall(function()
                data.widget:destroy()
            end)
        end
    end
    pinnedNotifications = {}
end

-- the answer buttons of the invitation toasts: the kit primary (yes) and secondary (no) buttons (notifications.otui
-- ChaosToastAccept / ChaosToastDecline). kind 'yes' (Accept, Start) sits left of the middle of the text column,
-- 'no' (Decline, Cancel) right of it; 80 x 24 (phone: the kit's 120 x 32), ANSWER_GAP apart
local ANSWER_W, ANSWER_GAP, ANSWER_BOTTOM = 80, 12, 33
local TEXT_LEFT, TEXT_RIGHT, TOAST_W = 80, 30, 340 -- the message label's margins and the toast width
local REFIT_MS = { 100, 400 } -- measure the wrapped message again after the first draws (createCompactNotification)

local function createAnswerButton(parent, kind, id, text)
    local style = kind == 'yes' and 'ChaosToastAccept' or 'ChaosToastDecline'
    local ok, button = pcall(g_ui.createWidget, style, parent)
    if not ok or not button then
        return nil
    end
    pcall(function()
        local mid = TEXT_LEFT + math.floor((TOAST_W - TEXT_LEFT - TEXT_RIGHT) / 2)
        local width = button:getWidth() > 0 and button:getWidth() or ANSWER_W
        button:setId(id)
        button:setText(text)
        button:setMarginBottom(ANSWER_BOTTOM)
        button:addAnchor(AnchorBottom, 'parent', AnchorBottom)
        if kind == 'yes' then
            button:setMarginLeft(math.max(4, mid - math.floor(ANSWER_GAP / 2) - width))
            button:addAnchor(AnchorLeft, 'parent', AnchorLeft)
        else
            button:setMarginRight(math.max(4, TOAST_W - mid - math.ceil(ANSWER_GAP / 2) - width))
            button:addAnchor(AnchorRight, 'parent', AnchorRight)
        end
    end)
    return button
end

-- FUNÇÃO CORRIGIDA: Criar notificação com botões para party invite e catacomb free
local function createCompactNotification(data, isPinned)
    local gameRootPanel = modules.game_interface.getRootPanel()
    if not gameRootPanel then
        return nil
    end
    
    -- Criar painel principal da notificação
    -- the toast lives on the root widget, above the windows (UI tour 2026-12-10: a toast in the game panel stayed behind
    -- every window, the "New Adventurer" toast half hidden by the Spellbook); client_chaos_screenfit raises the widgets
    -- marked chaosTopLayer again after it raises a window
    local layer = ChaosNotifyView.toastParent(g_ui.getRootWidget(), gameRootPanel)
    -- the game panel keeps the keyboard focus (walk keys): ChaosNotifyView.keepFocus, Discord bug 4
    local notification = ChaosNotifyView.keepFocus(layer, function()
        local w = g_ui.createWidget('ChaosNotifyToast', layer)
        if w then pcall(function() w:setFocusable(false) end) end
        return w
    end, ActiveFocusReason)
    if not notification then
        return nil
    end
    notification.chaosTopLayer = true
    
    -- Variáveis de controle de pause
    local isPaused = false
    local pauseStartTime = 0
    local totalPausedTime = 0
    
    -- Altura maior para notificações com botões
    local notificationHeight = ChaosNotifyView.heightOf(data.notificationType)
    
    -- Configurar o painel principal
    pcall(function()
        notification:setId('notificationPanel')
        notification:setSize({width = TOAST_W, height = notificationHeight})
        notification:setImageClip(ChaosNotifyView.tone(data.notificationType).clip)
        notification:setVisible(true)
        notification:raise()
        notification:addAnchor(AnchorTop, 'parent', AnchorTop)
        notification:addAnchor(AnchorRight, 'parent', AnchorRight)
        notification:setFocusable(false)
    end)
    
    -- Criar container do ícone (esquerda)
    local iconContainer = g_ui.createWidget('ChaosNotifyIconWell', notification)
    if iconContainer then
        pcall(function()
            iconContainer:setId('iconContainer')
            iconContainer:setMarginLeft(12)
            iconContainer:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            iconContainer:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
        end)
        
        -- Criar ícone do módulo
        local moduleIcon = g_ui.createWidget('UIWidget', iconContainer)
        if moduleIcon then
            pcall(function()
                moduleIcon:setId('moduleIcon')
                moduleIcon:setSize({width = 48, height = 48})
                moduleIcon:setImageSource(data.icon or 'images/toast/announce.png')
                moduleIcon:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
                moduleIcon:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
            end)
        end
        
        -- CRIAR LOOKTYPE SOBREPOSTO (APENAS PARA TASKS DE MONSTRO)
        if data.monsterLookType then
            local monsterOutfit = g_ui.createWidget('UICreature', iconContainer)
            if monsterOutfit then
                pcall(function()
                    monsterOutfit:setId('monsterOutfit')
                    monsterOutfit:setSize({width = 48, height = 48})
                    monsterOutfit:setOutfit({type = data.monsterLookType}) -- the engine reads "type"
                    monsterOutfit:addAnchor(AnchorHorizontalCenter, 'parent', AnchorHorizontalCenter)
                    monsterOutfit:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
                end)
            end
        end
    end
    
    -- Criar botão de fechar (topo direito)
    local closeButton = g_ui.createWidget('ChaosNotifyClose', notification)
    if closeButton then
        pcall(function()
            closeButton:setId('closeButton')
            closeButton:setTooltip(tr("Close notification"))
            closeButton:setMarginTop(4)
            closeButton:setMarginRight(4)
            closeButton:addAnchor(AnchorTop, 'parent', AnchorTop)
            closeButton:addAnchor(AnchorRight, 'parent', AnchorRight)
        end)
        
        -- Função de fechar
        closeButton.onClick = function()
            -- Encontrar e remover a notificação das ativas
            for slot, notifData in pairs(activeNotifications) do
                if notifData.widget == notification then
                    animateNotificationOut(notifData, slot, false)
                    return
                end
            end
            
            -- Encontrar e remover a notificação das fixadas
            for slot, notifData in pairs(pinnedNotifications) do
                if notifData.widget == notification then
                    animateNotificationOut(notifData, slot, true)
                    return
                end
            end
        end
    end
    
    -- Criar título principal
    local titleLabel = g_ui.createWidget('ChaosNotifyTitle', notification)
    if titleLabel then
        pcall(function()
            titleLabel:setId('titleLabel')
            titleLabel:setText(data.title or tr('NOTIFICATION'))
            titleLabel:setColor(ChaosNotifyView.tone(data.notificationType).color)
            titleLabel:setMarginLeft(80)
            titleLabel:setMarginTop(8)
            titleLabel:setMarginRight(30)
            titleLabel:addAnchor(AnchorTop, 'parent', AnchorTop)
            titleLabel:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            titleLabel:addAnchor(AnchorRight, 'parent', AnchorRight)
        end)
    end
    
    -- Criar texto da mensagem
    local setMessage = nil -- a merged toast takes a new text (F49: ChaosNotifyView.admit 'shown')
    local messageLabel = g_ui.createWidget('ChaosNotifyText', notification)
    if messageLabel then
        pcall(function()
            messageLabel:setId('messageLabel')
            messageLabel:setText(data.message or tr('Notification message'))
            -- the toast grows to the wrapped text (ChaosNotifyView.heightFor): measure it at the label's width
            local message = data.message or tr('Notification message')
            messageLabel:setSize({width = TOAST_W - TEXT_LEFT - TEXT_RIGHT, height = 1})
            messageLabel:setText(message)
            local compact = ChaosNotifyView.isCompact(data.notificationType)
            -- a compact label is as tall as its lines: drawn from the top, so no line is halved before the first measure
            if compact then messageLabel:setTextAlign(AlignTopLeft) end
            local function fit()
                messageLabel:setText(message) -- measured whole, also when an earlier pass cut it
                local height, labelHeight, cut
                if compact then
                    local okLine, line = pcall(function() return messageLabel:getFont():getGlyphsSize().height end)
                    height, labelHeight, cut = ChaosNotifyView.compactHeightFor(messageLabel:getTextSize().height,
                        okLine and tonumber(line) or 14)
                else
                    height, labelHeight, cut = ChaosNotifyView.heightFor(data.notificationType,
                        messageLabel:getTextSize().height)
                end
                local changed = notification.toastHeight ~= nil and notification.toastHeight ~= height
                notification:setHeight(height)
                notification.toastHeight = height
                messageLabel:setHeight(labelHeight)
                if cut then
                    messageLabel:setText(ChaosNotifyView.cutText(message, function(text)
                        messageLabel:setText(text)
                        return messageLabel:getTextSize().height <= labelHeight
                    end))
                end
                messageLabel:setTooltip(cut and message or '')
                return changed
            end
            fit()
            -- the wrapped text size is known only once the label is laid out and drawn (live check 2026-10-31: 14 px,
            -- one line, at creation; 70 px, five lines, 300 ms later), so measure again then and restack if it grew
            local function refitLater()
                for _, delay in ipairs(REFIT_MS) do
                    scheduleEvent(function()
                        if isWidgetValid(notification) and isWidgetValid(messageLabel) and fit() then
                            repositionNotifications()
                        end
                    end, delay)
                end
            end
            refitLater()
            setMessage = function(text)
                if not (isWidgetValid(notification) and isWidgetValid(messageLabel)) then return end
                message = text
                messageLabel:setText(text)
                if fit() then repositionNotifications() end
                refitLater()
            end
            messageLabel:setMarginLeft(80)
            messageLabel:setMarginTop(28)
            messageLabel:setMarginRight(30)
            messageLabel:addAnchor(AnchorTop, 'parent', AnchorTop)
            messageLabel:addAnchor(AnchorLeft, 'parent', AnchorLeft)
            messageLabel:addAnchor(AnchorRight, 'parent', AnchorRight)
        end)
    end
    
    -- NOVO: Criar botões para party invite
    if data.notificationType == "PARTY_INVITE" and data.inviteData then
        -- Botão Aceitar
        local acceptButton = createAnswerButton(notification, 'yes', 'acceptButton', tr('Accept'))
        if acceptButton then
            acceptButton.onClick = function()
                -- CRÍTICO: Aceitar convite de party usando sistema customizado integrado
                if g_game and g_game.getLocalPlayer then
                    local localPlayer = g_game.getLocalPlayer()
                    if localPlayer then
                        local success, result = pcall(function()
                            -- CORRIGIDO: Enviar comando para servidor aceitar party customizada
                            g_game.getProtocolGame():sendExtendedOpcode(151, "accept_invite|" .. data.inviteData.inviterName)
                        end)
                        if not success then

                        end
                    end
                end
                
                -- Fechar notificação
                for slot, notifData in pairs(activeNotifications) do
                    if notifData.widget == notification then
                        animateNotificationOut(notifData, slot, false)
                        return
                    end
                end
            end
        end
        
        -- Botão Recusar
        local declineButton = createAnswerButton(notification, 'no', 'declineButton', tr('Decline'))
        if declineButton then
            declineButton.onClick = function()
                -- CRÍTICO: Recusar convite de party usando sistema customizado integrado
                if g_game and g_game.getLocalPlayer then
                    local localPlayer = g_game.getLocalPlayer()
                    if localPlayer then
                        local success, result = pcall(function()
                            -- CORRIGIDO: Enviar comando para servidor recusar party customizada
                            g_game.getProtocolGame():sendExtendedOpcode(151, "decline_invite|" .. data.inviteData.inviterName)
                        end)
                        if not success then

                        end
                    end
                end
                
                -- Fechar notificação
                for slot, notifData in pairs(activeNotifications) do
                    if notifData.widget == notification then
                        animateNotificationOut(notifData, slot, false)
                        return
                    end
                end
            end
        end
    end
    
    -- NOVO: Criar botões para catacomb free
    if data.notificationType == "CATACOMB_FREE" and data.catacombData then
        -- Botão Start
        local startButton = createAnswerButton(notification, 'yes', 'startButton', tr('Begin'))
        if startButton then
            startButton.onClick = function()
                -- Verificar se está em PZ antes de iniciar
                local localPlayer = g_game.getLocalPlayer()
                if localPlayer then
                    local inPz = false
                    if PlayerStates and PlayerStates.Pz and localPlayer.hasState then
                        local okPz, resPz = pcall(localPlayer.hasState, localPlayer, PlayerStates.Pz)
                        inPz = okPz and resPz == true
                    elseif localPlayer.getStates and bit and bit.band then
                        local okSt, states = pcall(localPlayer.getStates, localPlayer)
                        inPz = okSt and type(states) == 'number' and bit.band(states, 16384) ~= 0
                    end
                    if inPz then
                        -- Iniciar catacomb automaticamente
                        if g_game and g_game.getProtocolGame then
                            local success, result = pcall(function()
                                local message = string.format("start_catacomb|solo|%s|%s",  -- i18n-ok: not UI text
                                    data.catacombData.level, data.catacombData.element)
                                g_game.getProtocolGame():sendExtendedOpcode(151, message)
                            end)
                            if not success then

                            end
                        end
                    else

                    end
                end
                
                -- Fechar notificação
                for slot, notifData in pairs(activeNotifications) do
                    if notifData.widget == notification then
                        animateNotificationOut(notifData, slot, false)
                        return
                    end
                end
            end
        end
        
        -- Botão Cancel
        local cancelButton = createAnswerButton(notification, 'no', 'cancelButton', tr('Cancel'))
        if cancelButton then
            cancelButton.onClick = function()
                -- Remover da fila
                if g_game and g_game.getProtocolGame then
                    local success, result = pcall(function()
                        g_game.getProtocolGame():sendExtendedOpcode(152, "leave_queue")
                    end)
                    if not success then

                    end
                end
                
                -- Fechar notificação
                for slot, notifData in pairs(activeNotifications) do
                    if notifData.widget == notification then
                        animateNotificationOut(notifData, slot, false)
                        return
                    end
                end
            end
        end
    end
    
    -- Criar barra de tempo - apenas para notificações temporárias
    local timerBarContainer = nil
    local timerBarFill = nil
    local timerLabel = nil
    
    if not isPinned then
        timerBarContainer = g_ui.createWidget('ChaosNotifyTimer', notification)
        if timerBarContainer then
            pcall(function()
                timerBarContainer:setId('timerBarContainer')
                timerBarContainer:setMarginBottom(8)
                timerBarContainer:setMarginLeft(12)
                timerBarContainer:setMarginRight(40)
                timerBarContainer:addAnchor(AnchorBottom, 'parent', AnchorBottom)
                timerBarContainer:addAnchor(AnchorLeft, 'parent', AnchorLeft)
                timerBarContainer:addAnchor(AnchorRight, 'parent', AnchorRight)
            end)
            
            -- Criar preenchimento da barra
            timerBarFill = g_ui.createWidget('ChaosNotifyTimerFill', timerBarContainer)
            if timerBarFill then
                pcall(function()
                    timerBarFill:setId('timerBarFill')
                    timerBarFill:setWidth(TOAST_W - 54)
                    timerBarFill:addAnchor(AnchorLeft, 'parent', AnchorLeft)
                    timerBarFill:addAnchor(AnchorTop, 'parent', AnchorTop)
                    timerBarFill:addAnchor(AnchorBottom, 'parent', AnchorBottom)
                end)
            end
            
            -- Criar label do timer
            -- the seconds left, right of the well (the toast's last 40 px)
            timerLabel = g_ui.createWidget('ChaosNotifyTimerText', timerBarContainer)
            if timerLabel then
                pcall(function()
                    timerLabel:setId('timerLabel')
                    timerLabel:setText('30')
                    timerLabel:setSize({width = 32, height = 12})
                    timerLabel:setMarginLeft(4)
                    timerLabel:addAnchor(AnchorLeft, 'parent', AnchorRight)
                    timerLabel:addAnchor(AnchorVerticalCenter, 'parent', AnchorVerticalCenter)
                end)
            end
        end
    end
    
    -- Sistema de pause
    -- the pause ends with the release of the button, but a release that never reaches this widget (the cursor moved off
    -- it, a button inside took the click) left the toast paused for ever ("clicking the notification freezes it"):
    -- leaving the toast and any release of the left button resume it too
    local function resumeFromPause()
        if not isPaused then return false end
        isPaused = false
        local pauseDuration = g_clock.millis() - pauseStartTime
        totalPausedTime = totalPausedTime + pauseDuration
        return true
    end

    notification.onMousePress = function(widget, mousePos, mouseButton)
        if mouseButton == MouseLeftButton then
            isPaused = true
            pauseStartTime = g_clock.millis()
            return true
        end
        return false
    end
    
    notification.onMouseRelease = function(widget, mousePos, mouseButton)
        if mouseButton == MouseLeftButton then
            return resumeFromPause()
        end
        return false
    end

    notification.onHoverChange = function(widget, hovered)
        if not hovered then
            resumeFromPause()
        end
    end
    
    return {
        widget = notification,
        timerBarFill = timerBarFill,
        timerLabel = timerLabel,
        timerBarContainer = timerBarContainer,
        data = data,
        isPaused = function() return isPaused end,
        getTotalPausedTime = function() return totalPausedTime end,
        setMessage = function(text) if setMessage then setMessage(text) end end
    }
end

-- Função para fixar notificação
function pinNotification(notificationWidget, data)
    if not notificationWidget or not data then return end
    
    -- Verificar se já temos muitas notificações fixadas
    local pinnedCount = 0
    for _ in pairs(pinnedNotifications) do
        pinnedCount = pinnedCount + 1
    end
    
    if pinnedCount >= maxPinnedNotifications then
        return
    end
    
    -- Encontrar slot livre para fixada
    local slot = nil
    for i = 1, maxPinnedNotifications do
        if not pinnedNotifications[i] then
            slot = i
            break
        end
    end
    
    if not slot then return end
    
    -- Remover das notificações temporárias se estiver lá
    for tempSlot, tempData in pairs(activeNotifications) do
        if tempData.widget == notificationWidget then
            activeNotifications[tempSlot] = nil
            break
        end
    end
    
    -- Adicionar às fixadas
    pinnedNotifications[slot] = {
        widget = notificationWidget,
        data = data
    }
    
    -- Remover timer se houver
    local timerBarContainer = notificationWidget:getChildById('timerBarContainer')
    if timerBarContainer then
        pcall(function()
            timerBarContainer:setVisible(false)
        end)
    end
    
    repositionNotifications()
    processNotificationQueue()
end

-- Função para desfixar notificação
function unpinNotification(notificationWidget)
    if not notificationWidget then return end
    
    -- Encontrar e remover das fixadas
    for slot, data in pairs(pinnedNotifications) do
        if data.widget == notificationWidget then
            animateNotificationOut(data, slot, true)
            break
        end
    end
    
    repositionNotifications()
end

-- Função para atualizar timer da notificação
local function updateNotificationTimer(notificationData, timeLeft, totalTime)
    if not notificationData then return end
    
    -- Verificar se está pausado
    if notificationData.isPaused and notificationData.isPaused() then
        return
    end
    
    -- Verificar se os widgets ainda são válidos
    if notificationData.timerBarFill and isWidgetValid(notificationData.timerBarFill) then
        -- Atualizar barra de progresso
        local percentage = timeLeft / totalTime
        local fillWidth = math.floor((TOAST_W - 54) * percentage)
        pcall(function()
            notificationData.timerBarFill:setWidth(fillWidth)
        end)
    end
    
    if notificationData.timerLabel and isWidgetValid(notificationData.timerLabel) then
        -- Atualizar label do timer
        pcall(function()
            notificationData.timerLabel:setText(tostring(math.ceil(timeLeft / 1000)))
        end)
    end
end

-- Função para animar entrada da notificação
function findFreeNotificationSlot()
    if not activeNotifications[1] and not pinnedNotifications[1] then return 1 end
end

-- Função para exibir notificação
-- Keep routine notices out of the way of windows. Time-sensitive prompts
-- and area warnings must still be visible while the player is in a menu.
local immediate = {GM_BROADCAST=true, TIME_LEFT=true, YOUR_TURN=true,
    INVASION=true, PARTY_INVITE=true, CATACOMB_FREE=true}

function showNotification(data, slot)
    if not data or slot ~= 1 or not findFreeNotificationSlot() then
        return 
    end
    
    -- Determinar duração baseada no tipo (usa field 'duration' dentro de NOTIFICATION_TYPES se presente)
    local duration = notificationDuration
    local typeData = NOTIFICATION_TYPES[data.notificationType]
    if typeData and typeData.duration then
        duration = typeData.duration
    end
    
    duration = ChaosNotifyView.durationOf(data.notificationType, data.remaining or duration)
    -- Criar widget da notificação
    local notificationWidget = createCompactNotification(data, false)
    if not notificationWidget then
        return
    end
    
    -- Registrar notificação ativa
    activeNotifications[slot] = {
        widget = notificationWidget.widget,
        timerBarFill = notificationWidget.timerBarFill,
        timerLabel = notificationWidget.timerLabel,
        timerBarContainer = notificationWidget.timerBarContainer,
        startTime = g_clock.millis(),
        shownAt = g_clock.millis(), -- F49: a merge restarts startTime, never this (the merge window counts from here)
        duration = duration,
        data = data,
        isPaused = notificationWidget.isPaused,
        getTotalPausedTime = notificationWidget.getTotalPausedTime,
        setMessage = notificationWidget.setMessage
    }
    
    -- Ajustar label inicial do timer baseado na duração definida
    local timerLabelWidget = notificationWidget and notificationWidget.timerLabel
    if timerLabelWidget and isWidgetValid(timerLabelWidget) then
        pcall(function()
            timerLabelWidget:setText(tostring(math.ceil(duration / 1000)))
        end)
    end

    local entry = activeNotifications[slot]
    repositionNotifications()
    
    -- Timer para considerar pausas
    local function updateTimer()
        if activeNotifications[slot] ~= entry then return end
        
        local currentTime = g_clock.millis()
        if not immediate[data.notificationType] and ChaosRightPanel and ChaosRightPanel.isCovered() then
            if not entry.hiddenAt then
                entry.hiddenAt = currentTime
                entry.widget:hide()
            end
            -- A time-limited invitation cannot wait for a menu to close.
            for i, pending in ipairs(notificationQueue) do
                if immediate[pending.notificationType] then
                    table.remove(notificationQueue, i)
                    data.remaining = math.max(1000, duration - math.max(0, entry.hiddenAt - entry.startTime - entry.getTotalPausedTime()))
                    table.insert(notificationQueue, 1, data)
                    activeNotifications[slot] = nil
                    entry.widget:destroy()
                    showNotification(pending, slot)
                    return
                end
            end
            scheduleEvent(updateTimer, 100)
            return
        elseif entry.hiddenAt then
            entry.startTime = entry.startTime + currentTime - math.max(entry.hiddenAt, entry.startTime)
            entry.hiddenAt = nil
            entry.widget:show()
            repositionNotifications()
        end
        local totalPausedTime = entry.getTotalPausedTime()
        local elapsed = currentTime - activeNotifications[slot].startTime - totalPausedTime
        local timeLeft = duration - elapsed
        
        -- Se está pausado, não decrementar o tempo
        if activeNotifications[slot].isPaused() then
            scheduleEvent(updateTimer, 100)
            return
        end
        
        if timeLeft <= 0 then
            animateNotificationOut(activeNotifications[slot], slot, false)
            return
        end
        
        updateNotificationTimer(activeNotifications[slot], timeLeft, duration)
        scheduleEvent(updateTimer, 100)
    end
    
    updateTimer()
end

-- Area warnings use the very same slot. Interrupt an ordinary message and
-- resume its remaining time afterwards. A newer area supersedes the old one.
function showDanger(message, caution)
    if type(message) ~= 'string' or message == '' then return end
    local entry = activeNotifications[1] or pinnedNotifications[1]
    if entry and not entry.data.areaWarning then
        local paused = entry.getTotalPausedTime and entry.getTotalPausedTime() or 0
        if entry.duration then
            entry.data.remaining = math.max(1000, entry.duration - (math.max(0, (entry.hiddenAt or g_clock.millis()) - entry.startTime) - paused))
        end
        table.insert(notificationQueue, 1, entry.data)
    end
    if entry then
        activeNotifications[1], pinnedNotifications[1] = nil, nil
        if isWidgetValid(entry.widget) then entry.widget:destroy() end
    end
    showNotification({notificationType = 'INVASION', areaWarning = true, remaining = 7000,
        icon = NOTIFICATION_TYPES.INVASION.icon, title = caution and tr('CAUTION') or tr('DANGER'),
        message = message}, 1)
end

-- Função para adicionar notificação à fila
function addNotification(notificationType, message, customIcon, monsterLookType, inviteData, catacombData)
    if not isInitialized then
        return
    end
    
    local typeData = NOTIFICATION_TYPES[notificationType]
    if not typeData then
        return
    end
    -- O401: a phone shows only the toasts that wait for an answer (notifyview.lua showOnPhone)
    if g_app.isMobile and g_app.isMobile() and not ChaosNotifyView.showOnPhone(notificationType) then
        return
    end
    
    local notificationData = {
        notificationType = notificationType,
        icon = customIcon or typeData.icon,
        -- tr() again at the show: the table is built at load, before the language of the session may be set (UI tour of
        -- 2026-12-19: CAUTION in a pt-BR client); a title already translated has no key and stays
        title = tr(typeData.title),
        message = message,
        monsterLookType = monsterLookType,
        inviteData = inviteData,
        catacombData = catacombData
    }
    
    -- Repeated kill progress shares one message. All other messages wait their turn.
    local shown = {}
    for _, entry in pairs(activeNotifications) do
        if entry and entry.data then shown[#shown + 1] = { data = entry.data, shownAt = entry.shownAt or entry.startTime, entry = entry } end
    end
    local how, target = ChaosNotifyView.admit(notificationQueue, shown, notificationData, g_clock.millis())
    if how == 'shown' then
        target.data.message = ChaosNotifyView.mergedText(target.data, tr('+%d more'))
        target.entry.startTime = g_clock.millis() -- the new line gets the toast's whole time
        if target.entry.setMessage then pcall(target.entry.setMessage, target.data.message) end
        return
    elseif how == 'queued' then
        target.message = ChaosNotifyView.mergedText(target, tr('+%d more'))
    end
    processNotificationQueue()
end

-- Função para fechar notificação manualmente
function closeNotification()
    for slot, data in pairs(activeNotifications) do
        if data then
            animateNotificationOut(data, slot, false)
            break
        end
    end
end

-- Handler para opcodes do servidor
function onExtendedOpcode(protocol, opcode, buffer)
    if opcode ~= 79 or not buffer then 
        return 
    end
    
    local success, data = pcall(json.decode, buffer)
    if not success or not data or not data.action then 
        return 
    end
    
    -- Handlers para diferentes tipos de notificação
    local handlers = {
        gmBroadcast = function(data)
            if data.message then
                addNotification("GM_BROADCAST", data.message)
            end
        end,
        
        taskComplete = function(data)
            if data.taskName and data.taskPoints and data.killCount then
                local message = tr("Task Complete: of %s, killed %d and received %d task points", 
                                            data.taskName, data.killCount, data.taskPoints)
                addNotification("TASK_COMPLETE", message, data.customIcon, data.monsterLookType)
            end
        end,
        
        -- bounty board (server data/scripts/chaos/bounty.lua): milestones, completion, weekly chest
        bounty = function(data)
            if data.message then
                addNotification("BOUNTY", data.message, nil, data.monsterLookType)
            end
        end,

        -- new players (server data/scripts/chaos/newplayer*.lua): welcome, tutorial stations, milestone gifts
        newplayer = function(data)
            if data.message then
                addNotification("NEW_PLAYER", data.message)
            end
            -- a new character's first login: the Helper opens on its Auto setup button (game_helperrotation onboarding.lua)
            if data.openHelper and ChaosHelperOnboarding and ChaosHelperOnboarding.open then
                pcall(ChaosHelperOnboarding.open, data)
            end
        end,

        -- bestiary and kill tasks (server data/scripts/chaos/bestiary.lua)
        bestiary = function(data)
            if data.message then
                addNotification("BESTIARY", data.message, nil, data.monsterLookType)
            end
        end,

        -- hunt warnings (server data/scripts/chaos/hunt_warnings.lua): the danger window at the top centre
        danger = function(data)
            showDanger(data.message, data.caution == true)
        end,

        -- achievements (server data/scripts/chaos/achievements.lua)
        achievement = function(data)
            if data.message then
                addNotification("ACHIEVEMENT", data.message)
            end
        end,

        -- spell quests (server data/scripts/chaos/spellquest.lua)
        spellquest = function(data)
            if data.message then
                addNotification("SPELL_QUEST", data.message)
            end
        end,

        -- boss passive points (server data/scripts/chaos/bosspoints.lua)
        bosspoints = function(data)
            if data.message then
                addNotification("BOSS_POINT", data.message)
            end
        end,

        -- ascension quest (server data/scripts/chaos/ascension_quest.lua)
        ascension = function(data)
            if data.message then
                addNotification("ASCENSION", data.message)
            end
        end,

        -- the market (server data/scripts/chaos/market.lua)
        market = function(data)
            if data.message then
                addNotification("MARKET", data.message)
            end
        end,

        -- a listing of the player sold (server data/scripts/chaos/market.lua, orbexchange.lua)
        sale = function(data)
            if data.message then
                addNotification("SALE", data.message)
            end
        end,

        -- season pass (server data/scripts/chaos/seasonpass.lua)
        seasonpass = function(data)
            if data.message then
                addNotification("SEASON_PASS", data.message)
            end
        end,

        -- Chaos Pact expiry warning (server data/scripts/chaos/pact.lua)
        pact = function(data)
            if data.message then
                addNotification("PACT", data.message)
            end
        end,

        -- loot left on the first corpse (server data/scripts/chaos/lootfilter.lua, O1309)
        loothint = function(data)
            if data.message then
                addNotification("LOOT_HINT", data.message)
            end
        end,

        -- the level band of a campaign zone (server campaign.lua): the ordinary queue
        levelhint = function(data)
            if data.message then
                addNotification("LEVEL_HINT", data.message)
            end
        end,

        -- Seasonal Journey (server data/scripts/chaos/season_journey.lua)
        journey = function(data)
            if data.message then
                addNotification("JOURNEY", data.message)
                -- O1036: the quest step / quest done sound of game_chaossound
                local snd = modules.game_chaossound
                if snd and type(snd.onJourney) == "function" then pcall(snd.onJourney, data.message) end
            end
        end,

        -- invasions and world events (server data/scripts/chaos/invasion.lua)
        invasion = function(data)
            if data.message then
                addNotification("INVASION", data.message)
            end
        end,

        -- world events (server data/scripts/chaos/worldevents.lua)
        worldevent = function(data)
            if data.message then
                addNotification("WORLD_EVENT", data.message)
            end
        end,

        -- Cursed Chest (server data/scripts/chaos/cursedchest.lua)
        cursedchest = function(data)
            if data.message then
                addNotification("CURSED_CHEST", data.message)
            end
        end,

        -- Weekly Chest (server data/scripts/chaos/weeklychest.lua)
        weeklychest = function(data)
            if data.message then
                addNotification("WEEKLY_CHEST", data.message)
            end
        end,

        -- level milestones (server data/scripts/chaos/milestones.lua, O378): title, Milestone Cache, the next milestone
        milestone = function(data)
            if data.message then
                addNotification("MILESTONE", data.message)
            end
        end,

        -- the Deck of Cards (server data/scripts/chaos/cards.lua, O570): "New card: NAME"
        newcard = function(data)
            if data.message then
                addNotification("NEW_CARD", data.message)
            end
        end,

        -- instance time warnings and the waiting line (server data/scripts/chaos/instance_limits.lua)
        timeleft = function(data)
            if data.message then
                addNotification("TIME_LEFT", data.message)
            end
        end,
        yourturn = function(data)
            if data.message then
                addNotification("YOUR_TURN", data.message)
            end
        end,

        battlePassComplete = function(data)
            if data.missionName and data.expPoints then
                local message = tr("Mission Complete: %s and received %d battle pass exp", 
                                            data.missionName, data.expPoints)
                addNotification("BATTLE_PASS", message, nil, data.monsterLookType)
            end
        end,
        
        -- NOVO: Handler para convite de party
        partyInvite = function(data)
            if data.inviterName then
                -- example = Lury [30] invited you to join their party for catacomb ice  level 1!
                local message = tr("%s [%d] invited you to join their party for catacomb %s level %d!", 
                    data.inviterName, data.inviterResets or 0, 
                    data.element and data.element:gsub("^%l", string.upper) or "unknown", 
                    data.level or 0)
                
                local inviteData = {
                    inviterName = data.inviterName,
                    inviterResets = data.inviterResets or 0,
                    level = data.level or 0,
                    element = data.element
                }
                
                addNotification("PARTY_INVITE", message, nil, nil, inviteData)
            end
        end,
        
        -- Handler para catacomb livre
        catacombFree = function(data)
            if data.element and data.level then
                local message = tr("The %s Catacomb Level %s is now free!", 
                    data.element:gsub("^%l", string.upper), data.level)
                
                local catacombData = {
                    element = data.element,
                    level = data.level
                }
                
                addNotification("CATACOMB_FREE", message, nil, nil, nil, catacombData)
            end
        end
    }
    
    local handler = handlers[data.action]
    if handler then
        handler(data)
    end
end

-- Função de teste para debug
function testNotifications()
    addNotification("GM_BROADCAST", tr("Test GM notification!"))
    scheduleEvent(function()
        addNotification("TASK_COMPLETE", tr("You completed the Dragon task and received 100 points!"), nil, 718)
    end, 2000)
    scheduleEvent(function()
        addNotification("BATTLE_PASS", tr("You completed the Kill 50 Demons mission and received 500 exp points!"))
    end, 4000)
    scheduleEvent(function()
        -- Teste de convite de party
        local inviteData = {
            inviterName = "TestPlayer",
            level = 1,
            element = "ice"
        }
        addNotification("PARTY_INVITE", tr("TestPlayer invited you to join their party for catacomb!"), nil, nil, inviteData)
    end, 6000)
    scheduleEvent(function()
        addNotification("SALE", tr("While you were away: 3 items sold for 4.2M gold: Doombringer, 20x Orb of Fate, plate armor."))
        addNotification("ACHIEVEMENT", tr("The Thousandth Step: +50 points. Title: the Unbroken. Reward: mount Doombringer."))
    end, 1000)
    scheduleEvent(function()
        -- Teste de catacomb livre
        local catacombData = {
            element = "fire",
            level = 1
        }
        addNotification("CATACOMB_FREE", tr("The Fire Catacomb Level 1 is now free!"), nil, nil, nil, catacombData)
    end, 8000)
end