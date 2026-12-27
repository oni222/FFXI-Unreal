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
#include "party.h"
#include "ai/ai_container.h"
#include "entities/mobentity.h"

static unsigned rillSlot=0;
static std::string rillFile(const char* file) { return rillSlot ? std::string("second/")+file : std::string(file); }
struct RillPlayer : CCharEntity
{
    unsigned invitedBy=0;
    time_point inviteUntil=server_clock::now();
    unsigned area=230;
    unsigned saySeq=0,heardSeq=0;
    std::string heard="-";
    time_point pulse=server_clock::now();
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
        std::ofstream f(rillFile("rill-player.tsv"),std::ios::trunc);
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
        f<<"WS";
        for (uint16 skill=1;skill<256;++skill)
            if (charutils::hasWeaponSkill(this,skill)) f<<'\t'<<skill;
        f<<'\n';
        f<<"END\t"<<frame<<'\n';
    }
    void publishStorage(unsigned frame)
    {
        std::ofstream file(rillFile("rill-storage.tsv"),std::ios::trunc);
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
        if (PParty) PParty->DisbandParty();
        sql->Query("DELETE FROM accounts_sessions WHERE charid=%u AND server_addr=0 AND client_port=49731",id);
        if (!west) return;
        invitedBy=0;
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
        std::ofstream(rillFile("rill-battle.tsv"),std::ios::trunc);
    }
};

// One-player development arena. Never write Unreal coordinates into world zones.
static std::unique_ptr<RillPlayer> seats[2];
struct RillTrade
{
    struct Offer { unsigned slot=0,item=0,qty=0; bool ready=false; } offers[2];
    unsigned revision=1;
    std::string result="Idle";
    time_point expires=server_clock::now();
    void reset(std::string message)
    {
        ++revision;
        offers[0]={}; offers[1]={};
        result=message;
    }
    bool inRange(float distance=6)
    {
        if (!seats[0] || !seats[1]) return false;
        auto& a=*seats[0]; auto& b=*seats[1];
        auto now=server_clock::now();
        return a.area==b.area && now-a.pulse<2s && now-b.pulse<2s &&
            std::hypot(a.loc.p.x-b.loc.p.x,a.loc.p.z-b.loc.p.z)<=distance &&
            std::abs(a.loc.p.y-b.loc.p.y)<5;
    }
    CItem* valid(unsigned i,Offer o,bool listing=false)
    {
        auto& p=*seats[i];
        auto* bag=p.getStorage(LOC_INVENTORY);
        if (!o.slot || o.slot>bag->GetSize() || !p.health.hp || p.GetBattleTargetID() ||
            p.animation!=ANIMATION_NONE || p.hookedFish) return nullptr;
        for(int k=0;k<16;++k) if(p.equip[k]==o.slot && !p.equipLoc[k]) return nullptr;
        auto* it=bag->GetItem(uint8(o.slot));
        if(!it || it->getID()!=o.item || (o.qty && it->getQuantity()!=o.qty) ||
            it->getReserve() || (it->getCharPrice() ? !listing : it->isSubType(ITEM_LOCKED)) ||
            (it->getFlag()&(ITEM_FLAG_EX|ITEM_FLAG_RARE))) return nullptr;
        return it;
    }
    struct Quote { unsigned id=0,item=0,qty=0,price=0; };
    Quote prices[2][100]{};
    unsigned nextQuote=0;
    void publishMarket()
    {
        std::ofstream out(rillFile("rill-market.tsv"),std::ios::trunc);
        out<<seats[rillSlot]->id<<"\n";
        for(unsigned i:{rillSlot,1-rillSlot})
        {
            if(!seats[i] || (i!=rillSlot && !inRange())) continue;
            auto* bag=seats[i]->getStorage(LOC_INVENTORY);
            for(unsigned s=1;s<=bag->GetSize() && s<100;++s)
            {
                auto* it=bag->GetItem(uint8(s));
                auto& q=prices[i][s];
                if(!it || !it->getCharPrice()){ q={}; continue; }
                if(q.item!=it->getID() || q.qty!=it->getQuantity() || q.price!=it->getCharPrice())
                    q={++nextQuote,unsigned(it->getID()),unsigned(it->getQuantity()),unsigned(it->getCharPrice())};
                out<<(i==rillSlot?0:1)<<' '<<s<<' '<<q.id<<' '<<q.item<<' '<<q.qty<<' '<<q.price<<"\n";
            }
        }
        out<<"END\n";
    }
    std::string market(unsigned op,unsigned code)
    {
        if(result=="Review") return "Finish your trade first";
        unsigned seller=op==18?rillSlot:1-rillSlot;
        unsigned slot=code%100;
        if(op==17)
        {
            if(!inRange()) return "Move closer to the seller";
            for(slot=1;slot<100;++slot) if(code && prices[seller][slot].id==code) break;
        }
        if(!slot || slot>=100) return "Listing changed";
        auto& owner=*seats[seller];
        auto* src=owner.getStorage(LOC_INVENTORY);
        if(slot>src->GetSize()) return "Invalid slot";
        auto* it=src->GetItem(uint8(slot));
        if(!it || !valid(seller,{slot,unsigned(it->getID()),0,false},true)) return "Cannot sell this item";
        auto& q=prices[seller][slot];
        unsigned price=code/100;
        if(op==18)
        {
            if(price>9999999 || sql->Query("UPDATE char_inventory SET bazaar=%u WHERE charid=%u AND location=0 AND slot=%u AND itemid=%u AND quantity=%u AND bazaar=%u",price,owner.id,slot,unsigned(it->getID()),unsigned(it->getQuantity()),unsigned(it->getCharPrice()))==SQL_ERROR || sql->AffectedRows()!=1) return "Price unchanged";
            it->setCharPrice(price);
            it->setSubType(price?ITEM_LOCKED:ITEM_UNLOCKED);
            q={};
            return price?"Price set":"Listing removed";
        }
        if(q.item!=it->getID() || q.qty!=it->getQuantity() || !q.price || q.price!=it->getCharPrice()) return "Listing changed";
        auto& buyer=*seats[rillSlot];
        if(!buyer.health.hp || buyer.GetBattleTargetID() || buyer.animation!=ANIMATION_NONE) return "Cannot buy now";
        auto* dst=buyer.getStorage(LOC_INVENTORY);
        unsigned dest=1;
        while(dest<=dst->GetSize() && dst->GetItem(uint8(dest))) ++dest;
        if(dest>dst->GetSize()) return "Inventory full";
        auto* pay=dst->GetItem(0);
        auto* receive=src->GetItem(0);
        if(!pay || !receive || !q.qty || q.price>999999999u/q.qty) return "Invalid payment";
        unsigned total=q.price*q.qty;
        unsigned debit=pay->getQuantity(), credit=receive->getQuantity();
        if(debit<total) return "Not enough gil";
        if(credit>999999999u-total) return "Seller gil limit";
        bool ok=sql->Query("START TRANSACTION")!=SQL_ERROR &&
            sql->Query("UPDATE char_inventory SET quantity=%u WHERE charid=%u AND location=0 AND slot=0 AND quantity=%u",debit-total,buyer.id,debit)!=SQL_ERROR && sql->AffectedRows()==1 &&
            sql->Query("UPDATE char_inventory SET quantity=%u WHERE charid=%u AND location=0 AND slot=0 AND quantity=%u",credit+total,owner.id,credit)!=SQL_ERROR && sql->AffectedRows()==1 &&
            sql->Query("UPDATE char_inventory SET charid=%u,slot=%u,bazaar=0 WHERE charid=%u AND location=0 AND slot=%u AND itemid=%u AND quantity=%u AND bazaar=%u",buyer.id,dest,owner.id,slot,q.item,q.qty,q.price)!=SQL_ERROR && sql->AffectedRows()==1;
        if(!ok || sql->Query("COMMIT")==SQL_ERROR)
        {
            sql->Query("ROLLBACK");
            return "Purchase failed";
        }
        pay->setQuantity(debit-total);
        receive->setQuantity(credit+total);
        it->setCharPrice(0);
        it->setSubType(ITEM_UNLOCKED);
        src->InsertItem(nullptr,uint8(slot));
        dst->InsertItem(it,uint8(dest));
        q={};
        return "Purchase complete";
    }
    std::string act(unsigned op,unsigned code)
    {
        auto& mine=offers[rillSlot];
        if(op==15) { reset("Cancelled"); return result; }
        if(!inRange()) return "Move closer to the other player";
        if(op==13)
        {
            Offer proposed{code%100,code/100,0,false};
            auto* it=valid(rillSlot,proposed);
            if(!it) return "Cannot trade this item";
            proposed.qty=it->getQuantity();
            mine=proposed;
            offers[1-rillSlot].ready=false;
            ++revision;
            expires=server_clock::now()+60s;
            result="Review";
            return "Offer updated";
        }
        if(code!=revision || result!="Review" || server_clock::now()>expires) return "Review the current offers";
        mine.ready=true;
        if(!offers[1-rillSlot].ready) return "Waiting for partner";
        CItem* items[2]={};
        uint8 dest[2]={};
        for(unsigned i=0;i<2;++i)
        {
            auto o=offers[i];
            if(!o.slot) continue;
            items[i]=valid(i,o);
            auto* bag=seats[1-i]->getStorage(LOC_INVENTORY);
            for(unsigned j=1;j<=bag->GetSize();++j) if(!bag->GetItem(uint8(j))) {dest[i]=uint8(j);break;}
            if(!items[i] || !dest[i]) {reset("Changed or full"); return result;}
        }
        bool ok=sql->Query("START TRANSACTION")!=SQL_ERROR;
        for(unsigned i=0;i<2 && ok;++i) if(items[i])
            ok=sql->Query("UPDATE char_inventory SET charid=%u,slot=%u WHERE charid=%u AND location=0 AND slot=%u AND itemid=%u AND quantity=%u AND bazaar=0",
                seats[1-i]->id,unsigned(dest[i]),seats[i]->id,offers[i].slot,offers[i].item,offers[i].qty)!=SQL_ERROR && sql->AffectedRows()==1;
        if(!ok || sql->Query("COMMIT")==SQL_ERROR)
        {
            sql->Query("ROLLBACK"); reset("Transfer failed"); return result;
        }
        for(unsigned i=0;i<2;++i) if(items[i])
        {
            seats[i]->getStorage(LOC_INVENTORY)->InsertItem(nullptr,uint8(offers[i].slot));
            seats[1-i]->getStorage(LOC_INVENTORY)->InsertItem(items[i],dest[i]);
        }
        reset("Completed");
        return result;
    }
};
static RillTrade tradeDesk;
template<unsigned Slot> static int32 rillSeat()
{
    static std::string session;
    static unsigned last = 0;
    static unsigned handled = 0;
    auto& player=seats[rillSlot];
    static auto checked = server_clock::now();
    static auto seen = server_clock::now();
    static auto loading = seen;
    const auto now = server_clock::now();
    if (!session.empty() && now - seen > 4s && now>loading)
    {
        session.clear();
        if (player) player->leave();
        tradeDesk.reset("Offline");
        player.reset();
        std::ofstream(rillFile("rill-player.tsv"),std::ios::trunc);
        last = 0;
        std::ofstream(rillFile("rill.out"), std::ios::trunc) << "offline\n";
    }
    std::ifstream input(rillFile("rill.in"));
    std::string key;
    unsigned id, frame, motion;
    float x, y, z, yaw;
    if (!(input >> key >> id >> frame >> x >> y >> z >> yaw >> motion) ||
        key.size() != 32 || key.find_first_not_of("0123456789abcdef") != std::string::npos ||
        !(std::abs(x) < 90000 && std::abs(y) < 90000 && std::abs(z) < 90000 &&
          std::abs(yaw) <= 360) || motion < 1 || motion > 4)
        return 0;
    unsigned seq=0, npc=0, op=0, choice=0;
    bool action = (input >> seq >> npc >> op >> choice) && seq > handled && (((op>=6 && op<=18) && npc==17719296) || ((op==4 || op==5) && (npc>>12)==4196) || (op <= 3 && ((npc >> 12) == 4326 || npc == 17723397 || npc == 17187490)));
    if (session==key && frame<=last) return 0;
    if (session != key || now - checked > 10s || action)
    {
        auto rill_db = std::make_unique<SqlConnection>();
        if (rill_db->Query("SELECT c.accid FROM rill_training t JOIN chars c ON c.accid=t.accid AND c.charid=t.charid WHERE t.ticket='%s' AND c.charid=%u AND t.expires>NOW() AND NOT EXISTS (SELECT 1 FROM accounts_sessions a WHERE a.charid=c.charid AND (a.server_addr<>0 OR a.client_port<>49731))", key.c_str(), id) == SQL_ERROR || rill_db->NextRow() != SQL_SUCCESS)
            return 0;
        checked = now;
        if (session != key)
        {
            auto& partner=seats[1-rillSlot];
            if (partner && (partner->id==id || partner->accid==rill_db->GetUIntData(0))) return 0;
            tradeDesk.reset("Idle");
            for(auto& q:tradeDesk.prices[rillSlot]) q={};
            if (player) player->leave();
            player = std::make_unique<RillPlayer>();
            player->id = id;
            player->accid = rill_db->GetUIntData(0);
            // Local seats need real session rows for accounts_parties. Reclaim only our offline marker.
            sql->Query("DELETE FROM accounts_sessions WHERE accid=%u AND server_addr=0 AND client_port=49731", player->accid);
            if (sql->Query("INSERT INTO accounts_sessions(accid,charid,client_port) VALUES(%u,%u,49731)",player->accid,id)==SQL_ERROR)
            {
                player.reset();
                session.clear();
                return 0;
            }
            player->load();
            handled=0;
            session = key;
            last = 0;
        }
    }
    if (!player || player->id != id || frame <= last) return 0;
    player->pulse=now;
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
    unsigned chatSeq=0;
    std::string words;
    if (!action && (input>>chatSeq>>words) && chatSeq>player->saySeq && words.size()<=480 &&
        words.size()%2==0 && words.find_first_not_of("0123456789abcdef")==std::string::npos)
    {
        player->saySeq=chatSeq;
        if(words.rfind("2f6c20",0)==0)
        {
            std::string digits;
            unsigned pos=6;
            for(;pos+1<words.size() && words.substr(pos,2)!="20";pos+=2)
            {
                if(words[pos]!='3' || words[pos+1]>'9' || digits.size()>=10) return 0;
                digits+=words[pos+1];
            }
            if(!digits.empty() && pos+2<words.size() && seats[1-rillSlot])
            {
                auto& peer=*seats[1-rillSlot];
                if(sql->Query("SELECT l.linkshellid FROM linkshells l JOIN char_inventory i ON l.linkshellid=CONV(HEX(REVERSE(LEFT(i.extra,4))),16,10) WHERE l.broken=0 AND l.linkshellid=%s AND i.itemid IN (513,514,515) AND i.charid IN (%u,%u) GROUP BY l.linkshellid HAVING COUNT(DISTINCT i.charid)=2",digits.c_str(),player->id,peer.id)!=SQL_ERROR && sql->NextRow()==SQL_SUCCESS)
                {
                    peer.heard="<"+player->GetName()+">:"+words.substr(pos+2);
                    ++peer.heardSeq;
                }
            }
        }
        else if(tradeDesk.inRange(20))
        {
            auto& peer=*seats[1-rillSlot];
            peer.heard=player->GetName()+":"+words;
            ++peer.heardSeq;
        }
    }
    // InsertPC does not start a timer. Advance dormant zones
    // on the map thread, deferring to normal zone timers whenever present.
    static auto nextPopulation = now;
    if (now >= nextPopulation)
    {
        nextPopulation=now+200ms;
        if (!rillSlot || !seats[0] || now-seats[0]->pulse>1s) for (uint16 area : {100,231})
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
            std::ofstream b(rillFile("rill-battle.tsv"),std::ios::trunc);
            b<<id<<' '<<player->health.hp<<' '<<player->GetMaxHP()<<' '<<unsigned(player->GetMLevel())
             <<' '<<player->jobs.exp[player->GetMJob()]<<' '<<player->GetBattleTargetID()<<' '<<player->swings
             <<' '<<player->GetLocalVar("RillAttacker")<<' '<<player->GetLocalVar("RillIncoming");
            auto bag=player->getStorage(LOC_INVENTORY);
            for(int i=0;i<=bag->GetSize();++i)
                if(auto item=bag->GetItem(uint8(i))) b<<' '<<item->getID()<<':'<<item->getQuantity();
            b<<" END\n";
            player->clearPacketList();
        }
        if (tradeDesk.result=="Review" && (!tradeDesk.inRange() || now>tradeDesk.expires)) tradeDesk.reset("Expired");
        tradeDesk.publishMarket();
        std::ofstream social(rillFile("rill-peer.tsv"),std::ios::trunc);
        social<<id<<' '<<tradeDesk.revision<<' '<<(tradeDesk.inRange(20)?seats[1-rillSlot]->GetName():"-")<<' ';
        for(unsigned i:{rillSlot,1-rillSlot})
        {
            auto o=tradeDesk.offers[i];
            social<<o.item<<' '<<o.qty<<' '<<o.ready<<' ';
        }
        social<<player->heardSeq<<' '<<player->heard<<' ';
        auto& other=tradeDesk.inRange(20)?*seats[1-rillSlot]:*player;
        social<<other.loc.p.x<<' '<<other.loc.p.z<<' '<<other.loc.p.y<<' '<<other.GetLocalVar("RillMotion")<<' ';
        social<<tradeDesk.inRange()<<' '<<unsigned(other.loc.p.rotation)<<' ';
        bool paired=player->west && player->PParty && seats[1-rillSlot] && player->PParty==seats[1-rillSlot]->PParty;
        if (player->inviteUntil<now || !seats[1-rillSlot] || player->invitedBy!=seats[1-rillSlot]->id) player->invitedBy=0;
        social<<player->invitedBy<<' ';
        if (paired)
        {
            auto& ally=*seats[1-rillSlot];
            social<<ally.GetName()<<' '<<ally.health.hp<<' '<<ally.GetMaxHP()<<' '<<ally.health.mp<<' '<<ally.health.tp<<' ';
        }
        else social<<"- 0 0 0 0 ";
        social<<tradeDesk.result<<" END\n";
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
        if(op==17 || op==18) reply=tradeDesk.market(op,choice);
        else if (op==16)
        {
            auto& other=seats[1-rillSlot];
            reply="Both players must be nearby in West Ronfaure";
            if (choice==2 && player->PParty)
            {
                player->PParty->DisbandParty();
                reply="Party disbanded";
            }
            else if (choice==3) {player->invitedBy=0;reply="Invitation declined";}
            else if (tradeDesk.inRange(20) && player->west && other->west &&
                     player->health.hp>0 && other->health.hp>0 && !player->PParty && !other->PParty)
            {
                if (choice==0)
                {
                    other->invitedBy=player->id;
                    other->inviteUntil=now+60s;
                    reply="Invitation sent";
                }
                else if (choice==1 && player->invitedBy==other->id && now<player->inviteUntil)
                {
                    auto* party=new CParty(other.get());
                    party->AddMember(player.get());
                    player->invitedBy=other->invitedBy=0;
                    reply="Party formed";
                }
                else reply="No active invitation";
            }
        }
        else if (op>=13) reply=tradeDesk.act(op,choice);
        else if (op==12)
        {
            unsigned ws=choice/10000,tid=choice%10000;
            reply="Weapon skill unavailable";
            if (player->west && player->health.hp>0 && ws && ws<256 && tid && tid<4096 &&
                player->SpawnMOBList.count((4196u<<12)+tid) && charutils::hasWeaponSkill(player.get(),uint16(ws)))
            {
                if(player->health.tp<1000) reply="Not enough TP";
                else if(player->GetBattleTargetID()!=tid) reply="Engage the selected enemy first";
                else reply=player->PAI->WeaponSkill(uint16(tid),uint16(ws)) ? "Weapon skill started" : "Cannot use weapon skill";
            }
        }
        else if (op==6) reply=player->changeGear(choice);
        else if (op==7 || op==8) reply=player->transfer(choice,op==7);
        else if (op==9 || op==10)
        {
            unsigned id=choice/10000, target=choice%10000;
            reply="Action unavailable";
            if (!player->west) reply="Enter West Ronfaure first.";
            else if (target==9999 && op==10 && id && id<1024 && player->PParty &&
                     seats[1-rillSlot] && seats[1-rillSlot]->PParty==player->PParty && player->health.hp>0 &&
                     charutils::hasSpell(player.get(),uint16(id)))
            {
                reply=player->PAI->Cast(seats[1-rillSlot]->targid,static_cast<SpellID>(id)) ? "Casting started" : "Cannot cast";
            }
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
                        bool failed=craft->getQuantity(0)==synthutils::SYNTHESIS_FAIL;
                        synthutils::sendSynthDone(player.get(),false);
                        reply=failed?"Synthesis resolved. Crystal lost.":"Synthesis resolved. Check Items.";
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
            auto result=interact(rillSlot,CLuaBaseEntity(player.get()),npc,op,choice,pose.x,pose.y,pose.z,key,counts);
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
        if (op==3 && reply.rfind("travel",0)==0) {player->area=choice;tradeDesk.reset("Zone changed");}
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
        std::ofstream(rillFile("rill.reply"),std::ios::trunc) << seq << '\t' << npc << '\t' << reply << "\tEND\n";
    }
    std::ofstream out(rillFile("rill.out"), std::ios::trunc);
    auto& current=player->loc.p;
    out << id << ' ' << frame << ' ' << current.x << ' ' << current.y << ' ' << current.z
        << ' ' << static_cast<unsigned>(current.rotation) << ' ' << player->GetLocalVar("RillMotion") << '\n';
    return 0;
}

static int32 rill_tick(time_point, CTaskMgr::CTask*)
{
    rillSlot=0; rillSeat<0>();
    rillSlot=1; rillSeat<1>();
    return 0;
}
