#pragma once
#include <fstream>
#include <cmath>
#include "entities/charentity.h"

// One-player development arena. Never write Unreal coordinates into world zones.
static int32 rill_tick(time_point, CTaskMgr::CTask*)
{
    static std::string session;
    static unsigned last = 0;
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
        !(std::abs(x) < 40000 && std::abs(y) < 40000 && std::abs(z) < 40000 &&
          std::abs(yaw) <= 360) || motion < 1 || motion > 4)
        return 0;
    if (session != key || now - checked > 10s)
    {
        auto rill_db = std::make_unique<SqlConnection>();
        if (rill_db->Query("SELECT c.accid,c.charname FROM rill_training t JOIN chars c ON c.accid=t.accid AND c.charid=t.charid WHERE t.ticket='%s' AND c.charid=%u AND t.expires>NOW() AND NOT EXISTS (SELECT 1 FROM accounts_sessions a WHERE a.charid=c.charid)", key.c_str(), id) == SQL_ERROR || rill_db->NextRow() != SQL_SUCCESS)
            return 0;
        checked = now;
        if (session != key)
        {
            player = std::make_unique<CCharEntity>();
            player->id = id;
            player->accid = rill_db->GetUIntData(0);
            player->SetName(rill_db->GetStringData(1));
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
    std::ofstream out("rill.out", std::ios::trunc);
    out << id << ' ' << frame << ' ' << pose.x << ' ' << pose.y << ' ' << pose.z
        << ' ' << static_cast<unsigned>(pose.rotation) << ' ' << player->GetLocalVar("RillMotion") << '\n';
    return 0;
}
