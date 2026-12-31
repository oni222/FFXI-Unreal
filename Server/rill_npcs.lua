require("modules/module_utils")
local m = Module:new("rill_npcs")
local previous
local function writeRows(filename,rows)
    rows[#rows+1] = "END\t" .. (#rows-1)
    local file = assert(io.open(filename, "wb"))
    local ok, err = file:write(table.concat(rows,"\n").."\n")
    local closed, why = file:close()
    assert(ok, err)
    assert(closed, why)
end
local function publish(area)
    if not IsZoneActive(area) then return end
    local zone = GetZone(area)
    if not zone then return end
    local rows = { "RILLNPC1\t"..area }
    for _, npc in pairs(zone:getNPCs()) do
        local p = npc:getPos()
        local name = npc:getPacketName()
        if not name or name == "" then name = npc:getName() end
        rows[#rows+1] = string.format("%d\t%.4f\t%.4f\t%.4f\t%d\t%d\t%s",
            npc:getID(), p.x, p.y, p.z, p.rot, npc:getStatus(), (name:gsub("%c", " ")))
    end
    writeRows(area==230 and "rill-npcs.tsv" or ("rill-npcs-"..area..".tsv"),rows)
    if area==230 then return end
    local mobs={"RILLMOB1\t"..area}
    for _,mob in pairs(zone:getMobs()) do
        if mob:isSpawned() and mob:getStatus()~=2 then
            local p=mob:getPos()
            local name=mob:getPacketName()
            if not name or name=="" then name=mob:getName() end
            mobs[#mobs+1]=string.format("%d\t%.4f\t%.4f\t%.4f\t%d\t%d\t%d\t%d\t%s",
                mob:getID(),p.x,p.y,p.z,p.rot,mob:getModelId(),mob:getHPP(),mob:getAnimation(),(name:gsub("%c"," ")))
        end
    end
    writeRows("rill-mobs-"..area..".tsv",mobs)
end
function RillPopulation(area)
    if area~=230 then publish(area) end
end
m:addOverride("xi.server.onTimeServerTick", function()
    super()
    local ok, err = pcall(function() for _,area in ipairs({230,231,100}) do publish(area) end end)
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
local currentTicket,currentZone
local function travel(to,x,y,z)
    if to>300 and to<=599 then
        -- Local training destinations are generated from the installed terrain catalog.
        local list=io.open("rill-destinations.tsv","r")
        if not list then return "Training travel disabled" end
        local dest=to-300
        local pos
        for row in list:lines() do
            local id,point=row:match("^(%d+)%s+(.+)$")
            if tonumber(id)==dest then pos=point break end
        end
        list:close()
        if not pos or not IsZoneActive(dest) then return "Destination unavailable" end
        currentZone=dest
        return "travel\t"..dest.."\t"..pos
    end
    local file=assert(io.open("rill-zones.tsv","r"))
    local entry,exit
    for line in file:lines() do
        local a,b,rx,ry,rz,rot=line:match("^(%d+)%s+(%d+)%s+([%d.-]+)%s+([%d.-]+)%s+([%d.-]+)%s+(%d+)")
        if tonumber(a)==currentZone and tonumber(b)==to then entry={rx,ry,rz,rot} end
        if tonumber(b)==currentZone and tonumber(a)==to then exit={tonumber(rx),tonumber(ry),tonumber(rz)} end
    end
    file:close()
    if not entry or not exit or not IsZoneActive(to) then return "Route unavailable" end
    if (exit[1]-x)^2+(exit[2]-y)^2+(exit[3]-z)^2>100 then return "Move closer to the gate" end
    currentZone=to
    return "travel\t"..to.."\t"..table.concat(entry,"\t")
end
local visitors={Aaveleon="Glenne",Guilerme="Rosel"}
local function turnIn(real,player,q,status,name,npc,counts,menu,prior,op,choice)
    local done=status==QUEST_COMPLETED
    local title=starts[name][1]:gsub("_"," ")
    local area,actor,item,qty,label=230,name,nil,1,nil
    local prince=false
    if name=="Legata" then
        item,qty,label=xi.items.FLINT_STONE,4,"Flint Stone"
    elseif name=="Hanaa_Punaa" then
        item,qty,label=xi.items.SHEEPSKIN,3,"Sheepskin"
    elseif done then
        return "Completed: "..title
    elseif name=="Glenne" then
        if q:getVar(player,"TradedAaveleon")==0 then
            area,actor,item,label=xi.zone.WEST_RONFAURE,"Aaveleon",xi.items.DOSE_OF_OINTMENT,"Dose of Ointment"
        else
            item,label=xi.items.OINTMENT_CASE,"Ointment Case"
        end
    elseif name=="Rosel" and real:hasKeyItem(xi.ki.RECEIPT_FOR_THE_PRINCE) then
        area,actor,prince=xi.zone.NORTHERN_SAN_DORIA,"Guilerme",true
    end
    if npc:getName()~=actor then
        if actor=="Aaveleon" then return "Take the ointment to Aaveleon in West Ronfaure." end
        if actor=="Guilerme" then return "Bring the receipt to Guilerme in Northern San d'Oria." end
        return "Return to "..name.." in Southern San d'Oria."
    end
    local prompt="Report delivery to Rosel"
    if item then
        local have=counts[item] or 0
        prompt=string.format("Trade %d x %s (carrying %d)",qty,label,have)
        if have<qty then return (done and "Repeat: " or "Active quest: ")..title..". "..prompt end
        if actor~="Legata" and real:getFreeSlotsCount()<1 then return "Free an inventory slot before trading." end
    elseif prince then
        prompt="Deliver the receipt for Prince "..
            (q:getVar(player,"Stage")==1 and "Pieuje" or "Trion")..". Choose the recipient."
    end
    function player:getZoneID() return area end
    local trade={confirmed=false}
    function trade:getSlotCount() return 1 end
    function trade:getItemId(slot) if slot==0 then return item end end
    function trade:getItemQty(id) return id==item and qty or 0 end
    function trade:confirmItem(id,n) self.confirmed=id==item and n==qty end
    local finish,cs
    for _,section in ipairs(q.sections) do
        local zone=section[area]
        local entry=zone and zone[actor]
        local handler=type(entry)=="table" and entry[item and "onTrade" or "onTrigger"]
        if handler and section.check(player,status,{}) then
            local action=handler(player,npc,trade)
            if action and zone.onEventFinish and zone.onEventFinish[action.id] then
                cs=action.id
                finish=zone.onEventFinish[cs]
                break
            end
        end
    end
    if not finish or (item and not trade.confirmed) then return "The quest script declined this trade." end
    if op==0 then
        menu.turn=cs
        pending=menu
        return table.concat({"turn",done and ("Repeat: "..title) or title,prompt,prince and "prince" or "confirm"},"\t")
    end
    if op~=2 or prior.turn~=cs or (choice~=1 and not (prince and choice==2)) then return "Talk again to confirm." end
    local consumed=false
    local rewards={}
    local function record(s) table.insert(rewards,s) end
    function player:confirmTrade()
        assert(item and trade.confirmed and not consumed)
        for i=1,qty do assert(real:delItem(item,1,0)) end
        consumed=true
    end
    for _,method in ipairs({"completeQuest","hasCompletedQuest","clearVarsWithPrefix","setVar","delKeyItem"}) do
        player[method]=function(_,...) return real[method](real,...) end
    end
    function player:addItem(id,n,silent)
        if not real:addItem(id,n,silent) then return false end
        record("item:"..id)
        return true
    end
    function player:addGil(n)
        local before=real:getGil()
        real:addGil(n)
        assert(real:getGil()==before+n)
        record(n.." gil")
    end
    function player:addFame(a,n)
        real:addFame(a,n)
        record(n.." fame")
    end
    function player:addTitle(id)
        real:addTitle(id)
        for k,v in pairs(xi.title) do
            if v==id then record("Title: "..k:gsub("_"," ")) break end
        end
    end
    local option=0
    if prince then option=choice==q:getVar(player,"Stage") and 0 or 1
    elseif name=="Rosel" then option=q:getVar(player,"Option") end
    finish(player,cs,option,npc)
    if item and not consumed then return "Trade declined. Check inventory space." end
    if area==230 then
        assert(real:getQuestStatus(q.areaId,q.questId)==QUEST_COMPLETED)
    elseif prince then
        assert(not real:hasKeyItem(xi.ki.RECEIPT_FOR_THE_PRINCE))
    else
        assert(q:getVar(player,"TradedAaveleon")==1)
    end
    return "reward\t"..(area==230 and ("Completed: "..title) or ("Delivered. Talk to "..name.." again.")).."\t"..table.concat(rewards,"\t")
end

local function interact(real,id,op,choice,x,y,z,ticket,counts)
    local prior = pending
    pending = nil
    if currentTicket~=ticket then currentTicket,currentZone=ticket,230 end
    if op==3 then return travel(choice,x,y,z) end
    if math.floor(id/4096)-4096~=currentZone then return "Wrong zone" end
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
    local giver=visitors[name] or name
    local spec=starts[giver]
    if spec then
        local q=require("scripts/quests/sandoria/"..spec[1])
        local status=player:getQuestStatus(q.areaId,q.questId)
        if giver~=name and status~=QUEST_ACCEPTED then return "No delivery pending." end
        if status==QUEST_ACCEPTED or status==QUEST_COMPLETED then
            return turnIn(real,player,q,status,giver,npc,counts,menu,prior,op,choice)
        end
        if status==QUEST_AVAILABLE then
            local section=q.sections[1]
            local zone=section[230]
            if section.check(player,status,{}) then
                function player:setVar(...) return real:setVar(...) end
                local entry=zone[name]
                local event=entry.onTrigger and entry.onTrigger(player,npc) or entry
                local cs=event.id
                if spec[cs] and zone.onEventFinish[cs] then
                    if op==2 and choice==0 and prior.quest==cs then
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

local slots={}
function RillInteract(slot,...)
    local state=slots[slot] or {}
    pending,currentTicket,currentZone=state.pending,state.ticket,state.zone
    local ok,result=pcall(interact,...)
    slots[slot]={pending=pending,ticket=currentTicket,zone=currentZone}
    if ok then return result end
    print("Rill interaction: "..tostring(result))
    return "This interaction is not supported yet."
end

function RillBattle(player)
    player:removeListener("RILL_MELEE")
    player:addListener("ATTACKED", "RILL_MELEE", function(target, attacker)
        target:setLocalVar("RillAttacker", attacker:getID())
        target:setLocalVar("RillIncoming", target:getLocalVar("RillIncoming")+1)
    end)
end

return m
