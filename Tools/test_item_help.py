"""Test the supplied item format and both panels using a synthetic DAT record."""
from pathlib import Path
from struct import pack_into
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'Content/Python'))
from character_state import Item, Player
from export_item_help import records, plain
import item_help


def fixture(gear=True, corrupt=False):
    rec = bytearray(3072)
    base = 56 if gear else 28
    pack_into('<H2xH2xH', rec, 0, 42, 0xc800 if gear else 0, 4 if gear else 8)
    pack_into('<H2xHI', rec, 14, 40, 510, 1 << 18)
    pack_into('<I', rec, base, 5)
    start = 44
    for index, text in enumerate((b'Clock. Arm', None, b'clockwork arm', b'arms', b'Test line\nSecond line.\n')):
        pack_into('<II', rec, base+4+index*8, start, int(text is None))
        if text is None:
            start += 4
            continue
        rec[base+start] = 1
        pos = base+start+28
        rec[pos:pos+len(text)] = text
        start += 28+((len(text)+4)//4)*4
    if corrupt:
        pack_into('<I', rec, base+36, 640)
    data = rec.translate(bytes((v >> 3) | (v << 5 & 255) for v in range(256)))
    return dict(records(data, 42, base))


class ItemHelpTests(unittest.TestCase):
    def test_gear_fields_and_carried_requirements(self):
        with patch.object(item_help, 'ITEMS', fixture()):
            self.assertEqual(item_help.flags(42), 0xc800)
            self.assertTrue(item_help.is_gear(42))
            self.assertEqual(item_help.short_name(42, str), 'Clock. Arm')
            self.assertEqual(item_help.details(42),
                             ['Clockwork arm', 'All Races', 'Test line', 'Second line.', 'Lv.40 PUP'])
            live = Item(1, 42, 1, 1, 4, 32, 3)
            self.assertEqual(item_help.details(42, live)[-1], 'Lv.32 WAR/MNK')

    def test_special_glyphs(self):
        self.assertEqual(plain(b'\x81E\xef!+6\n\xef&-1'), '•Wind+6\nDark-1')

    def test_unusable_resources(self):
        with self.assertRaises(ValueError):
            fixture(corrupt=True)
        with self.assertRaises(ValueError):
            list(records(b'bad', 42, 28))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'ItemHelp.json'
            self.assertEqual(item_help.load(path), {})
            path.write_text('{"42":[0,"",1]}')
            self.assertEqual(item_help.load(path), {})
        with patch.object(item_help, 'ITEMS', {}):
            self.assertEqual(item_help.details(42), [])
            self.assertEqual(item_help.flags(42), 0)
            self.assertEqual(item_help.short_name(42, str), '42')

    def test_inventory_and_storage_use_the_same_tooltip(self):
        with patch.dict(sys.modules, {'unreal': MagicMock()}), patch.object(item_help, 'ITEMS', fixture(False)):
            from character_menu import Menu
            from client_storage import Storage
            player = Player(7, 'Test', 1, 10, 0, 0, [], [], 60, 0, {1: Item(1, 42, 6, 12, 0, 0, 0)}, {})
            menu = SimpleNamespace(tab='Inventory', source=MagicMock(), pending=0, until=0, view=None)
            city = SimpleNamespace(clock=1, talk=SimpleNamespace(item=str))
            info, action = Menu.describe(menu, player, 1, str)
            self.assertEqual(info, ['Clockwork arm', 'Test line', 'Second line.'])
            self.assertEqual(action, '')
            store = Storage(7, 'Mog Wardrobe')
            store.contents = (40, [(3, 42, 2)])
            store.next = 2
            store.tick(city, menu, player, '')
            self.assertEqual(menu.view[2][0], 'Clock. Arm')
            self.assertEqual(menu.view[2][10], 'Clock. Arm')
            self.assertEqual(menu.view[4], info)
            self.assertEqual(menu.view[10][10], '6')


if __name__ == '__main__':
    unittest.main()
