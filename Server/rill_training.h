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
#include "trade_container.h"
#include "utils/synthutils.h"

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
    void load()
    {
        charutils::LoadChar(this);
        status=STATUS_TYPE::NORMAL;
        if (!GetPlayTime(false))
        {
            // Mark first login before another zone can award starting gear again.
            SetPlayTime(1);
            charutils::SavePlayTime(this);
            charutils::SaveCharEquip(this);
            charutils::SaveCharLook(this);
        }
        health.hp=std::min<int32>(health.hp,GetMaxHP());
        health.mp=std::min<int32>(health.mp,GetMaxMP());
        clearPacketList();
    }
    void publish(unsigned frame)
    {
        std::ofstream f("rill-player.tsv",std::ios::trunc);
        auto* bag=getStorage(LOC_INVENTORY);
        auto job=GetMJob();
        f<<"RILL1\t"<<frame<<'\t'<<id<<'\t'<<GetName()<<'\t'<<unsigned(job)<<'\t'<<unsigned(GetMLevel())
         <<'\t'<<unsigned(GetSJob())<<'\t'<<unsigned(GetSLevel())<<'\t'<<jobs.exp[job]<<'\t'<<charutils::GetExpNEXTLevel(GetMLevel())
         <<'\t'<<health.hp<<'\t'<<GetMaxHP()<<'\t'<<health.mp<<'\t'<<GetMaxMP()<<'\t'<<health.tp
         <<'\t'<<STR()<<'\t'<<DEX()<<'\t'<<VIT()<<'\t'<<AGI()<<'\t'<<INT()<<'\t'<<MND()<<'\t'<<CHR()
         <<'\t'<<ATT()<<'\t'<<DEF()<<'\t'<<ACC(0,0)<<'\t'<<EVA()<<'\t'<<unsigned(bag->GetSize())<<'\n';
        for (int i=0;i<=bag->GetSize();++i)
        {
            auto* item=bag->GetItem(uint8(i));
            if (!item) continue;
            auto* gear=dynamic_cast<CItemEquipment*>(item);
            f<<"I\t"<<i<<'\t'<<item->getID()<<'\t'<<item->getQuantity()<<'\t'<<item->getStackSize()
             <<'\t'<<(gear?gear->getEquipSlotId():0)<<'\t'<<(gear?gear->getReqLvl():0)<<'\t'<<(gear?gear->getJobs():0)<<'\n';
        }
        for (int i=0;i<16;++i)
            if (equip[i])
                if (auto* item=getEquip(static_cast<SLOTTYPE>(i)))
                    f<<"E\t"<<i<<'\t'<<unsigned(equipLoc[i])<<'\t'<<unsigned(equip[i])<<'\t'<<item->getID()<<'\n';
        f<<"END\t"<<frame<<'\n';
    }
    void publishStorage(unsigned frame)
    {
        std::ofstream file("rill-storage.tsv",std::ios::trunc);
        file<<"RILLBAG "<<id<<" "<<frame<<"\n";
        for (uint8 locId=1;locId<=LOC_WARDROBE8;++locId)
        {
            if (locId==LOC_TEMPITEMS) continue;
            auto* bag=getStorage(locId);
            if (!bag) continue;
            file<<unsigned(locId)<<" 0 0 "<<unsigned(bag->GetSize())<<"\n";
            for (uint8 slot=1;slot<=bag->GetSize();++slot)
                if (auto* item=bag->GetItem(slot))
                    file<<unsigned(locId)<<" "<<unsigned(slot)<<" "<<item->getID()<<" "<<item->getQuantity()<<"\n";
        }
        file<<"END "<<frame<<"\n";
    }
    std::string transfer(unsigned code,bool store)
    {
        const unsigned expected=code/10000;
        const uint8 location=(code/100)%100, slot=code%100;
        if (location<LOC_MOGSATCHEL || location>LOC_WARDROBE8 || location==LOC_MOGSAFE2)
            return "This container is not available here";
        if (health.hp<=0 || status!=STATUS_TYPE::NORMAL || hookedFish || GetBattleTargetID())
            return "Cannot move items now";
        const uint8 from=store?0:location,to=store?location:0;
        auto* source=getStorage(from);
        auto* dest=getStorage(to);
        if (!source || !dest || !slot || slot>source->GetSize() || !dest->GetSize())
            return "Container unavailable";
        auto* item=source->GetItem(slot);
        if (!item || item->getID()!=expected || item->getReserve() || item->isSubType(ITEM_LOCKED))
            return "Item changed or locked";
        for (int i=0;i<16;++i)
            if (equip[i]==slot && equipLoc[i]==from) return "Remove equipment first";
        if (store && location>=LOC_WARDROBE && !dynamic_cast<CItemEquipment*>(item))
            return "Wardrobes hold equipment only";
        const uint8 next=dest->InsertItem(item);
        if (next==ERROR_SLOTID) return "Container full";
        if (sql->Query("UPDATE char_inventory SET location=%u,slot=%u WHERE charid=%u AND location=%u AND slot=%u AND itemId=%u AND quantity=%u AND bazaar=0",
                       unsigned(to),unsigned(next),id,unsigned(from),unsigned(slot),expected,unsigned(item->getQuantity()))==SQL_ERROR || sql->AffectedRows()!=1)
        {
            dest->InsertItem(nullptr,next);
            source->InsertItem(item,slot);
            return "Transfer declined";
        }
        source->InsertItem(nullptr,slot);
        return store?"Stored":"Retrieved";
    }
    std::string changeGear(unsigned code)
    {
        const unsigned dest=(code/100)%100, src=code%100, expected=code/10000;
        auto* bag=getStorage(LOC_INVENTORY);
        if (health.hp<=0 || status!=STATUS_TYPE::NORMAL || hookedFish || dest>=16 || src>bag->GetSize() || !expected)
            return "Cannot change gear now";
        auto slot=static_cast<SLOTTYPE>(dest);
        auto* item=src?dynamic_cast<CItemEquipment*>(bag->GetItem(uint8(src))):getEquip(slot);
        if (!item || item->getID()!=expected || !(item->getEquipSlotId() & (1u<<dest)))
            return "Item changed or incompatible";
        if (src && (GetMLevel()<item->getReqLvl() || !GetMJob() || !(item->getJobs() & (1u<<(GetMJob()-1)))))
            return "Job or level requirement not met";
        if (m_EquipBlock & (1u<<dest)) return "Slot locked";
        charutils::EquipItem(this,uint8(src),uint8(dest),LOC_INVENTORY);
        luautils::CheckForGearSet(this);
        UpdateHealth();
        for (uint8 i=0;i<16;++i) if (equip[i]) PLatentEffectContainer->CheckLatentsEquip(i);
        charutils::SaveCharEquip(this);
        charutils::SaveCharLook(this);
        charutils::SaveCharStats(this);
        if (src ? getEquip(slot)!=item : equip[dest]!=0) return "AirSkyBoat declined the change";
        return src?"Equipped":"Removed";
    }
    void join()
    {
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
        charutils::SavePlayTime(this);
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
        if (player) player->leave();
        player.reset();
        std::ofstream("rill-player.tsv",std::ios::trunc);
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
    bool action = (input >> seq >> npc >> op >> choice) && seq > handled && (((op>=6 && op<=11) && npc==17719296) || ((op==4 || op==5) && (npc>>12)==4196) || (op <= 3 && ((npc >> 12) == 4326 || npc == 17723397 || npc == 17187490)));
    if (session != key || now - checked > 10s || action)
    {
        auto rill_db = std::make_unique<SqlConnection>();
        if (rill_db->Query("SELECT c.accid FROM rill_training t JOIN chars c ON c.accid=t.accid AND c.charid=t.charid WHERE t.ticket='%s' AND c.charid=%u AND t.expires>NOW() AND NOT EXISTS (SELECT 1 FROM accounts_sessions a WHERE a.charid=c.charid)", key.c_str(), id) == SQL_ERROR || rill_db->NextRow() != SQL_SUCCESS)
            return 0;
        checked = now;
        if (session != key)
        {
            if (player) player->leave();
            player = std::make_unique<RillPlayer>();
            player->id = id;
            player->accid = rill_db->GetUIntData(0);
            player->load();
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
        player->publish(frame);
        player->publishStorage(frame);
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
        if (op==6) reply=player->changeGear(choice);
        else if (op==7 || op==8) reply=player->transfer(choice,op==7);
        else if (op==9 || op==10)
        {
            unsigned id=choice/10000, target=choice%10000;
            reply="Action unavailable";
            if (!player->west) reply="Enter West Ronfaure first.";
            else if (target && (target>=4096 || !player->SpawnMOBList.count((4196u<<12)+target)))
                reply="Invalid target";
            else if (player->health.hp>0 && id && id<1024)
            {
                uint16 tid=target ? uint16(target) : player->targid;
                if (op==9 && charutils::hasAbility(player.get(),uint16(id)))
                    reply=player->PAI->Ability(tid,uint16(id)) ? "Ability started" : "Cannot use ability";
                if (op==10 && charutils::hasSpell(player.get(),uint16(id)))
                    reply=player->PAI->Cast(tid,static_cast<SpellID>(id)) ? "Casting started" : "Cannot cast";
            }
        }
        else if (op==11)
        {
            reply="Cannot synthesize now";
            if (player->west && player->health.hp>0 && !player->GetBattleTargetID() &&
                player->animation==ANIMATION_NONE && player->PAI->IsStateStackEmpty() &&
                sql->Query("SELECT Crystal,Ingredient1,Ingredient2,Ingredient3,Ingredient4,Ingredient5,Ingredient6,Ingredient7,Ingredient8 FROM synth_recipes WHERE ID=%u",choice)!=SQL_ERROR &&
                sql->NextRow()==SQL_SUCCESS)
            {
                auto* bag=player->getStorage(LOC_INVENTORY);
                auto& craft=player->CraftContainer;
                craft->Clean();
                unsigned used[256]={};
                bool ready=true;
                for (int i=0;i<=8;++i)
                {
                    auto id=uint16(sql->GetUIntData(i));
                    if (!id && i>1) continue;
                    ready=false;
                    for (unsigned j=1;j<=bag->GetSize();++j)
                    {
                        auto* item=bag->GetItem(uint8(j));
                        if (item && id && item->getID()==id && !item->isSubType(ITEM_LOCKED) &&
                            item->getQuantity()>item->getReserve()+used[j])
                        {
                            ++used[j];
                            craft->setItem(i,id,uint8(j),i ? 1 : 0);
                            ready=true;
                            break;
                        }
                    }
                    if (!ready) break;
                }
                if (!ready) reply="Missing ingredients";
                else
                {
                    synthutils::startSynth(player.get());
                    if (player->animation==ANIMATION_SYNTH)
                    {
                        synthutils::sendSynthDone(player.get(),false);
                        reply="Synthesis resolved. Check Items.";
                    }
                }
            }
        }
        else if (op>=4)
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
            auto& fighter=player;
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
            loading=now+30s;
        }
        else if (reply.rfind("travel\t230\t",0)==0 && player->west)
        {
            player->leave();
            session.clear();
        }
        if (op>=6) {player->publish(frame); player->publishStorage(frame);}
        std::ofstream("rill.reply",std::ios::trunc) << seq << '\t' << npc << '\t' << reply << "\tEND\n";
    }
    std::ofstream out("rill.out", std::ios::trunc);
    auto& current=player->loc.p;
    out << id << ' ' << frame << ' ' << current.x << ' ' << current.y << ' ' << current.z
        << ' ' << static_cast<unsigned>(current.rotation) << ' ' << player->GetLocalVar("RillMotion") << '\n';
    return 0;
}
