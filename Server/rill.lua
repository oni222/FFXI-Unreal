require("modules/module_utils")
local m = Module:new("rill_observer")
local zoneId = 230
local output = "rill-state.tsv"
local failed = false

local function publish()
    if not IsZoneActive(zoneId) then return end
    local zone = GetZone(zoneId)
    if not zone then return end
    local rows = { "RILL1\t" .. zoneId }
    for _, p in pairs(zone:getPlayers()) do
        local pos = p:getPos()
        rows[#rows+1] = string.format("%d\t%.4f\t%.4f\t%.4f\t%d\t%d\t%d\t%d\t%d\t%d",
            p:getID(), pos.x, pos.y, pos.z, pos.rot, p:getHP(), p:getMP(),
            p:getTP(), p:getHPP(), p:getMPP())
    end
    rows[#rows+1] = "END\t" .. (#rows-1)
    local f = assert(io.open(output, "wb"))
    local ok, err = f:write(table.concat(rows, "\n"), "\n")
    local closed, why = f:close()
    assert(ok, err)
    assert(closed, why)
end

m:addOverride("xi.server.onTimeServerTick", function()
    super()
    local ok, err = pcall(publish)
    if not ok and not failed then print("Rill observer: " .. tostring(err)) end
    failed = not ok
end)
return m
