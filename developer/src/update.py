"""Self-update of the .exe from this project's GitHub releases. Installs only when the user clicks the button."""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time

import prices

VERSION = '1.2.0'       # the release tag must be the same with a v in front
REPO = 'chanagundpt/poe2-price-overlay'
PAGE = f'https://github.com/{REPO}/releases/latest'
ASSET = 'PriceOverlay.exe'
MAX_EXE = 200_000_000
FROZEN = getattr(sys, 'frozen', False)
EXE = pathlib.Path(sys.executable)
OLD, NEW = EXE.with_name(EXE.name + '.old'), EXE.with_name(EXE.name + '.new')


def number(tag):
    m = re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)', tag)
    return tuple(map(int, m.groups())) if m else (0,)


def check():
    """{tag, url, sha256} of a newer release, or None."""
    try:
        r = json.loads(prices.get(f'https://api.github.com/repos/{REPO}/releases/latest'))
    except prices.HTTPError as e:
        if e.code == 404:       # nothing released yet
            return None
        raise
    if number(r['tag_name']) <= number(VERSION):
        return None
    a = next(a for a in r['assets'] if a['name'] == ASSET)
    return {'tag': r['tag_name'], 'url': a['browser_download_url'], 'sha256': a['digest'].removeprefix('sha256:')}


def install(new):
    """Download, compare with the checksum GitHub gives, then swap the files. Windows lets a running .exe be renamed, not replaced."""
    if not new['url'].startswith(f'https://github.com/{REPO}/releases/download/'):
        raise ValueError('unexpected download address: ' + new['url'])
    data = prices.get(new['url'], MAX_EXE)
    if hashlib.sha256(data).hexdigest() != new['sha256']:
        raise ValueError('checksum does not match')
    NEW.write_bytes(data)
    EXE.replace(OLD)
    try:
        NEW.replace(EXE)
    except OSError:
        OLD.replace(EXE)
        raise


def restart():
    # without this variable the new program would use the unpacked files of this one
    subprocess.Popen([str(EXE)], env={**os.environ, 'PYINSTALLER_RESET_ENVIRONMENT': '1'}, cwd=EXE.parent)


def clean():
    """Delete the previous version; it may still be closing."""
    if FROZEN:
        for _ in range(30):
            try:
                OLD.unlink(missing_ok=True)
                return
            except OSError:
                time.sleep(1)
