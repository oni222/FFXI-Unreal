"""Local English names and help panels. Item actions still use the live snapshot."""
import json
from pathlib import Path

from character_state import JOBS


def load(path):
    try:
        data = json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {key: row for key, row in data.items()
            if isinstance(row, list) and len(row) == 7
            and all(isinstance(s, str) for s in row[:3]) and row[0] and row[1]
            and all(type(n) is int and n >= 0 for n in row[3:])}


ITEMS = load(Path(__file__).resolve().parents[2]/'Saved/ItemHelp.json')
RACES = {
    510: 'All Races', 298: 'All Males', 212: 'All Females',
    2: 'Hume Male', 4: 'Hume Female', 6: 'Hume',
    8: 'Elvaan Male', 16: 'Elvaan Female', 24: 'Elvaan',
    32: 'Tarutaru Male', 64: 'Tarutaru Female', 96: 'Tarutaru',
    128: 'Mithra', 256: 'Galka',
}


def short_name(ident, fallback):
    item = ITEMS.get(str(ident))
    return item[0] if item else fallback(str(ident))


def flags(ident):
    item = ITEMS.get(str(ident))
    return item[3] if item else 0


def is_gear(ident):
    item = ITEMS.get(str(ident))
    return bool(item and item[4])


def details(ident, carried=None):
    """Use local requirements for stored gear, and live ones when carried."""
    record = ITEMS.get(str(ident))
    if not record or not record[2]:
        return []
    _, title, body, _, races, level, jobs = record
    info = [title]
    if races in RACES:
        info.append(RACES[races])
    info.extend(body.splitlines())
    if carried and carried.id == ident and carried.mask:
        level, jobs = carried.level, carried.jobs
    if level and jobs:
        allowed = [job for bit, job in enumerate(JOBS[1:]) if jobs & (1 << bit)]
        label = 'All Jobs' if len(allowed) == len(JOBS)-1 else '/'.join(allowed)
        info.append(f'Lv.{level} {label}')
    return info
