# vampire-crawlers-coins

Set the `TotalCoins` value in a Vampire Crawlers save file and recompute the save's checksum so the game accepts it.

## Usage

Interactive (lists profiles, asks for a value):

```
python3 set_coins.py
```

Non-interactive:

```
python3 set_coins.py --profile SaveProfile0.save --coins 100000
```

Other flags:

- `--save-dir PATH` — override the default save directory.

## Defaults

Save directory (macOS): `~/Library/Application Support/com.poncle.vampirecrawlers/Save/`

The script looks for files matching `SaveProfile*.save`. `SettingsData.save` and `*.bak.*` are ignored.

## What it touches

- Replaces every `"TotalCoins": N` in the selected save. There are normally two — one under `ProfileSaveData`, one under `ProgressionSaveData` — and they mirror each other.
- Recomputes the save's checksum and rewrites the `"Checksum"` field.
- Writes a timestamped backup next to the original (`SaveProfile0.save.bak.YYYYMMDDTHHMMSS`) before overwriting. Restore with `cp` if anything goes wrong.

## Checksum details

The checksum in the save wrapper is:

```
base64( sha1( utf8( reindent(Data) with CRLF line endings ) ) )
```

Where `reindent(Data)` means the `Data` object serialized as its own top-level Newtonsoft-indented JSON (not the 2-space-nested form it appears as inside the wrapper). The script handles this by dedenting the `Data` substring from the file and forcing `\r\n` before hashing — no JSON round-trip, so byte-level formatting from the game is preserved.

## Caveats

- Close the game before running. Running saves are held in memory and will be overwritten on exit.
- Steam Cloud will sync whichever file is newer; the edited file normally wins.
