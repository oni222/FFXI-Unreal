require("modules/module_utils")
local m = Module:new("rill_npcs")
local previous
local function publish()
    if not IsZoneActive(230) then return end
    local zone = GetZone(230)
    if not zone then return end
    local rows = { "RILLNPC1\t230" }
    for _, npc in pairs(zone:getNPCs()) do
        local p = npc:getPos()
        local name = npc:getPacketName()
        if not name or name == "" then name = npc:getName() end
        rows[#rows+1] = string.format("%d\t%.4f\t%.4f\t%.4f\t%d\t%d\t%s",
            npc:getID(), p.x, p.y, p.z, p.rot, npc:getStatus(), (name:gsub("%c", " ")))
    end
    rows[#rows+1] = "END\t" .. (#rows-1)
    local data = table.concat(rows, "\n") .. "\n"
    local file = assert(io.open("rill-npcs.tsv", "wb"))
    local ok, err = file:write(data)
    local closed, why = file:close()
    assert(ok, err)
    assert(closed, why)
end
m:addOverride("xi.server.onTimeServerTick", function()
    super()
    local ok, err = pcall(publish)
    if not ok and previous ~= err then print("Rill NPC: " .. tostring(err)) end
    previous = err
end)
-- One local training session. Only the server can issue a shop quote or quest option.
local pending
local starts = {
    Legata = { "Starting_A_Flame", [37]=1 },
    Hanaa_Punaa = { "The_Seamstress", [528]=0, [531]=0 },
    Glenne = { "A_Sentrys_Peril", [510]=0 },
    Rosel = { "Rosel_the_Armorer", [523]=0, [524]=0 },
}
local function interact(real,id,op,choice,x,y,z,ticket)
    local prior = pending
    pending = nil
    local npc = GetNPCByID(id)
    if not npc or npc:getStatus() ~= 0 then return "Unavailable" end
    local p = npc:getPos()
    if (p.x-x)^2+(p.y-y)^2+(p.z-z)^2 > 36 then return "Move closer" end
    local name = npc:getName()
    if not name:match("^[%w_%-]+$") then return "Unavailable" end
    local menu = { id=id, ticket=ticket, expires=os.time()+60, items={} }
    local player = {}
    for _,method in ipairs({"getNation","getFameLevel","getQuestStatus","getVar","getName",
        "getID","hasItem","hasKeyItem","getFreeSlotsCount","getGil"}) do
        player[method]=function(_,...) return real[method](real,...) end
    end
    function player:getZoneID() return 230 end
    function player:startEvent(event) menu.event=event end
    player.startCutscene=player.startEvent
    function player:showText(_,msg) menu.text=msg end
    function player:messageSpecial(msg) menu.text=msg end
    function player:createShop() menu.items={} end
    function player:addShopItem(item,cost,guild)
        if guild then error("Guild transaction unsupported") end
        table.insert(menu.items,{item,math.floor(cost)})
    end
    function player:sendMenu(kind) menu.shop=kind==2 end
    if op~=0 and (not prior or prior.ticket~=ticket or prior.id~=id or prior.expires<os.time()) then
        return "Offer expired. Talk again."
    end
    local spec=starts[name]
    if spec then
        local q=require("scripts/quests/sandoria/"..spec[1])
        local status=player:getQuestStatus(q.areaId,q.questId)
        if status==QUEST_ACCEPTED then return "Active quest: "..spec[1]:gsub("_"," ") end
        if status==QUEST_AVAILABLE then
            local section=q.sections[1]
            local zone=section[230]
            if section.check(player,status,{}) then
                function player:setVar(...) return real:setVar(...) end
                local entry=zone[name]
                local event=entry.onTrigger and entry.onTrigger(player,npc) or entry
                local cs=event.id
                if spec[cs] and zone.onEventFinish[cs] then
                    if op==2 and prior.quest==cs then
                        function player:addQuest(...) return real:addQuest(...) end
                        function player:addItem(...) return real:addItem(...) end
                        function player:addKeyItem(...) return real:addKeyItem(...) end
                        zone.onEventFinish[cs](player,cs,spec[cs],npc)
                        if player:getQuestStatus(q.areaId,q.questId)==QUEST_ACCEPTED then
                            return "Quest accepted: "..spec[1]:gsub("_"," ")
                        end
                        return "Could not accept. Check your inventory."
                    end
                    menu.quest=cs
                    pending=menu
                    return "quest\t"..cs.."\t"..spec[1]:gsub("_"," ").."\t"..(event.options[5] or 0)
                end
            end
        end
    end
    local script=require("scripts/zones/Southern_San_dOria/npcs/"..name)
    script.onTrigger(player,npc)
    if menu.shop and #menu.items>0 then
        if op==1 then
            local item=menu.items[choice]
            local old=prior.items[choice]
            if not item or not old or item[1]~=old[1] or item[2]~=old[2] or item[2]<1 then
                return "Stock changed. Talk again."
            end
            if real:getGil()<item[2] then return "Insufficient gil" end
            if real:getFreeSlotsCount()<1 then return "Inventory full" end
            if not real:delGil(item[2]) then return "Payment failed" end
            if not real:addItem(item[1],1,true) then
                real:addGil(item[2])
                return "Cannot carry this item. Gil refunded."
            end
            return "Bought\t"..item[1].."\t"..real:getGil()
        end
        local parts={"shop",real:getGil(),menu.text or 0}
        for _,pair in ipairs(menu.items) do table.insert(parts,table.concat(pair,":")) end
        pending=menu
        return table.concat(parts,"\t")
    end
    if menu.text then return "text\t"..menu.text end
    if menu.event then return "event\t"..menu.event end
    return "No dialogue available"
end

function RillInteract(...)
    local ok,result=pcall(interact,...)
    if ok then return result end
    print("Rill interaction: "..tostring(result))
    return "This interaction is not supported yet."
end

return m
