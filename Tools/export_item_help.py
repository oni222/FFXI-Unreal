"""Extract English item names, tooltips and equipment requirements from local DATs."""
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ROW_SIZE = 3072
# File, first item ID, start of the relative string directory within each record.
TABLES = (
    ('118/106.dat', 0, 24), ('118/107.dat', 4096, 28), ('118/110.dat', 8192, 24),
    ('301/115.dat', 8704, 24), ('118/109.dat', 10240, 44), ('118/108.dat', 16384, 56),
    ('286/73.dat', 23040, 44), ('288/80.dat', 29696, 40),
)
# Same byte layout as export_icons.py. The text area ends before the icon data.
ROTATE = bytes((i >> 5) | (i << 3 & 255) for i in range(256))
ELEMENTS = ('Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark')


def plain(raw):
    # Element icons use private two-byte codes. Use the element name where
    # the viewport's text renderer has no matching inline icon.
    if b'\xef' in raw:
        for i, element in enumerate(ELEMENTS, 0x1f):
            raw = raw.replace(bytes((0xef, i)), element.encode('ascii'))
    raw = raw.replace(b'\x85E', b'...').replace(b'\x87\xb3', b'"')
    text = raw.decode('cp932').replace('～', '~').replace('　', ' ').replace('・', '•')
    return '\n'.join(line.rstrip() for line in text.splitlines()).strip()


def field(record, base, index):
    start = base + unpack_from('<I', record, base+4+8*index)[0]
    end = base + unpack_from('<I', record, base+12+8*index)[0] if index < 4 else 640
    if not base+44 <= start < start+28 < end <= 640 or record[start] != 1:
        raise ValueError('Invalid item text offset')
    value, terminator, _ = record[start+28:end].partition(b'\0')
    if not terminator:
        raise ValueError('Unterminated item text')
    return plain(value)


def records(data, first, base):
    if not data or len(data) % ROW_SIZE:
        raise ValueError('Incomplete item table')
    for offset in range(0, len(data), ROW_SIZE):
        record = data[offset:offset+640].translate(ROTATE)
        ident, flags, kind = unpack_from('<H2xH2xH', record)
        if ident != first + offset//ROW_SIZE or unpack_from('<II', record, base) != (5, 44):
            raise ValueError(f'Unexpected English item record at {first}+{offset//ROW_SIZE}')
        short = field(record, base, 0)
        if not ident or short in ('', '.'):
            continue
        title = field(record, base, 2)
        body = field(record, base, 4)
        if title in ('', '.'):
            title = short
        # DAT job bits start at 1. The live inventory snapshot starts at 0.
        level = races = jobs = 0
        if kind in (4, 5):
            level, races, jobs = unpack_from('<H2xHI', record, 14)
            jobs >>= 1
        yield str(ident), [short, title[:1].upper()+title[1:], body if body != '.' else '',
                           flags, races, level, jobs]


def build(archive, destination=ROOT/'Saved/ItemHelp.json'):
    result = {}
    with ZipFile(archive) as source:
        paths = {p.lower(): p for p in source.namelist()}
        for filename, first, base in TABLES:
            path = paths.get('rom/'+filename)
            if path is None:
                if first in (0, 4096, 10240, 16384):
                    raise ValueError(f'Missing item table ROM/{filename}')
                continue
            result.update(records(source.read(path), first, base))
    if result.get('4098', [''])[0] != 'Wind Crystal':
        raise ValueError('Missing English item names')
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, separators=(',', ':')), encoding='utf8')
    print(len(result), 'item names and', sum(bool(v[2]) for v in result.values()),
          'descriptions saved to', destination)


if __name__ == '__main__':
    build(sys.argv[1])
