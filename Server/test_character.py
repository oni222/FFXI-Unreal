"""Offline contract tests for the local character adapter and desktop bridge."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"Content/Python"))
from character_state import LocalPlayer, parse
from play import Link

FRAME = """RILL1 7 9 Example 1 1 0 0 65 500 25 31 0 0 0 8 7 6 7 5 5 6 12 18 3 3 30
I 0 65535 100 999999999 0 0 0
I 1 12631 1 1 32 1 4194303
I 2 16534 1 1 3 1 2209777
E 5 0 1 12631
END 7""".replace(" ", "\t")


class InventoryTest(unittest.TestCase):
    def test_snapshot(self):
        p = parse(FRAME)
        self.assertEqual(p.gil, 100)
        self.assertEqual(p.vitals, [25,31,0,0,0,3000,65,500])
        self.assertEqual(p.attributes[8], 18)
        self.assertEqual(len(p.inventory), 2)
        self.assertEqual(p.worn(p.inventory[1]), 5)
        self.assertEqual(p.inventory[2].destinations(), [0,1])

    def test_torn_and_invalid(self):
        for data in (FRAME[:-6], FRAME.replace("END\t7", "END\t8"),
                     FRAME.replace("I\t2", "I\t1"), FRAME.replace("E\t5", "E\t16")):
            with self.assertRaises(ValueError):
                parse(data)

    def test_equipment_must_match_bag(self):
        for slot in (1,2,3):
            with self.assertRaises(ValueError):
                parse(FRAME.replace("E\t5\t0\t1\t12631",f"E\t5\t0\t{slot}\t16534"))

    def test_action_routes(self):
        link = Link.__new__(Link)
        for slot in (0,5,15):
            for source in (0,1,80):
                line = LocalPlayer.command(17,slot,source,16534)
                link.update("LogPython: "+line)
                self.assertEqual(link.request, f"17 17719296 6 {165340000+slot*100+source}")
        for line in ("18 17719296 3 100","19 17186822 4 0","20 17187490 2 1"):
            link.update("LogPython: RillTalk "+line)
            self.assertEqual(link.request,line)
        for line in ("21 17719296 3 10000","22 17187490 6 1234567"):
            link.update("LogPython: RillTalk "+line)
            self.assertEqual(link.request,"20 17187490 2 1")
        for dest,source in ((16,1),(0,81),(-1,0)):
            with self.assertRaises(ValueError):
                LocalPlayer.command(17,dest,source,16534)


if __name__ == "__main__":
    unittest.main()
