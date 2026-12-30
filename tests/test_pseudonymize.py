"""Test the identity transformation on invented records, not the real source."""
import copy
import unittest

from data import MEMBER_COLUMNS, parse_dashboard
from scripts.pseudonymize import build_mapping, pseudonymize_sheets


def sample_sheets():
    members = [MEMBER_COLUMNS,
               ['500101', 'Example A', '', 'FC10', 800, 'Join', '', 'Join', '', 8000, None],
               ['500102', 'Example B', '500101', 'FC9', 700, 'Sub', '', '', 'Join', 7000, None],
               ['500103', 'Example C', '', 'FC10', 600, '', 'Join', 'Sub', '', 6000, None],
               ['500104', 'Example D', '500103', 'FC9', 500, '', 'Sub', '', 'Sub', 5000, None]]
    cc_header = ['Team', 'Name', 'Furnace', 'Power(M)', 'Status', 'Owner ID']
    f_header = ['Team', 'Name', 'Furnace', 'Foundry Power', 'Status', 'Owner ID', 'Role']
    imp = ['Name', 'Legion', 'Status', '', 'L1 Join', 'L1 Sub', 'L2 Join', 'L2 Sub']

    def import_rows(people):
        return [imp] + [[name, legion, status, ''] + ([1, 1, 1, 1] if i == 0 else [None] * 4)
                        for i, (name, legion, status) in enumerate(people)]

    return {
        'Members': members,
        'Canyon_L1': [cc_header, ['Left', 'Example A', 'FC10', 800, 'Join', '500101'],
                      ['Backup', 'Example C', 'FC10', 600, 'Sub', '500103']],
        'Canyon_L2': [cc_header, ['Middle', 'Example B', 'FC9', 700, 'Join', '500101'],
                      ['Backup', 'Example D', 'FC9', 500, 'Sub', '500103']],
        'Foundry_L1': [f_header, ['Team 1', 'Example A', 'FC10', 8000, 'Join', '500101', 'Leader'],
                       ['Team 1', 'Example B', 'FC9', 7000, 'Sub', '500101', '']],
        'Foundry_L2': [f_header, ['Team 2', 'Example C', 'FC10', 6000, 'Join', '500103', 'Leader'],
                       ['Team 2', 'Example D', 'FC9', 5000, 'Sub', '500103', '']],
        'Import_Canyon': import_rows([('Example A', 'L1', 'Join'), ('Example C', 'L1', 'Sub'),
                                      ('Example B', 'L2', 'Join'), ('Example D', 'L2', 'Sub')]),
        'Import_Foundry_Participants': import_rows([('Example A', 'L1', 'Join'), ('Example B', 'L1', 'Sub'),
                                                  ('Example C', 'L2', 'Join'), ('Example D', 'L2', 'Sub')]),
    }


class PseudonymizationTests(unittest.TestCase):
    def test_mapping_is_independent_of_input_order(self):
        ids = ['500101', '500102', '500103', '500104']
        mapping = build_mapping(ids, 42)
        self.assertEqual(mapping, build_mapping(list(reversed(ids)), 42))
        self.assertEqual(set(mapping.values()), {(f'10000{i}', f'Member_{i:03d}') for i in range(1, 5)})
        self.assertNotEqual(mapping, build_mapping(ids, 17))

    def test_all_table_references_and_values_remain_consistent(self):
        source = sample_sheets()
        result = pseudonymize_sheets(source, 42)
        self.assertEqual(result, pseudonymize_sheets(source, 42))
        before, before_teams, checks = parse_dashboard(source)
        after, after_teams, after_checks = parse_dashboard(result)
        mapping = build_mapping(before.ID.tolist(), 42)
        self.assertEqual(after.ID.tolist(), [mapping[i][0] for i in before.ID])
        self.assertEqual(after.Name.tolist(), [mapping[i][1] for i in before.ID])
        self.assertEqual(after['Owner ID'].tolist(), ['', mapping['500101'][0], '', mapping['500103'][0]])
        self.assertTrue(before.drop(columns=['ID','Name','Owner ID']).equals(after.drop(columns=['ID','Name','Owner ID'])))
        self.assertTrue(checks.equals(after_checks))
        for sheet, team in before_teams.items():
            self.assertTrue(team.drop(columns=['Name','Owner ID']).equals(after_teams[sheet].drop(columns=['Name','Owner ID'])))
        self.assertNotIn('Example', str(result))
        self.assertNotIn('500101', str(result))

    def test_unresolved_owner_is_rejected(self):
        source = copy.deepcopy(sample_sheets())
        source['Members'][2][2] = '999999'
        with self.assertRaisesRegex(ValueError, 'owner ID'):
            pseudonymize_sheets(source, 42)

    def test_duplicate_name_is_rejected(self):
        source = copy.deepcopy(sample_sheets())
        source['Members'][2][1] = source['Members'][1][1]
        with self.assertRaisesRegex(ValueError, 'unique'):
            pseudonymize_sheets(source, 42)

    def test_same_counts_wrong_participant_are_rejected(self):
        source = copy.deepcopy(sample_sheets())
        source['Import_Canyon'][1][0] = 'Example B'
        with self.assertRaisesRegex(ValueError, 'participant import'):
            pseudonymize_sheets(source, 42)


if __name__ == '__main__':
    unittest.main()
