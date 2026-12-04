"""Create a reproducible pseudonymized copy without modifying the original CSV.

Standard-library Python only. No network calls and no model calls.
The name/ID correspondence exists in memory only and is not saved.
"""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def write_checked(path, data):
    """Never overwrite a different existing file; allow identical reruns."""
    path = Path(path)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Refusing to overwrite a different existing file: {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)


def prepare(source_path):
    source_path = Path(source_path)
    original = source_path.read_bytes()
    reader = csv.DictReader(io.StringIO(original.decode('utf-8-sig'), newline=''))
    columns = reader.fieldnames
    required = {'match_id', 'player1', 'player2', 'set_no', 'game_no', 'point_no'}
    if not columns or not required.issubset(columns):
        raise ValueError('Missing required columns in the original CSV.')
    rows = list(reader)
    if not rows:
        raise ValueError('The CSV has no data rows.')
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError('Malformed CSV row: unexpected field count.')
    if any(not row[name].strip() for row in rows for name in ('match_id', 'player1', 'player2')):
        raise ValueError('A match or player identifier is missing.')

    players = sorted({row[name] for row in rows for name in ('player1', 'player2')})
    matches = sorted({row['match_id'] for row in rows})
    player_codes = {name: f'player_{i:02d}' for i, name in enumerate(players, 1)}
    match_codes = {name: f'match_{i:02d}' for i, name in enumerate(matches, 1)}
    output_rows = []
    for row in rows:
        clean = dict(row)
        clean['player1'] = player_codes[row['player1']]
        clean['player2'] = player_codes[row['player2']]
        clean['match_id'] = match_codes[row['match_id']]
        output_rows.append(clean)

    unchanged = [name for name in columns if name not in ('player1', 'player2', 'match_id')]
    if any(before[name] != after[name]
           for before, after in zip(rows, output_rows) for name in unchanged):
        raise AssertionError('Unexpected modification outside identifier columns.')
    buffer = io.StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=columns, lineterminator='\n')
    writer.writeheader()
    writer.writerows(output_rows)
    pseudonymized = buffer.getvalue().encode('utf-8')
    manifest = {
        'transformation_version': '1.0',
        'source_file_name': source_path.name,
        'source_sha256': sha256(original),
        'pseudonymized_sha256': sha256(pseudonymized),
        'rows': len(rows),
        'columns': len(columns),
        'matches': len(matches),
        'players': len(players),
        'sets': len({(row['match_id'], row['set_no']) for row in rows}),
        'games': len({(row['match_id'], row['set_no'], row['game_no']) for row in rows}),
        'changed_columns': ['match_id', 'player1', 'player2'],
        'row_order_preserved': True,
        'all_other_cells_preserved': True,
        'original_modified': False,
        'identifier_mapping_written_to_disk': False,
        'method': 'Stable codes from sorted unique player names and match IDs; same player code across matches.',
        'scope': 'Pseudonymization only. No numerical cleaning, imputation, filtering, or modelling.',
    }
    if source_path.read_bytes() != original:
        raise RuntimeError('The original file changed during processing.')
    return pseudonymized, manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path, help='Original CSV, outside the OpenCode project.')
    parser.add_argument('--output', required=True, type=Path, help='Pseudonymized CSV in project/data/raw/.')
    parser.add_argument('--manifest', required=True, type=Path, help='Non-identifying provenance JSON.')
    args = parser.parse_args()
    paths = [p.expanduser().resolve() for p in (args.input, args.output, args.manifest)]
    if len(set(paths)) != 3:
        parser.error('Input, output and manifest must be different paths.')
    data, manifest = prepare(paths[0])
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + '\n').encode('utf-8')
    for path, payload in ((paths[1], data), (paths[2], manifest_bytes)):
        if path.exists() and path.read_bytes() != payload:
            parser.error(f'Refusing to overwrite a different existing file: {path}')
    write_checked(paths[1], data)
    write_checked(paths[2], manifest_bytes)
    print(f"Prepared {manifest['rows']} points, {manifest['matches']} matches, {manifest['sets']} sets.")
    print('Only player names and match identifiers were replaced; all other cells and row order were preserved.')
    print('Original file unchanged. No identifier mapping saved.')


if __name__ == '__main__':
    main()
