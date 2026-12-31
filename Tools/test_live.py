"""Exercise route log and capture validation without launching the client."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import struct
import unittest
import zlib

if __package__:
    from . import check_live
else:
    import check_live


def png():
    def chunk(tag,data):
        return (struct.pack('>I',len(data))+tag+data+
                struct.pack('>I',zlib.crc32(tag+data)))
    header=struct.pack('>IIBBBBB',1,1,8,6,0,0,0)
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+
            chunk(b'IDAT',zlib.compress(bytes(5)))+chunk(b'IEND',b''))


def entry(zone=35,number=1,mode='MOVE_WALKING'):
    return (f'LogPython: RillTalk 481 17719296 3 {zone+300}\n'
            f'LogPython: RillArrival {zone} 0 0 0\n'
            f'LogPython: RouteTest live {zone} {{x: -20, y: 35.6, z: 80}} '
            f'nearby=5 mode=<MovementMode.{mode}: 1>\n'
            f'Tracing Screenshot "ScreenShot{number:05d}" taken with size: 1 x 1\n')


class TestLive(unittest.TestCase):
    def setUp(self):
        workspace=TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root=Path(workspace.name)
        self.enterContext(patch.object(check_live,'root',self.root))
        folder=self.root/'Saved/Screenshots/WindowsEditor'
        folder.mkdir(parents=True)
        self.capture=folder/'ScreenShot00001.png'
        self.capture.write_bytes(png())

    def log(self,text,name='run.log',ultra=True):
        path=self.root/name
        path.write_text((f'LogPython: Rill Ultra {[4]*11}\n' if ultra else '')+text)
        return path

    def test_retest_replaces_only_requested_zone(self):
        first=self.log(entry(mode='MOVE_FALLING')+entry(77,2))
        second=self.log(entry(),name='retry.log')
        (self.capture.parent/'ScreenShot00002.png').write_bytes(png())
        self.assertEqual(check_live.audit([first],[35,77])['review'],[35])
        result=check_live.audit([first,second],[35,77])
        self.assertEqual(result['passed'],2)
        self.assertEqual([r['log'] for r in result['entries']],['retry.log','run.log'])

    def test_failed_transfer_invalidates_old_pass(self):
        retry=self.log('LogPython: RillTalk 10 17719296 3 335\n'
                       'LogPython: Error: Transfer failed 35\n',name='retry.log')
        self.assertEqual(check_live.audit([self.log(entry()),retry],[35])['missing'],[35])

    def test_no_ultra_or_mismatched_zone(self):
        for text,ultra in [(entry(),False),(entry().replace('live 35','live 77'),True)]:
            result=check_live.audit([self.log(text,ultra=ultra)],[35])
            self.assertEqual(result['review'],[35])

    def test_corrupt_and_wrong_size_captures(self):
        valid=png()
        for data in (b'partial',valid[:-1],valid[:-17]+b'\0\0\0\0'+valid[-13:]):
            self.capture.write_bytes(data)
            self.assertFalse(check_live.valid_capture(self.capture,1,1))
        self.capture.write_bytes(valid)
        self.assertFalse(check_live.valid_capture(self.capture,2,1))

    def test_map_does_not_replace_missing_gameplay_shot(self):
        log=self.log(entry(number=2)+'Tracing Screenshot "ScreenShot00001" taken with size: 1 x 1\n')
        result=check_live.audit([log],[35])
        self.assertEqual(result['review'],[35])
        self.assertEqual(result['entries'][0]['invalid_captures'],['ScreenShot00002.png'])

    def test_reused_capture_does_not_count_twice(self):
        first=self.log(entry())
        second=self.log(entry(77),name='retry.log')
        result=check_live.audit([first,second],[35,77])
        self.assertEqual(result['review'],[35])
        self.assertEqual(result['passed'],1)

    def test_linux_editor_capture(self):
        self.capture.parent.rename(self.capture.parent.with_name('LinuxEditor'))
        self.assertEqual(check_live.audit([self.log(entry())],[35])['passed'],1)

    def test_subset_keeps_full_report_and_honors_output(self):
        full=self.root/'Saved/LiveZones.json'
        full.write_text('original')
        args=[str(self.log(entry()+entry(77,2))),'--expect','35']
        check_live.main(args)
        self.assertEqual(full.read_text(),'original')
        subset=full.with_name('LiveZones-subset.json')
        self.assertEqual([e['zone'] for e in json.loads(subset.read_text())['entries']],[35])
        custom=self.root/'runs/result.json'
        check_live.main(args+['--output',str(custom)])
        self.assertEqual(subset.read_bytes(),custom.read_bytes())


if __name__=='__main__': unittest.main()
