#pragma once
#include <fstream>
#include <sstream>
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

#include "zone_entities.h"
#include "treasure_pool.h"
#include "ai/ai_container.h"
#include "entities/mobentity.h"

struct RillPlayer : CCharEntity
{
    unsigned swings=0;
    bool west=false;
    bool OnAttack(CAttackState& state, action_t& action) override
    {
        ++swings;
        return CCharEntity::OnAttack(state,action);
    }
    void join()
    {
        charutils::LoadChar(this);
        auto* entities=zoneutils::GetZone(100)->GetZoneEntities();
        loc.zoning=false;
        loc.destination=0;
        status=STATUS_TYPE::NORMAL;
        targid=entities->GetNewCharTargID();
        PTreasurePool=new CTreasurePool(TREASUREPOOL_SOLO);
        PTreasurePool->AddMember(this);
        entities->InsertPC(this);
        west=true;
    }
    void leave()
    {
        if (!west) return;
        west=false;
        PAI->Reset();
        loc.zone->GetZoneEntities()->DecreaseZoneCounter(this);
        PTreasurePool->DelMember(this);
        PTreasurePool=nullptr;
        if (health.hp<=0)
        {
            SetDeathTimestamp(0);
            charutils::SetCharVar(this,"expLost",0);
            health.hp=GetMaxHP();
            health.mp=GetMaxMP();
        }
        charutils::SaveCharStats(this);
        charutils::SaveCharExp(this,GetMJob());
        loc.zone=nullptr;
        std::ofstream("rill-battle.tsv",std::ios::trunc);
    }
};

// One-player development arena. Never write Unreal coordinates into world zones.
static int32 rill_tick(time_point, CTaskMgr::CTask*)
{
    static std::string session;
    static unsigned last = 0;
    static unsigned handled = 0;
    static std::unique_ptr<RillPlayer> player;
    static auto checked = server_clock::now();
    static auto seen = server_clock::now();
    static auto loading = seen;
    const auto now = server_clock::now();
    if (!session.empty() && now - seen > 4s && now>loading)
    {
        session.clear();
        if (player) player->leave(); player.reset();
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
    bool action = (input >> seq >> npc >> op >> choice) && seq > handled && (((op==4 || op==5) && (npc>>12)==4196) || (op <= 3 && ((npc >> 12) == 4326 || npc == 17723397 || npc == 17187490)));
    if (session != key || now - checked > 10s || action)
    {
        auto rill_db = std::make_unique<SqlConnection>();
        if (rill_db->Query("SELECT c.accid,c.charname,c.nation,c.quests,c.keyitems,p.fame_sandoria,s.inventory,c.titles,p.fame_bastok,p.fame_windurst,p.fame_norg,p.fame_jeuno,p.fame_aby_konschtat,p.fame_aby_tahrongi,p.fame_aby_latheine,p.fame_aby_misareaux,p.fame_aby_vunkerl,p.fame_aby_attohwa,p.fame_aby_altepa,p.fame_aby_grauberg,p.fame_aby_uleguerand,p.fame_adoulin,p.fame_holiday FROM rill_training t JOIN chars c ON c.accid=t.accid AND c.charid=t.charid JOIN char_profile p ON p.charid=c.charid JOIN char_storage s ON s.charid=c.charid WHERE t.ticket='%s' AND c.charid=%u AND t.expires>NOW() AND NOT EXISTS (SELECT 1 FROM accounts_sessions a WHERE a.charid=c.charid)", key.c_str(), id) == SQL_ERROR || rill_db->NextRow() != SQL_SUCCESS)
            return 0;
        checked = now;
        if (session != key)
        {
            if (player) player->leave();
            player = std::make_unique<RillPlayer>();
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
    loading=now;
    last = frame;
    // Local test entity only. Unreal uses centimeters and Z up, ASB uses meters and Y down.
    auto& pose = player->loc.p;
    if (!player->west || player->health.hp>0)
    {
        pose.x = x * 0.01f;
        pose.y = -z * 0.01f;
        pose.z = y * 0.01f;
        pose.rotation = static_cast<uint8>(static_cast<int>((player->west ? -yaw : yaw) * 256.0f / 360.0f) & 255);
    }
    player->SetLocalVar("RillMotion", motion);
    // InsertPC does not start a timer. Advance dormant zones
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
        if (player->west)
        {
            player->loc.zone->GetZoneEntities()->SpawnMOBs(player.get());
            std::ofstream b("rill-battle.tsv",std::ios::trunc);
            b<<id<<' '<<player->health.hp<<' '<<player->GetMaxHP()<<' '<<unsigned(player->GetMLevel())
             <<' '<<player->jobs.exp[player->GetMJob()]<<' '<<player->GetBattleTargetID()<<' '<<player->swings
             <<' '<<player->GetLocalVar("RillAttacker")<<' '<<player->GetLocalVar("RillIncoming");
            auto bag=player->getStorage(LOC_INVENTORY);
            for(int i=0;i<=bag->GetSize();++i)
                if(auto item=bag->GetItem(uint8(i))) b<<' '<<item->getID()<<':'<<item->getQuantity();
            b<<" END\n";
            player->clearPacketList();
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
        if (op>=4)
        {
            reply="No active target";
            if (player->west && player->health.hp>0)
            {
                auto* mob=static_cast<CMobEntity*>(player->loc.zone->GetZoneEntities()->GetEntity(npc & 4095,TYPE_MOB));
                if (op==5) reply=player->PAI->Disengage() ? "Disengaged" : "Not engaged";
                else if (mob && mob->id==npc && mob->health.hp>0 && player->SpawnMOBList.count(npc) &&
                         std::hypot(mob->loc.p.x-pose.x,mob->loc.p.z-pose.z)<25)
                    reply=player->PAI->Engage(mob->targid) ? "Engaged" : "Cannot engage";
            }
        }
        else if (player->west && player->health.hp<=0) reply="KO";
        else if (interact.valid())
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
                if (!success) { player->leave(); session.clear(); } // Reload rolled-back in-memory player before next frame.
            }
        }
        player->clearPacketList();
        if (reply.rfind("travel\t100\t",0)==0 && !player->west)
        {
            auto fighter=std::make_unique<RillPlayer>();
            fighter->id=id;
            fighter->accid=player->accid;
            fighter->join();
            std::istringstream arrival(reply.substr(11));
            arrival >> fighter->loc.p.x >> fighter->loc.p.y >> fighter->loc.p.z;
            fighter->SetLocalVar("RillMotion",motion);
            sol::protected_function listen=lua["RillBattle"];
            if (listen.valid())
            {
                auto result=listen(CLuaBaseEntity(fighter.get()));
                if (!result.valid()) { sol::error error=result; ShowError("Battle: %s",error.what()); }
            }
            player=std::move(fighter);
            loading=now+30s;
        }
        else if (reply.rfind("travel\t230\t",0)==0 && player->west)
        {
            player->leave();
            session.clear();
        }
        std::ofstream("rill.reply",std::ios::trunc) << seq << '\t' << npc << '\t' << reply << "\tEND\n";
    }
    std::ofstream out("rill.out", std::ios::trunc);
    auto& current=player->loc.p;
    out << id << ' ' << frame << ' ' << current.x << ' ' << current.y << ' ' << current.z
        << ' ' << static_cast<unsigned>(current.rotation) << ' ' << player->GetLocalVar("RillMotion") << '\n';
    return 0;
}
