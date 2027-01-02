"""Check the local UE checkout and generated data without launching or modifying them."""
import json
import os
import shutil
import sys
from pathlib import Path


def _load_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (ValueError, OSError):
        return None


def _has_editor(engine, win64):
    bin_dir = engine / "Binaries" / ("Win64" if win64 else "Linux")
    names = ("UnrealEditor.exe", "UnrealEditor-Cmd.exe") if win64 else ("UnrealEditor", "UnrealEditor-Cmd")
    return any((bin_dir / n).is_file() for n in names)


def _bundled_python(engine):
    if os.name != "nt":
        return None
    return (engine / "Binaries" / "ThirdParty" / "Python3" / "3.13" / "Win64" / "python.exe").is_file()


def _zone_cache(saved):
    cache = saved / "ZoneCache"
    if not cache.is_dir():
        return set()
    result = set()
    for entry in cache.iterdir():
        if not entry.is_dir() or not entry.name.isascii() or not entry.name.isdigit():
            continue
        if (entry / "ready.json").is_file() and (entry / "City.obj").is_file():
            result.add(entry.name)
    return result


def _builtin_zones(root):
    result = set()
    if (root / "Content" / "West" / "WestRonfaure.umap").is_file():
        result.add("100")
    if (root / "Content" / "Sandy" / "SouthernSanDoria.umap").is_file():
        result.add("230")
    if (root / "Content" / "Northern" / "NorthernSanDoria.umap").is_file():
        result.add("231")
    return result


def _map_pages(saved):
    data = _load_json(saved / "MapPages" / "pages.json")
    if not isinstance(data, dict):
        return 0, 0
    pages_dir = saved / "MapPages"
    origins_data = _load_json(saved.parent / "Content" / "Python" / "map_origins.json")
    origins = set()
    if isinstance(origins_data, dict):
        origins = set(origins_data.keys())
    count = 0
    with_origin = 0
    for key in data:
        if not key.isascii() or not key.isdigit():
            continue
        if (pages_dir / f"{key}.png").is_file():
            count += 1
            if key in origins:
                with_origin += 1
    return count, with_origin


def _windows_sdk():
    base = os.environ.get("ProgramFiles(x86)")
    if not base:
        return False
    inc = Path(base) / "Windows Kits" / "10" / "Include"
    if not inc.is_dir():
        return False
    try:
        for ver in inc.iterdir():
            if not ver.is_dir():
                continue
            parts = ver.name.split(".")
            if len(parts) != 4 or not all(p.isascii() and p.isdigit() for p in parts):
                continue
            if (ver / "um" / "Windows.h").is_file():
                if tuple(map(int, parts)) >= (10, 0, 22621, 0):
                    return True
    except OSError:
        return False
    return False


def _catalog_zones(root):
    data = _load_json(root / "Content" / "Python" / "zones.json")
    if not isinstance(data, dict):
        return set()
    return {str(k) for k in data.keys() if str(k).isdigit()}


def inspect_project(root, engine):
    root = Path(root)
    engine = Path(engine)
    saved = root / "Saved"
    zone_cache = _zone_cache(saved)
    builtin = _builtin_zones(root)
    catalog = _catalog_zones(root)
    covered = (zone_cache | builtin) & catalog
    login_plugin = (root / "Plugins" / "RillLogin" / "RillLogin.uplugin").is_file()
    map_count, map_with_origin = _map_pages(saved)
    return {
        "editor": _has_editor(engine, os.name == "nt"),
        "unreal_build_tool": (engine / "Binaries" / "DotNET" / "UnrealBuildTool" / "UnrealBuildTool.dll").is_file(),
        "bundled_python": _bundled_python(engine),
        "git": shutil.which("git") is not None,
        "uproject": (root / "Rill.uproject").is_file(),
        "rill_login_plugin": login_plugin,
        "zone_cache_pairs": len(zone_cache),
        "builtin_zones": sorted(builtin),
        "catalog_zones": len(catalog),
        "catalog_zones_covered": len(covered),
        "map_pages": map_count,
        "map_pages_with_origin": map_with_origin,
        "item_help": (saved / "ItemHelp.json").is_file(),
        "item_badges": (saved / "ItemBadges.png").is_file(),
        "ability_help": (saved / "AbilityHelp.json").is_file(),
        "action_icons": (saved / "ActionIcons.json").is_file(),
        "windows_sdk": _windows_sdk() if os.name == "nt" else None,
    }


def main():
    root = Path(__file__).resolve().parents[1]
    override = os.environ.get("UE59_ROOT")
    if override:
        engine = Path(override) / "Engine"
    elif os.name == "nt":
        engine = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Epic Games" / "UE_5.9" / "Engine"
        if not engine.is_dir():
            engine = Path.home() / "Epic Games" / "UE_5.9" / "Engine"
    else:
        engine = Path("/usr/lib/unreal-engine-5.9/Engine")
    print(json.dumps(inspect_project(root, engine), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
