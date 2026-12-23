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
return m
