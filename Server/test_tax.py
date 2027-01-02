"""Live Bazaar regression on Windows. Run after Server/Setup.ps1.

Create a temporary, loopback-only MariaDB from the stock SQL, load just
Southern San d'Oria in a copy of xi_map, then use two real Link sessions.
No login service, existing database, player save, or normal server port is used.
"""
import contextlib
import io
from pathlib import Path
import secrets
import shutil
import socket
import subprocess as sp
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch
import local
import play


def free_port(kind):
    with socket.socket(socket.AF_INET, kind) as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


@contextlib.contextmanager
def service(args, cwd, log):
    with log.open('wb') as out:
        proc = sp.Popen(args, cwd=cwd, stdout=out, stderr=out, creationflags=sp.CREATE_NO_WINDOW)
        try:
            yield proc
        finally:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=15)


@contextlib.contextmanager
def taxed_city(home):
    source = local.server
    server = home / 'server'
    data = home / 'data'
    port = free_port(socket.SOCK_STREAM)
    map_port = free_port(socket.SOCK_DGRAM)
    if map_port == 54230 or port == local.port:
        raise RuntimeError('A normal server port was selected. Retry the test.')
    print('Preparing temporary AirSkyBoat data', flush=True)
    for name in ('settings/default', 'sql', 'modules', 'scripts', 'res'):
        shutil.copytree(source / name, server / name)
    for name in ('log', 'dmp', 'navmeshes', 'losmeshes'):
        (server / name).mkdir()
    for dll in source.glob('*.dll'):
        shutil.copyfile(dll, server / dll.name)
    exe = server / 'xi_map_tax.exe'
    shutil.copyfile(source / 'xi_map.exe', exe)
    # Start MariaDB ourselves so teardown always has the process handle.
    secret = secrets.token_hex(24)
    (home / 'root.ini').write_text(
        f'[client]\nuser=root\npassword={secret}\nhost=127.0.0.1\nport={port}\n')
    if sp.call([local.binpath / 'mariadb-install-db.exe', f'--datadir={data}',
                f'--port={port}', f'--password={secret}'], cwd=home,
               creationflags=sp.CREATE_NO_WINDOW, stdout=sp.DEVNULL):
        raise RuntimeError('Unable to initialize temporary MariaDB')
    database = [local.binpath / 'mariadbd.exe', '--no-defaults', f'--datadir={data}',
                f'--port={port}', '--bind-address=127.0.0.1', '--console']
    with (patch.multiple(local, home=home, server=server, data=data, port=port),
          patch.object(play, 'server', server),
          service(database, home, home / 'maria.log') as db):
        for _ in range(100):
            if db.poll() is not None:
                raise RuntimeError('Temporary MariaDB exited')
            try:
                if Path(local.query('SELECT @@datadir')).resolve() != data:
                    raise RuntimeError('Unexpected data path')
                break
            except RuntimeError:
                time.sleep(.2)
        else:
            raise TimeoutError('Temporary MariaDB did not start')
        with contextlib.redirect_stdout(io.StringIO()):
            local.database()
        network = server / 'settings/network.lua'
        config = network.read_text().replace('54230,', f'{map_port},').replace(
            '54003,', f'{free_port(socket.SOCK_STREAM)},')
        if f'SQL_PORT     = {port},' not in config or '54003,' in config or '0.0.0.0' in config:
            raise RuntimeError('Unexpected network template')
        network.write_text(config)
        play.sql(f'UPDATE zone_settings SET zoneport={map_port},tax=12.50 WHERE zoneid=230')
        log = home / 'map.log'
        print('Loading a temporary 12.5% tax zone', flush=True)
        with service([exe, '--ip', '127.0.0.1', '--port', str(map_port)], server, log) as proc:
            for _ in range(600):
                if proc.poll() is not None:
                    raise RuntimeError('Temporary map process exited')
                if b'map-server is ready' in log.read_bytes():
                    yield
                    return
                time.sleep(.5)
            raise TimeoutError('Temporary map did not start')


def exercise():
    from play import sql
    links = []
    for i, name in enumerate(('Seller', 'Buyer'), 1):
        sql(f"INSERT INTO accounts(id,login) VALUES({i},'{name}')")
        play.character(i, name, craft=True)
        cid, = play.roster(i)
        sql(f'UPDATE char_inventory SET quantity=1000 WHERE charid={cid} AND location=0 AND slot=0;'
            f'UPDATE char_inventory SET quantity=4 WHERE charid={cid} AND location=0 AND slot=20')
        link = play.Link(i, cid, i-1)
        link.seq = 0
        links.append(link)

    def pump(n):
        for _ in range(n):
            for link in links:
                link.send()
            time.sleep(.08)

    def ask(seat, op, value, expected):
        link = links[seat]
        link.seq += 1
        link.update(f'LogPython: RillTalk {link.seq} 17719296 {op} {value}')
        for _ in range(50):
            pump(1)
            try:
                row = (link.folder / 'rill.reply').read_text().strip().split('\t')
            except OSError:
                continue
            if row[:2] == [str(link.seq), '17719296'] and row[-1] == 'END':
                assert row[2] == expected, (op, value, row[2], expected)
                return
        raise TimeoutError(f'Seat {seat} did not receive a reply for {op}')

    def check(gil, crystals):
        rows = sql('SELECT SUM(IF(slot=0,quantity,0)), SUM(IF(itemid=4098,quantity,0)) '
                   'FROM char_inventory WHERE location=0 GROUP BY charid ORDER BY charid')
        actual = [tuple(map(int, row.split())) for row in rows.splitlines()]
        assert actual == list(zip(gil, crystals)), actual

    # Run the actual menu on the live market and group frames. Only Slate
    # rendering and log output need stand-ins when running outside Unreal.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'Content/Python'))
    ui = SimpleNamespace(RillLogin=SimpleNamespace(character_panel=lambda *args: None))
    with patch.dict(sys.modules, unreal=ui):
        import client_market
        from client_peer import Peer
    peer = Peer(links[1].folder)
    buyer = SimpleNamespace(id=links[1].char, gil=1000)
    menu = SimpleNamespace(peer=peer, confirm=None, index=0, shopping=True, view=None, pending=0, until=0)
    city = SimpleNamespace(talk=SimpleNamespace(item=str), clock=1)

    def quote(quantity, price):
        for _ in range(40):
            pump(1)
            peer.poll(menu, buyer, time.monotonic())
            try:
                rows = client_market.read_market(peer.folder, buyer)
            except (OSError, ValueError):
                continue
            for side, slot, ident, item, count, cost in rows:
                if (side, slot, item, count, cost) == (1, 20, 4098, quantity, price):
                    assert peer.tax == 1250, peer.tax
                    return ident * 1000
        raise TimeoutError('Missing live quote')

    pump(18)
    check([1000, 1000], [4, 4])
    ask(0, 18, 50020, 'Price set')
    old = quote(4, 500)
    ask(1, 17, old + 2, 'Not enough gil')  # Can afford subtotal but not tax.
    ask(0, 18, 720, 'Price set')
    current = quote(4, 7)
    ask(1, 17, old + 2, 'Listing changed')
    check([1000, 1000], [4, 4])
    print('Tax shortfall and stale quote left both accounts unchanged', flush=True)
    for key in ('Enter', 'Down'):
        client_market.show(menu, city, None, buyer, key)
    assert menu.view[4][-3:] == ['Subtotal   21', 'Tax (12.5%)   2', 'Total   23 gil'], menu.view
    ask(1, 17, current + 3, 'Purchase complete')
    ask(1, 17, current + 1, 'Listing changed')
    check([1021, 977], [1, 7])
    print('Three of four at 7 gil each, 21 subtotal + 2 tax = 23 charged, 21 credited', flush=True)
    remainder = quote(1, 7)
    ask(1, 17, remainder + 1, 'Purchase complete')
    check([1028, 970], [0, 8])
    print('Last unit cost 7 gil with zero rounded tax. Final balances 1028 and 970.', flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions must be enabled')
    with tempfile.TemporaryDirectory(prefix='rill-tax-') as folder:
        home = Path(folder).resolve()
        if home.parent != Path(tempfile.gettempdir()).resolve():
            raise RuntimeError('Unexpected test directory')
        with taxed_city(home):
            exercise()
