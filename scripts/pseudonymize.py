"""Build a public demo snapshot locally from an authorized Excel workbook.

Only the seven dashboard sheets are read. The source workbook, seed and
original-to-replacement mapping must never be published.
"""
import argparse
import json
import random
import sys
import tempfile
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from data import (EVENT_COLS, IMPORTS, MEMBER_COLUMNS, SHEET_WIDTHS, STATUSES,
                  TEAM_SHEETS, clean_text, pad_rows, parse_dashboard,
                  status_anomalies)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def build_mapping(original_ids, seed):
    """Sort unique normalized IDs, shuffle with a private seed, then enumerate."""
    ordered = sorted(original_ids)
    require(len(ordered) == len(set(ordered)), "Duplicate source IDs")
    require(all(ordered), "Empty source ID")
    random.Random(seed).shuffle(ordered)
    mapping = {old: (str(100000 + i), f"Member_{i:03d}")
               for i, old in enumerate(ordered, start=1)}
    require(not set(ordered).intersection(new_id for new_id, _ in mapping.values()),
            "Replacement ID collides with source ID")
    return mapping


def json_value(value):
    if pd.isna(value):
        return None
    return value.item() if hasattr(value, "item") else value


def records(frame):
    return [list(frame.columns)] + [[json_value(v) for v in row]
                                  for row in frame.itertuples(index=False, name=None)]


def read_workbook(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        require(set(SHEET_WIDTHS).issubset(workbook.sheetnames),
                "Required dashboard sheet is missing")
        return {sheet: list(workbook[sheet].iter_rows(min_col=1, max_col=width,
                                                      values_only=True))
                for sheet, width in SHEET_WIDTHS.items()}
    finally:
        workbook.close()


def pseudonymize_sheets(sheets, seed):
    """Return only allowlisted fields, preserving row order and operational values."""
    require(set(SHEET_WIDTHS).issubset(sheets), "Required dashboard sheet is missing")
    members, teams, checks = parse_dashboard(sheets)
    require(len(members) > 0, "No members")
    require(members.ID.is_unique and members.Name.is_unique,
            "Source IDs and names must be unique")
    require(not any(status_anomalies(members).values()), "Source member validation failed")
    require(len(checks) == 8 and checks['검증'].eq('일치').all(),
            "Source participant counts do not agree")

    mapping = build_mapping(members.ID.tolist(), seed)
    names = dict(zip(members.Name, members.ID))
    require(not set(names).intersection(new_name for _, new_name in mapping.values()),
            "Replacement name collides with source name")

    def new_id(value):
        if not value:
            return ""
        require(value in mapping, "Source owner ID has no member reference")
        return mapping[value][0]

    def new_name(value):
        require(value in names, "Source name has no unique member reference")
        return mapping[names[value]][1]

    # Map identities only. In particular, never sort data rows by replacement ID.
    output_members = members.copy()
    output_members['ID'] = members.ID.map(new_id)
    output_members['Name'] = members.Name.map(new_name)
    output_members['Owner ID'] = members['Owner ID'].map(new_id)
    result = {'Members': records(output_members)}

    for sheet in TEAM_SHEETS:
        source = teams[sheet]
        event_col = EVENT_COLS[sheet.replace('_', ' ')]
        expected = members.loc[members[event_col].isin(STATUSES), ['Name', event_col]]
        require(source.Name.is_unique and
                set(zip(source.Name, source.Status)) == set(expected.itertuples(index=False, name=None)),
                "Team roster does not agree with Members")
        # Reject mismatched team attributes and unresolved owners instead of guessing.
        roster = members.set_index('Name').loc[source.Name].reset_index(drop=True)
        require(source['Owner ID'].tolist() == [owner or ident for owner, ident in
                zip(roster['Owner ID'], roster.ID)], "Source team owner relation differs from Members")
        power_col = 'Foundry Power' if sheet.startswith('Foundry') else 'Power(M)'
        require(source[power_col].eq(roster[power_col]).all() and
                source.Furnace.eq(roster.Furnace).all(), "Source team stats differ from Members")
        if sheet.startswith('Foundry'):
            require(source.groupby('Team').Role.apply(lambda group: group.eq('Leader').sum()).eq(1).all(),
                    "Each Foundry team must have one leader")
        out = source.copy()
        out['Name'] = source.Name.map(new_name)
        out['Owner ID'] = source['Owner ID'].map(new_id)
        result[sheet] = records(out)

    # Import rows have names rather than account IDs, so use the verified
    # source name -> source ID -> replacement name relation.
    for event, sheet in IMPORTS.items():
        rows = pad_rows(sheets[sheet], 8)
        header = ['Name', 'Legion', 'Status', '', 'L1 Join', 'L1 Sub', 'L2 Join', 'L2 Sub']
        require([clean_text(value) for value in rows[0]] == header,
                "Unexpected participant import header")
        expected_counts = [int(value) for value in rows[1][4:8]]
        source_rows = [[clean_text(value) for value in row[:3]]
                       for row in rows[1:] if clean_text(row[0])]
        expected_rows = {(name, legion, status)
                         for legion in ('L1', 'L2')
                         for name, status in zip(members.Name,
                                                 members[EVENT_COLS[f'{event} {legion}']])
                         if status in STATUSES}
        require(len(source_rows) == len(set(map(tuple, source_rows))) and
                set(map(tuple, source_rows)) == expected_rows,
                "Source participant import does not agree with Members")
        result[sheet] = [header] + [
            [new_name(name), legion, status, ''] + (expected_counts if i == 0 else [None] * 4)
            for i, (name, legion, status) in enumerate(source_rows)]

    # Independent readback: prove identities changed, while all table rows,
    # statistics, roles, statuses and counts remain in their original order.
    after, after_teams, after_checks = parse_dashboard(result)
    require(after.ID.is_unique and after.Name.is_unique and len(after) == len(members),
            "Replacement identities are not bijective")
    require(not set(after.ID).intersection(members.ID) and not set(after.Name).intersection(members.Name),
            "Source identity retained")
    identity_columns = ['ID', 'Name', 'Owner ID']
    require(after.drop(columns=identity_columns).equals(members.drop(columns=identity_columns)),
            "Non-identifying member fields changed")
    require(after_checks.equals(checks), "Participant count verification changed")
    require(after['Owner ID'].tolist() == members['Owner ID'].map(new_id).tolist(),
            "Ownership reference changed")
    for sheet, source in teams.items():
        after_team = after_teams[sheet]
        require(after_team.Name.tolist() == source.Name.map(new_name).tolist() and
                after_team['Owner ID'].tolist() == source['Owner ID'].map(new_id).tolist() and
                after_team.drop(columns=['Name', 'Owner ID']).equals(source.drop(columns=['Name', 'Owner ID'])),
                "Team row or reference changed")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Authorized local XLSX snapshot; never publish it')
    parser.add_argument('--output', type=Path, required=True, help='Destination JSON file')
    parser.add_argument('--seed-file', type=Path, required=True,
                        help='Private file containing a 64-character hexadecimal seed')
    parser.add_argument('--overwrite', action='store_true')
    args = parser.parse_args()
    require(args.source.suffix.lower() == '.xlsx' and args.output.suffix.lower() == '.json',
            "Expected .xlsx source and .json output")
    require(not args.output.exists() or args.overwrite, "Output exists; use --overwrite intentionally")
    seed_text = args.seed_file.read_text(encoding='utf-8').strip()
    require(len(seed_text) == 64 and all(c in '0123456789abcdefABCDEF' for c in seed_text),
            "Seed must contain exactly 64 hexadecimal characters")
    result = pseudonymize_sheets(read_workbook(args.source), int(seed_text, 16))
    # Write only after all validation has succeeded; never persist the mapping.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', delete=False,
                                     dir=args.output.parent, suffix='.tmp') as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write('\n')
        temp = Path(handle.name)
    temp.replace(args.output)
    print(f"Created {len(result['Members']) - 1} pseudonyms; four team sheets and eight count checks passed.")


if __name__ == '__main__':
    main()
