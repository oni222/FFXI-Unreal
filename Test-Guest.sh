#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
: "${UE59_ROOT:?Set UE59_ROOT to the Linux Unreal Engine 5.9 directory}"
engine="$UE59_ROOT/Engine"
if [[ ! -f Plugins/RillLogin/Binaries/Linux/libUnrealEditor-RillLogin.so ]]; then
    bash "$engine/Build/BatchFiles/Linux/Build.sh" UnrealEditor Linux Development \
        "-Project=$PWD/Rill.uproject" "-Plugin=$PWD/Plugins/RillLogin/RillLogin.uplugin" -NoHotReloadFromIDE
fi
exec python3 -u Server/lan_guest.py "$engine/Binaries/Linux/UnrealEditor"
