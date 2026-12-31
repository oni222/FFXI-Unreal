"""Offline checks for exact model matching and local and guest population feeds."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

root=Path(__file__).resolve().parents[1]
sys.path.extend([str(root/'Server'),str(root/'Content/Python')])
with patch.dict(sys.modules,{'unreal':Mock(),'local':Mock(server=Path('server'))}):
    import city_live, play, remote


class PopulationTests(unittest.TestCase):
    def test_battle_heartbeat(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'rill-battle.tsv'
            self.assertFalse(city_live.battle_active(path,0))
            path.write_text('1 23 25 1 0 0 0 0 0 END')
            now=path.stat().st_mtime
            self.assertTrue(city_live.battle_active(path,now+.2))
            self.assertFalse(city_live.battle_active(path,now+4))
            path.write_text('')
            self.assertFalse(city_live.battle_active(path,now+.4))

    def test_private_import(self):
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            staging=folder/'Saved/NPC230'
            staging.mkdir(parents=True)
            manifest={'16920607':{'look':'00000E02'+'00'*16,'files':{'fixed':'one'}}}
            (staging/'Zone35.json').write_text(json.dumps(manifest))
            mesh=folder/'Content/Residents/N16920607'
            mesh.mkdir(parents=True)
            (mesh/'N16920607.uasset').touch()
            self.assertEqual(list(city_live.local_mob_models(folder)),[])
            (mesh/'N16920607_idl0.uasset').touch()
            self.assertEqual(list(city_live.local_mob_models(folder)),[(526,'N16920607')])

    def test_guest_fixed_npcs(self):
        # The host has no resident assets. The client added one private model.
        fixed='00000E02'+'00'*16
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            tools=folder/'Tools'
            tools.mkdir()
            for name in ('NPC230','TravelNPCs','Population'):
                (tools/(name+'.json')).write_text('{}')
            npcs='\n'.join(f'{i}\t{look}\t1' for i,look in enumerate([
                fixed,'00000E02'+'41'*16,'01000E02'+'00'*16,
                '00'*20,'00008504'+'00'*16,'06000E02'+'00'*16],start=1))
            npcs+=f'\n7\t{fixed}\t0'  # unnamed script placeholder
            with patch.object(play,'sql',side_effect=[npcs,'']):
                catalog=play.population_catalog(folder)
            self.assertEqual(catalog['fixed_npcs'],{'526':[1,2],'1157':[5]})
            self.assertEqual(catalog['npcs'],{})
            catalog['outfits']={'8':'06008904'+'00'*16,'9':'06009104'+'00'*16,
                                '10':'01008904'+'00'*16}
            (folder/'rill-residents.json').write_text(json.dumps(catalog))
            paths=city_live.u.Paths
            paths.convert_relative_path_to_full.return_value=temp
            with patch.dict(sys.modules,{'city_talk':Mock(),'character_menu':Mock(),'wardrobe':Mock()}), \
                 patch.object(city_live,'local_mob_models',return_value=[(526,'N16920607'),(1160,'Ghrah')]):
                city=city_live.City(folder/'rill-npcs.tsv')
            for variant in range(1161,1169):
                self.assertEqual(city.mob_model(8,variant),'Ghrah')
                self.assertIsNone(city.mob_model(9,variant))
            self.assertEqual(city.mob_model(9,1169),'Ghrah')
            self.assertIsNone(city.mob_model(8,1169))
            self.assertIsNone(city.mob_model(10,1161))
            self.assertEqual(city.models,{1:'N16920607',2:'N16920607'})
            self.assertEqual(city.mob_model(7,526),'N16920607')
            city.path.write_text('RILLNPC1\t230\n1\t4\t1\t2\t0\t2\tHidden\n'
                                 '2\t4\t1\t2\t0\t0\tVisible\nEND\t2\n')
            self.assertEqual(set(city_live.read(city.path)).intersection(city.models),{2})

    def test_seats(self):
        base=Path('server')
        npc='rill-npcs-35.tsv'
        mob='rill-mobs-35.tsv'
        for seat in ('','second','seat3','seat4','seat5','seat6'):
            self.assertEqual(city_live.population_files(base/seat/npc,35),(base/npc,base/mob))
        with patch.dict(sys.modules,{'play':play}):
            host=remote.paths(base/'second',True)
            self.assertEqual(host['rill-npcs.tsv'],base/'rill-npcs.tsv')
        for folder in (base/'remote'/'second',Path('Saved/LanTest/second')):
            guest=remote.paths(folder)
            self.assertEqual(city_live.population_files(folder/npc,35),(guest[npc],guest[mob]))

    def test_appearances(self):
        fixed='00000401'+'00'*16
        equipped='01000401'+'0010'+'00'*14
        changed='01000401'+'0110'+'00'*14
        metadata='00000401'+'41'*16
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)
            tools=folder/'Tools'
            tools.mkdir()
            for name in ('NPC230','TravelNPCs','Population'):
                (tools/(name+'.json')).write_text('{}')
            (tools/'NPC230.json').write_text(json.dumps({
                '1':{'look':fixed,'files':{'fixed':'one'}},
                '2':{'look':equipped,'files':{'skeleton':'two'}}}))
            npcs=f'3\t{metadata}\t1\n4\t{equipped}\t1\n5\t{changed}\t1'
            mobs=f'6\t{equipped}\n7\t{changed}'
            with patch.object(play,'sql',side_effect=[npcs,mobs]):
                catalog=play.population_catalog(folder)
            self.assertEqual(catalog['npcs'],{'3':fixed,'4':equipped})
            (folder/'rill-residents.json').write_text(json.dumps(catalog))
            paths=city_live.u.Paths
            paths.convert_relative_path_to_full.return_value=temp
            with patch.dict(sys.modules,{'city_talk':Mock(),'character_menu':Mock(),'wardrobe':Mock()}):
                city=city_live.City(folder/'rill-npcs.tsv')
            self.assertEqual(city.models[3],'N1')
            self.assertEqual(city.models[4],'N2')
            self.assertNotIn(5,city.models)
            # A mapped NPC is still invisible until the live status allows it.
            city.path.write_text('RILLNPC1\t230\n3\t1\t2\t3\t0\t2\tHidden\n'
                                 '4\t1\t2\t3\t0\t0\tVisible\nEND\t2\n')
            self.assertEqual(list(city_live.read(city.path)),[4])
            self.assertEqual(city.mob_model(6,260),'N2')
            self.assertIsNone(city.mob_model(7,260))
            self.assertEqual(city.mob_model(8,260),'N1')


if __name__=='__main__':
    unittest.main()
