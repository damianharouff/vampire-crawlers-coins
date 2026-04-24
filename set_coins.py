#!/usr/bin/env python3
"""Set the TotalCoins value in a Vampire Crawlers save file and recompute the checksum."""

import argparse
import base64
import hashlib
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path

DEFAULT_SAVE_DIR = Path.home() / "Library/Application Support/com.poncle.vampirecrawlers/Save"
SAVE_GLOB = "SaveProfile*.save"


def list_saves(save_dir: Path) -> list[Path]:
    return sorted(p for p in save_dir.glob(SAVE_GLOB) if p.is_file())


def extract_data_bytes(raw: bytes) -> bytes:
    m = re.search(rb'"Data":\s*', raw)
    if not m:
        raise ValueError('save file has no "Data" field')
    start = m.end()
    depth, i = 0, start
    in_str, esc = False, False
    while i < len(raw):
        c = raw[i:i + 1]
        if in_str:
            if esc:
                esc = False
            elif c == b'\\':
                esc = True
            elif c == b'"':
                in_str = False
        else:
            if c == b'"':
                in_str = True
            elif c == b'{':
                depth += 1
            elif c == b'}':
                depth -= 1
                if depth == 0:
                    i += 1
                    break
        i += 1
    else:
        raise ValueError('unterminated "Data" object')
    return raw[start:i]


def compute_checksum(raw: bytes) -> str:
    """SHA-1(base64) of the Data object re-indented as a top-level JSON with CRLF newlines."""
    data = extract_data_bytes(raw)
    lines = data.split(b'\n')
    # Data sits at 2-space indent inside the wrapper. Strip that leading indent
    # so Data looks like a standalone top-level object, matching Newtonsoft's
    # Formatting.Indented output for the object on its own.
    dedented = [lines[0]] + [(l[2:] if l.startswith(b'  ') else l) for l in lines[1:]]
    body = b'\n'.join(dedented).replace(b'\n', b'\r\n')
    return base64.b64encode(hashlib.sha1(body).digest()).decode()


def current_coins(path: Path) -> list[int]:
    raw = path.read_bytes()
    return [int(v) for v in re.findall(rb'"TotalCoins":\s*(\d+)', raw)]


def update_save(path: Path, new_coins: int) -> tuple[Path, str, list[int]]:
    raw = path.read_bytes()
    old_values = [int(v) for v in re.findall(rb'"TotalCoins":\s*(\d+)', raw)]
    if not old_values:
        raise ValueError(f'{path.name} has no TotalCoins field')

    new_raw = re.sub(
        rb'"TotalCoins":\s*\d+',
        f'"TotalCoins": {new_coins}'.encode(),
        raw,
    )
    checksum = compute_checksum(new_raw)
    new_raw = re.sub(
        rb'"Checksum":\s*"[^"]*"',
        f'"Checksum": "{checksum}"'.encode(),
        new_raw,
        count=1,
    )

    backup = path.with_suffix(path.suffix + f'.bak.{datetime.now():%Y%m%dT%H%M%S}')
    shutil.copy2(path, backup)
    path.write_bytes(new_raw)

    # Paranoid round-trip verification.
    written = path.read_bytes()
    if compute_checksum(written) != checksum:
        raise RuntimeError('checksum verification failed after write')
    return backup, checksum, old_values


def prompt_int(prompt: str, minimum: int = 0) -> int:
    while True:
        s = input(prompt).strip()
        if s.lstrip('-').isdigit():
            v = int(s)
            if v >= minimum:
                return v
        print(f'  -> enter an integer >= {minimum}')


def prompt_choice(count: int) -> int:
    while True:
        s = input(f'Select [0-{count - 1}]: ').strip()
        if s.isdigit() and 0 <= int(s) < count:
            return int(s)
        print('  -> invalid selection')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save-dir', type=Path, default=DEFAULT_SAVE_DIR,
                        help=f'Save directory (default: {DEFAULT_SAVE_DIR})')
    parser.add_argument('--profile', help='Save file basename, e.g. SaveProfile0.save')
    parser.add_argument('--coins', type=int, help='New TotalCoins value')
    args = parser.parse_args()

    if not args.save_dir.is_dir():
        print(f'Save directory not found: {args.save_dir}', file=sys.stderr)
        return 1

    saves = list_saves(args.save_dir)
    if not saves:
        print(f'No {SAVE_GLOB} files in {args.save_dir}', file=sys.stderr)
        return 1

    if args.profile:
        matches = [p for p in saves if p.name == args.profile]
        if not matches:
            print(f'No save named {args.profile} in {args.save_dir}', file=sys.stderr)
            return 1
        target = matches[0]
    else:
        print(f'Save files in {args.save_dir}:')
        for i, p in enumerate(saves):
            coins = current_coins(p)
            coins_str = '/'.join(str(c) for c in coins) if coins else 'no TotalCoins field'
            print(f'  [{i}] {p.name}  (TotalCoins: {coins_str})')
        target = saves[prompt_choice(len(saves))]

    new_coins = args.coins if args.coins is not None else prompt_int('Enter new TotalCoins value: ')

    backup, checksum, old_values = update_save(target, new_coins)
    old_str = '/'.join(str(v) for v in old_values)
    print(f'Updated {target.name}: TotalCoins {old_str} -> {new_coins}')
    print(f'New checksum: {checksum}')
    print(f'Backup:       {backup.name}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
