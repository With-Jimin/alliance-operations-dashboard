"""Regression checks for the public demo's referential integrity and totals."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data import parse_dashboard, participant_counts, status_anomalies, EVENT_COLS, STATUSES


class DemoIntegrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = json.loads((ROOT / "demo_data.json").read_text(encoding="utf-8"))
        cls.members, cls.teams, cls.checks = parse_dashboard(raw)

    def test_population(self):
        self.assertEqual(len(self.members), 96)
        self.assertTrue(self.members.ID.is_unique)
        self.assertTrue(self.members.Name.is_unique)
        self.assertTrue(self.members.Name.str.fullmatch(r"Member_\d{3}").all())
        self.assertTrue(self.members.ID.str.fullmatch(r"100\d{3}").all())
        self.assertTrue(all(v == 0 for v in status_anomalies(self.members).values()))
        c = participant_counts(self.members).pivot(index="Event", columns="Status", values="Count")
        self.assertEqual(c.loc["Canyon L1"].tolist(), [29, 0])
        self.assertEqual(c.loc["Canyon L2"].tolist(), [11, 4])
        self.assertEqual(c.loc["Foundry L1"].tolist(), [28, 1])
        self.assertEqual(c.loc["Foundry L2"].tolist(), [14, 3])

    def test_owner_references(self):
        owners = self.members.loc[self.members["Owner ID"] != "", "Owner ID"]
        self.assertTrue(owners.isin(self.members.ID).all())
        self.assertGreater(len(owners), 0)

    def test_team_rosters(self):
        self.assertEqual(len(self.teams), 4)
        by_name = self.members.set_index("Name")
        for name, team in self.teams.items():
            event = EVENT_COLS[name.replace("_", " ")]
            current = self.members[self.members[event].isin(STATUSES)]
            self.assertEqual(set(zip(team.Name, team.Status)), set(zip(current.Name, current[event])))
            self.assertFalse(team.Name.duplicated().any())
            power = "Foundry Power" if name.startswith("Foundry") else "Power(M)"
            for _, row in team.iterrows():
                member = by_name.loc[row.Name]
                self.assertEqual(row["Owner ID"], member["Owner ID"] or member["ID"])
                self.assertEqual(row.Furnace, member.Furnace)
                self.assertEqual(row[power], member[power])
            if name.startswith("Foundry"):
                self.assertTrue((team.groupby("Team").Role.apply(lambda roles: (roles == "Leader").sum()) == 1).all())

    def test_validation(self):
        self.assertEqual(len(self.checks), 8)
        self.assertTrue((self.checks["검증"] == "일치").all())


if __name__ == "__main__":
    unittest.main()
