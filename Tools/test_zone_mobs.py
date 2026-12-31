"""Check fixed look selection and export guards without Unreal or game data."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

with patch.dict(sys.modules,{'play':Mock()}):
    import export_zone_mobs as mobs


def block(kind, name=b'abcd'):
    data=bytearray(32)
    struct.pack_into('<4sI',data,0,name,kind|(2<<7))
    struct.pack_into('<Hf',data,20,12,.5)
    return bytes(data)


class ExportTests(unittest.TestCase):
    def test_ghrah_shared_body(self):
        def look(kind,model):
            return kind+model.to_bytes(2,'little').hex().upper()+'00'*16
        for model in range(1161,1170):
            self.assertEqual(mobs.body_look(look('0600',model)),look('0000',1160))
            self.assertIsNone(mobs.body_look(look('0100',model)))
        for model in (0,1160,1170,1603):
            self.assertIsNone(mobs.body_look(look('0600',model)))
        self.assertIsNone(mobs.body_look(look('0600',1161)[:-2]+'FF'))
        self.assertIsNone(mobs.body_look('06008904'))
        self.assertIsNone(mobs.body_look(look('0000',0)))
        self.assertEqual(mobs.body_look(look('0000',1157)),look('0000',1157))

    def test_clips(self):
        mesh=block(41)+block(42)
        idle=block(43,b'idl0')
        self.assertIsNone(mobs.select_clips(idle))
        self.assertIsNone(mobs.select_clips(mesh))
        self.assertEqual(mobs.select_clips(mesh+block(43,b'unus')+idle),
                         (mesh+idle,[['idl0',12,.5]]))
        with self.assertRaises(ValueError):
            mobs.select_clips(mesh+b'123')

    def test_common_and_cached_export(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(mobs,'root',Path(temp)):
            tools=Path(temp)/'Tools'
            tools.mkdir()
            for f in ('NPC230','TravelNPCs','Population'):
                (tools/(f+'.json')).write_text('{}')
            archive=Mock()
            archive.read.return_value=block(41)+block(42)+block(43,b'idl0')
            rows='100\t41\t00008504\n101\t42\t00000E02\n102\t42\t00000E02\n103\t43\t06008904'
            def convert(cmd,**kwargs):
                target=cmd[3]
                target.write_bytes(b'Vertices PolygonVertexIndex AnimationStack')
                (target.parent/'skin.png').write_bytes(b'data')
            with patch.object(mobs,'sql',return_value=rows), patch.object(mobs,'resolve',return_value='fixed.dat'), \
                 patch.object(mobs.subprocess,'run',side_effect=convert) as export, \
                 patch.object(mobs.subprocess,'CREATE_NO_WINDOW',0,create=True):
                mobs.prepare(archive,0,1)
                manifest=Path(temp)/'Saved/NPC230/Zone0.json'
                self.assertEqual(list(json.loads(manifest.read_text())),['101'])
                mobs.prepare(archive,0,3)
                self.assertEqual(list(json.loads(manifest.read_text())),['101','100'])
                self.assertEqual(export.call_count,2)
                target=manifest.parent/'Zone0/N101/N101.fbx'
                target.write_bytes(b'AnimationStack')
                self.assertFalse(mobs.usable_mesh(target))


if __name__=='__main__':
    unittest.main()
