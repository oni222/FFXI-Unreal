#pragma once
#include <fstream>
#include <cmath>
#include "entities/charentity.h"
#include "item_container.h"
#include "items/item.h"
extern std::unique_ptr<SqlConnection> sql;
#include "utils/charutils.h"
#include "lua/luautils.h"
#include "lua/lua_baseentity.h"
#include "utils/zoneutils.h"
#include "zone.h"

// One-player development arena. Never write Unreal coordinates into world zones.
static int32 rill_tick(time_point, CTaskMgr::CTask*)
{
    static std::string session;
    static unsigned last = 0;
    static unsigned handled = 0;
    static std::unique_ptr<CCharEntity> player;
    static auto checked = server_clock::now();
    static auto seen = server_clock::now();
    const auto now = server_clock::now();
    if (!session.empty() && now - seen > 4s)
    {
        session.clear();
        player.reset();
        last = 0;
        std::ofstream("rill.out", std::ios::trunc) << "offline\n";
    }
    std::ifstream input("rill.in");
    std::string key;
    unsigned id, frame, motion;
    float x, y, z, yaw;
    if (!(input >> key >> id >> frame >> x >> y >> z >> yaw >> motion) ||
        key.size() != 32 || key.find_first_not_of("0123456789abcdef") != std::string::npos ||
        !(std::abs(x) < 90000 && std::abs(y) < 90000 && std::abs(z) < 90000 &&
          std::abs(yaw) <= 360) || motion < 1 || motion > 4)
        return 0;
    unsigned seq=0, npc=0, op=0, choice=0;
    bool action = (input >> seq >> npc >> op >> choice) && seq > handled && op <= 3 && ((npc >> 12) == 4326 || npc == 17723397 || npc == 17187490);
    if (session != key || now - checked > 10s || action)
    {
        auto rill_db = std::make_unique<SqlConnection>();
        if (rill_db->Query("SELECT c.accid,c.charname,c.nation,c.quests,c.keyitems,p.fame_sandoria,s.inventory,c.titles,p.fame_bastok,p.fame_windurst,p.fame_norg,p.fame_jeuno,p.fame_aby_konschtat,p.fame_aby_tahrongi,p.fame_aby_latheine,p.fame_aby_misareaux,p.fame_aby_vunkerl,p.fame_aby_attohwa,p.fame_aby_altepa,p.fame_aby_grauberg,p.fame_aby_uleguerand,p.fame_adoulin,p.fame_holiday FROM rill_training t JOIN chars c ON c.accid=t.accid AND c.charid=t.charid JOIN char_profile p ON p.charid=c.charid JOIN char_storage s ON s.charid=c.charid WHERE t.ticket='%s' AND c.charid=%u AND t.expires>NOW() AND NOT EXISTS (SELECT 1 FROM accounts_sessions a WHERE a.charid=c.charid)", key.c_str(), id) == SQL_ERROR || rill_db->NextRow() != SQL_SUCCESS)
            return 0;
        checked = now;
        if (session != key)
        {
            player = std::make_unique<CCharEntity>();
            player->id = id;
            player->accid = rill_db->GetUIntData(0);
            player->SetName(rill_db->GetStringData(1));
            player->profile.nation = (uint8)rill_db->GetIntData(2);
            player->profile.fame[0] = (uint16)rill_db->GetIntData(5);
            auto restore = [&](int column, void* dest, size_t capacity) {
                size_t len=0;
                char* data=nullptr;
                rill_db->GetData(column,&data,&len);
                if (len > capacity || (len && !data)) return false;
                if (len) memcpy(dest,data,len);
                return true;
            };
            if (!restore(3,player->m_questLog,sizeof(player->m_questLog)) ||
                !restore(7,player->m_TitleList,sizeof(player->m_TitleList)) ||
                !restore(4,&player->keys,sizeof(player->keys))) { session.clear(); return 0; }
            player->getStorage(LOC_INVENTORY)->AddBuff((uint8)rill_db->GetIntData(6));
            for (int i=1;i<16;++i) player->profile.fame[i]=(uint16)rill_db->GetIntData(7+i);
            charutils::LoadInventory(player.get());
            handled=0;
            session = key;
            last = 0;
        }
    }
    if (!player || player->id != id || frame <= last) return 0;
    seen = now;
    last = frame;
    // Local test entity only. Unreal uses centimeters and Z up, ASB uses meters and Y down.
    auto& pose = player->loc.p;
    pose.x = x * 0.01f;
    pose.y = -z * 0.01f;
    pose.z = y * 0.01f;
    pose.rotation = static_cast<uint8>(static_cast<int>(yaw * 256.0f / 360.0f) & 255);
    player->SetLocalVar("RillMotion", motion);
    // A training character isn't on the native PC list. Advance dormant zones
    // on the map thread, deferring to normal zone timers whenever present.
    static auto nextPopulation = now;
    if (now >= nextPopulation)
    {
        nextPopulation=now+200ms;
        for (uint16 area : {100,231})
        {
            auto* zone=zoneutils::GetZone(area);
            if (!zone) continue;
            auto tasks=CTaskMgr::getInstance()->getTaskList();
            while (!tasks.empty() && tasks.top()->m_name!=zone->GetName()) tasks.pop();
            if (tasks.empty()) zone->ZoneServer(now);
        }
        sol::protected_function publish=lua["RillPopulation"];
        if (publish.valid())
        {
            auto result=publish();
            if (!result.valid()) { sol::error error=result; ShowError("Rill population: %s",error.what()); }
        }
    }
    if (action && seq > handled)
    {
        handled=seq;
        sol::protected_function interact = lua["RillInteract"];
        std::string reply="Server interaction unavailable";
        if (interact.valid())
        {
            auto counts=lua.create_table();
            auto bag=player->getStorage(LOC_INVENTORY);
            for (int i=1;i<=bag->GetSize();++i)
            {
                if (auto item=bag->GetItem(static_cast<uint8>(i)))
                {
                    unsigned type=item->getID();
                    counts[type]=counts.get_or(type,0u)+item->getQuantity();
                }
            }
            bool transaction=op==2 && choice>0;
            if (transaction && sql->Query("START TRANSACTION")==SQL_ERROR) return 0;
            auto result=interact(CLuaBaseEntity(player.get()),npc,op,choice,pose.x,pose.y,pose.z,key,counts);
            if (result.valid()) reply=result.get<std::string>();
            else { sol::error error=result; ShowError("Rill: %s",error.what()); }
            if (transaction)
            {
                bool success=reply.rfind("reward",0)==0;
                if (sql->Query(success ? "COMMIT" : "ROLLBACK")==SQL_ERROR)
                {
                    sql->Query("ROLLBACK");
                    success=false;
                    reply="Database failure. Verify your inventory.";
                }
                if (!success) session.clear(); // Reload rolled-back in-memory player before next frame.
            }
        }
        player->clearPacketList();
        std::ofstream("rill.reply",std::ios::trunc) << seq << '\t' << npc << '\t' << reply << "\tEND\n";
    }
    std::ofstream out("rill.out", std::ios::trunc);
    out << id << ' ' << frame << ' ' << pose.x << ' ' << pose.y << ' ' << pose.z
        << ' ' << static_cast<unsigned>(pose.rotation) << ' ' << player->GetLocalVar("RillMotion") << '\n';
    return 0;
}
