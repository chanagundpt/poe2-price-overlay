"""Self-check: python tests/test_match.py. Needs downloaded prices: run python src/prices.py once before.

Each cached icon, degraded like a screen grab, must be read back as itself.
"""
import os
os.environ['OPENBLAS_NUM_THREADS'] = '1'    # the parts run side by side
import hashlib
import json
import pathlib
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from http.client import IncompleteRead

import cv2
import numpy as np

HERE = pathlib.Path(__file__).parent
sys.path.insert(0, str(HERE.parent / 'src'))
import lookup
import match as M
import ocr
import overlay
import prices
import update
from prices import load

SHARDS = 5


def icons(cell, shard):
    """(tries, misreads, wrongly deferred) for every SHARDS-th icon, matched against all of them."""
    cv2.setNumThreads(1)
    items = load(offline=True)
    rng = np.random.default_rng(1 + shard)
    bad, n, hidden = [], 0, 0
    for size in sorted({tuple(i.get('size', (1, 1))) for i in items.values()}):
        group = {k: i['icon'] for k, i in items.items() if tuple(i.get('size', (1, 1))) == size}
        m = M.Matcher(group, cell, size)
        w, h = m.size
        for name, icon in list(group.items())[shard::SHARDS]:
            if name.startswith(('Greater ', 'Perfect ')) and 'Orb' in name:
                continue    # same art as the base orb; numeral() is checked below
            for _ in range(2):
                sc = np.full((h + 20, w + 20, 3), (14, 10, 10), np.float32)
                dx, dy = rng.integers(-3, 4, 2)
                sc[10 + dy:10 + dy + h, 10 + dx:10 + dx + w] = M.prepare(icon, m.size, size)[2] * rng.uniform(.7, 1.1)
                sc = cv2.GaussianBlur(sc, (0, 0), rng.uniform(.3, 1)) + rng.normal(0, 5, sc.shape)
                sc = np.clip(sc, 0, 255).astype(np.uint8)
                cv2.putText(sc, '1', (12, 24), 0, .5, (255, 255, 255), 1)
                got = m.match(sc, 10, 10)
                n += 1
                hidden += M.sure(got) and m.grey(sc, 10, 10, got[0])
                if not M.sure(got) or got[0] != name:
                    bad.append((name, got[0] if M.sure(got) else None, got and round(got[1], 2), got and got[2]))
    return n, bad, hidden


def check_icons(cell, parts):
    items = load(offline=True)
    n, bad, hidden = sum(p[0] for p in parts), sum((p[1] for p in parts), []), sum(p[2] for p in parts)
    wrong = [b for b in bad if b[1] and b[3] <= M.TIE and abs(items[b[0]]['chaos'] - items[b[1]]['chaos']) > 1]
    print(f'cell {cell}: {n - len(bad)}/{n} right, {len(wrong)} wrong by more than 1 chaos without a ? mark', wrong[:12])
    print('  not read or misread uniques:', [b for b in bad if items[b[0]].get('unique')][:12])
    assert len(wrong) <= n * .01, wrong
    print('  wrongly taken for deferred:', hidden)
    assert hidden <= n * .01, hidden


def check_real():
    items = load(offline=True)
    # real 2560x1440 grabs of the Favours window: deferred items (gold frame + stamp), and in 2 a tooltip and a hovered cell
    B, S, D, G, R, L, F = ('Omen of ' + n for n in ('Bartering', 'the Blessed', 'Dextral Exaltation', 'Gambling', 'Resurgence', 'Amelioration', 'Refreshment'))
    WANT = [{(0, 0): B, (0, 1): S, (0, 2): D, (0, 3): G, (0, 4): S, (0, 5): D, (1, 8): R, (1, 9): B},
            {(0, 0): B, (0, 1): S, (0, 2): D, (0, 3): G, (0, 4): S, (0, 5): D, (0, 6): R, (0, 7): B, (1, 7): L},
            {(0, 0): B, (0, 7): B, (1, 7): L},
            {(0, 0): B, (0, 1): S, (0, 2): D, (0, 3): G, (0, 4): D, (0, 5): R, (0, 6): B, (0, 7): L, (3, 6): F}]
    # uniques, checked by eye: top-left cell -> name without its base type
    UNIQ = [{(0, 6): 'Mask of the Sanguimancer', (0, 8): "Ungil's Harmony", (0, 9): 'Bonemeld', (1, 0): 'Leer Cast', (1, 2): 'Ligurium Talisman',
             (1, 3): 'Crown of the Pale King', (1, 5): 'Blackheart'},
            {(0, 8): "Atziri's Disdain", (1, 0): "Empire's Grasp", (1, 2): 'Revered Resin', (1, 3): 'Revered Resin', (1, 4): 'The Sunken Vessel',
             (2, 2): 'The Everlasting Gaze', (2, 7): 'The Sunken Vessel'},
            {(0, 8): "Atziri's Disdain", (2, 7): 'The Sunken Vessel'},
            {(0, 8): "Calgyra's Arc", (1, 3): 'Radiant Grief', (1, 5): 'Gloamgown', (2, 8): 'Black Sun Crest', (3, 0): 'Briskwrap', (3, 3): 'Deathrattle'}]
    for want, uniq in zip(WANT, UNIQ):
        want.update({at: next(k for k in items if items[k].get('unique') and k.startswith(u + ' ')) for at, u in uniq.items()})
    rd = overlay.Reader(items)
    rd.resize(1440)
    for n, want in enumerate(WANT):     # in order: the hovered cell in 2 keeps its label from 1
        got = [(c, r, text) for c, r, _, text, _ in rd.read(cv2.imread(f'{HERE}/samples/real{n}.png'))]
        exp = []
        for (c, r), w in want.items():      # labels sit on the bottom row of an item
            u = items[w].get('unique')
            exp.append((c, r + (items[w]['size'][1] - 1 if u else 0), '~' * bool(u) + overlay.price_text(items[w]['chaos'], rd.divine, rd.exalted)[0]))
        assert sorted(got) == sorted(exp), (n, got, exp)
    print('real grabs ok:', sum(map(len, WANT)), 'items')

    # deferred items lose their colour and must lose their label, not turn into another Omen of the same shape
    img = cv2.imread(f'{HERE}/samples/real1.png')
    s, (x0, y0) = round(rd.cell), rd.box()[:2]
    for c, r in ((1, 7), (0, 2), (2, 2)):
        x, y = round(rd.gx + c * rd.cell - x0) + 2, round(rd.gy + r * rd.cell - y0) + 2
        cell = img[y:y + s - 4, x:x + s - 4]
        cell[:] = cv2.cvtColor(cv2.cvtColor(cell, cv2.COLOR_BGR2GRAY), cv2.COLOR_GRAY2BGR) * .6
    rd.read(cv2.imread(f'{HERE}/samples/real1.png'))
    got = {(c, r) for c, r, *_ in rd.read(img)}
    assert not got & {(1, 7), (0, 2), (2, 2)} and len(got) == len(WANT[1]) - 3, got
    print('deferred items ok')
    rd.resize(1080)
    got = [(c, r) for c, r, *_ in rd.read(cv2.imread(f'{HERE}/samples/deferred.png'))]
    assert (0, 2) not in got and len(got) == 6, got     # the grey shield, rings, pillar and the rest stay unlabelled
    print('real deferred frame ok')


def check_download():
    """Only https to the two known servers, and icons load from a folder with Thai letters."""
    for url in ('http://web.poecdn.com/a.png', 'https://example.com/a.png', 'file:///C:/Windows/win.ini', 'https://web.poecdn.com@example.com/a', 'https://web.poecdn.com.example.com/a'):
        try:
            prices.get(url)
        except ValueError:
            continue
        raise AssertionError(url)
    try:
        prices.Redirect().redirect_request(None, None, 302, '', {}, 'https://example.com/')
        raise AssertionError('redirect')
    except ValueError:
        pass
    real, bad = prices.get, 'https://web.poecdn.com/no-such-icon.png'
    for error in (OSError(), ValueError(), IncompleteRead(b'')):    # one bad icon must not stop the others
        def fail(url, limit=0):
            raise error
        prices.get = fail
        try:
            prices.fetch_icon(bad)
        finally:
            prices.get = real
        assert not prices.icon_file(bad).exists()
    src = next((prices.DIR / 'icons').glob('*.png'))
    with tempfile.TemporaryDirectory() as d:
        f = pathlib.Path(d, 'ทดสอบ.png')
        prices.save(f, src.read_bytes())
        assert M.load_icon(f) is not None and M.load_icon(f.with_name('none.png')) is None
    print('download rules ok')


def check_lookup():
    """Names typed in the search box and text copied from the game."""
    t = {n: {'chaos': c} for n, c in (('Chaos Orb', 1), ('Divine Orb', 27), ('Perfect Chaos Orb', 9), ('Leer Cast Festering Mask', 3),
                                      ('Uncut Skill Gem (Level 19)', 5))}
    assert lookup.search(t, 'chaos') == ['Chaos Orb', 'Perfect Chaos Orb'] and lookup.search(t, 'orb DIV') == ['Divine Orb']
    assert lookup.search(t, 'c') == [] and lookup.search(t, 'zzz') == []

    def item(rarity, *names, rest=''):
        return '\r\n'.join(['Item Class: X', 'Rarity: ' + rarity, *names, lookup.LINE, rest])
    assert lookup.read_item(t, item('Currency', 'Divine Orb', rest='Stack Size: 1,234/20')) == ('Divine Orb', 'Divine Orb', 1234)
    assert lookup.read_item(t, item('Unique', 'Leer Cast', 'Superior Festering Mask'))[1] == 'Leer Cast Festering Mask'
    assert lookup.read_item(t, item('Currency', 'Uncut Skill Gem', rest='Level: 19'))[1] == 'Uncut Skill Gem (Level 19)'
    assert lookup.read_item(t, item('Rare', 'Doom Shell', 'Iron Hat'))[1] is None
    for other in ('', 'Divine Orb', 'my password', 'a\n--------\nb', 'Hello\nDivine Orb\n--------\n'):
        assert lookup.read_item(t, other) is None, other
    print('lookup ok')


def check_words():
    """Item names written on the screen, from a real picture of the Runeshape window."""
    table = {n: {'chaos': c} for c, n in enumerate(("Artificer's Orb", 'Runic Alloy', 'Orb of Alchemy', 'Chilling Flux', 'Blazing Flux', 'Crackling Flux',
             'Omen of Amelioration', 'Uncut Skill Gem (Level 18)', 'Uncut Skill Gem (Level 19)', 'Leer Cast Festering Mask'))}
    names, reader = lookup.Names(table), ocr.Ocr()
    img = cv2.imread(f'{HERE}/samples/runeshape.png')
    want = {("Artificer's Orb", 3), ('Runic Alloy', 2), ('Orb of Alchemy', 1), ('Chilling Flux', 1), ('Crackling Flux', 1)}
    for k in (1, 4 / 3):        # 1080 and 1440 high screens; the mouse hides part of Blazing Flux
        got = {h[1:] for h in names.lines(reader.read(cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC)))}
        assert want <= got <= want | {('Blazing Flux', 1)}, got
    assert [h[1] for h in names.lines(reader.read(cv2.imread(f'{HERE}/samples/real2.png')))] == ['Omen of Amelioration']
    assert names.line('Ix ChillingFlux') == ('Chilling Flux', 1) and names.line('12x Chiling Flux') == ('Chilling Flux', 12)
    assert names.line('Uncut Skill Gem (Level 17)') is None and names.line('Sovereign Flux') is None and names.line('Stash') is None
    unique = [((10, 10, 90, 30), 'LEER CAST'), ((5, 32, 99, 52), 'FESTERING MASK')]
    assert names.lines(unique) == [((10, 10, 90, 30), 'Leer Cast Festering Mask', 1)] and names.lines(unique[:1]) == []
    rd = overlay.Reader({n: {'chaos': c + 1} for c, n in enumerate(('Divine Orb', 'Exalted Orb', *table))})
    screen = np.zeros((1080, 1920, 3), np.uint8)
    screen[200:200 + img.shape[0], 900:900 + img.shape[1]] = img
    labels = rd.words(reader.read(screen), screen.shape)
    assert len(labels) >= 5 and all(900 < x < 1400 and 200 < y < 700 and a == 'e' for x, y, a, *_ in labels), labels
    print('names on the screen ok')


def check_update():
    """Only a higher version with the right checksum from our own releases gets installed."""
    real, exe = prices.get, b'new program'
    good = f'https://github.com/{update.REPO}/releases/download/v9.0.0/{update.ASSET}'
    sha = hashlib.sha256(exe).hexdigest()

    def release(tag):
        body = {'tag_name': tag, 'assets': [{'name': update.ASSET, 'browser_download_url': good, 'digest': 'sha256:' + sha}]}
        prices.get = lambda url, limit=0: json.dumps(body).encode() if 'api.github.com' in url else exe
        return update.check()

    try:
        assert release('v' + update.VERSION) is None and release('v0.9.9') is None and release('nightly') is None
        assert update.number('v1.10.0') > update.number('v1.9.0')
        new = release('v9.0.0')
        with tempfile.TemporaryDirectory() as d:
            update.EXE, update.OLD, update.NEW = (pathlib.Path(d, n) for n in ('a.exe', 'a.old', 'a.new'))
            update.EXE.write_bytes(b'old program')
            for bad in ({**new, 'sha256': '0' * 64}, {**new, 'url': 'https://github.com/other/repo/releases/download/a.exe'}):
                try:
                    update.install(bad)
                except ValueError:
                    assert update.EXE.read_bytes() == b'old program' and not update.OLD.exists()
                    continue
                raise AssertionError(bad)
            update.install(new)
            assert update.EXE.read_bytes() == exe and update.OLD.read_bytes() == b'old program'
    finally:
        prices.get = real
    print('update ok')


if __name__ == '__main__':
    check_download()
    check_update()
    check_lookup()
    check_words()
    with ProcessPoolExecutor(max(2, os.cpu_count() * 5 // 8)) as ex:
        real = ex.submit(check_real)
        parts = {cell: [ex.submit(icons, cell, i) for i in range(SHARDS)] for cell in (52.6, 70.1)}
        real.result()
        for cell, p in parts.items():
            check_icons(cell, [f.result() for f in p])
    print('all ok')
