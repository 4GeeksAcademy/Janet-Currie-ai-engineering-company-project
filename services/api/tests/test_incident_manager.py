"""Manager incidents: shared rules, seed counts, and the five endpoints."""

from __future__ import annotations

import unittest
from pathlib import Path

from tests.helpers import REPO_ROOT, auth_header, client, reset_auth_db, reset_inventory_db

FIXTURE = REPO_ROOT / "scripts" / "incidents-healthcore.csv"
# The briefing's branch totals do not match this fixture. These counts are the
# 94 analyzer-valid rows after the required clinic map. Status and category totals match.
EXPECTED_BRANCHES = {
    "central": 7,
    "austin_north": 7,
    "dallas_uptown": 0,
    "houston_med_center": 7,
    "san_antonio_west": 0,
    "miami_brickell": 7,
    "miami_doral": 0,
    "orlando_east": 7,
    "tampa_bay": 7,
    "atlanta_midtown": 13,
    "savannah": 6,
    "london_city": 11,
    "london_west": 11,
    "manchester_central": 11,
}


class SharedRulesTest(unittest.TestCase):
    def test_fixture_stays_94_valid_and_6_invalid(self) -> None:
        from incident_rules.load import load_incidents
        from incident_rules.validate import validate_records

        result = validate_records(load_incidents(FIXTURE))
        self.assertEqual(result.total, 100)
        self.assertEqual(len(result.valid), 94)
        self.assertEqual(result.invalid_total, 6)

    def test_maps_and_title_boundary(self) -> None:
        from incident_rules.manager import (
            map_branch,
            map_category,
            map_status,
            title_from_description,
        )

        self.assertEqual(map_status("OPEN"), "open")
        self.assertEqual(map_status("CLOSED"), "resolved")
        self.assertEqual(map_category("APPOINTMENT"), "patient_experience")
        self.assertEqual(map_category("ADMINISTRATIVE"), "other")
        self.assertEqual(map_branch("US-GA-02"), "atlanta_midtown")
        self.assertEqual(map_branch("UK-LON-02"), "london_west")
        self.assertEqual(map_branch("NOT-A-CLINIC"), "central")
        raw = "  " + ("a" * 130)
        self.assertEqual(title_from_description(raw), ("  " + ("a" * 130))[:120].strip())
        self.assertEqual(len(title_from_description(raw)), 118)

    def test_unknown_status_is_rejected(self) -> None:
        from incident_rules.manager import MapError, map_status

        with self.assertRaises(MapError):
            map_status("PENDING")


class ManagerApiTest(unittest.TestCase):
    def setUp(self) -> None:
        reset_auth_db()
        reset_inventory_db()
        self.headers = auth_header()

    def test_jwt_is_required(self) -> None:
        self.assertEqual(client.get("/api/incidents").status_code, 401)
        self.assertEqual(client.get("/api/incidents/summary").status_code, 401)

    def test_create_list_detail_and_transition(self) -> None:
        created = client.post(
            "/api/incidents",
            headers=self.headers,
            json={
                "title": "Portal timeout",
                "description": "The billing portal stopped responding at the front desk.",
                "category": "it_system",
                "origin": "branch",
                "branch": "miami_brickell",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        body = created.json()
        self.assertEqual(body["status"], "open")
        self.assertNotIn("patient_id", body)
        listed = client.get(
            "/api/incidents",
            headers=self.headers,
            params={"status": "open", "branch": "miami_brickell", "origin": "branch"},
        )
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 1)
        detail = client.get(f"/api/incidents/{body['id']}", headers=self.headers)
        self.assertEqual(detail.status_code, 200)
        moved = client.patch(
            f"/api/incidents/{body['id']}/status",
            headers=self.headers,
            json={"status": "in_progress"},
        )
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.json()["status"], "in_progress")
        same = client.patch(
            f"/api/incidents/{body['id']}/status",
            headers=self.headers,
            json={"status": "in_progress"},
        )
        self.assertEqual(same.status_code, 400)
        backward = client.patch(
            f"/api/incidents/{body['id']}/status",
            headers=self.headers,
            json={"status": "open"},
        )
        self.assertEqual(backward.status_code, 400)

    def test_invalid_body_is_400_and_missing_is_404(self) -> None:
        response = client.post("/api/incidents", headers=self.headers, json={"title": " "})
        self.assertEqual(response.status_code, 400)
        self.assertIn("errors", response.json())
        self.assertNotIn("patient", response.text.lower())
        missing = client.get("/api/incidents/" + "ab" * 16, headers=self.headers)
        self.assertEqual(missing.status_code, 404)
        malformed = client.get("/api/incidents/not-an-id", headers=self.headers)
        self.assertEqual(malformed.status_code, 400)

    def test_empty_summary_includes_zero_branches(self) -> None:
        response = client.get("/api/incidents/summary", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["total"], 0)
        self.assertEqual(body["by_branch"]["dallas_uptown"], 0)
        self.assertEqual(len(body["by_branch"]), 14)
        self.assertEqual(len(body["by_category"]), 9)

    def test_seed_counts_and_second_run(self) -> None:
        import seed_incidents

        import_csv = seed_incidents.import_csv

        first = import_csv(FIXTURE)
        self.assertEqual(first, 0)
        summary = client.get("/api/incidents/summary", headers=self.headers).json()
        self.assertEqual(summary["total"], 94)
        self.assertEqual(summary["by_status"], {"open": 28, "in_progress": 0, "resolved": 52, "discarded": 14})
        self.assertEqual(summary["by_category"]["patient_experience"], 61)
        self.assertEqual(summary["by_category"]["billing_error"], 20)
        self.assertEqual(summary["by_category"]["other"], 13)
        self.assertEqual(summary["by_origin"], {"customer": 94, "branch": 0, "internal": 0})
        self.assertEqual(summary["by_branch"], EXPECTED_BRANCHES)
        second = import_csv(FIXTURE)
        self.assertEqual(second, 0)
        again = client.get("/api/incidents/summary", headers=self.headers).json()
        self.assertEqual(again["total"], 94)
        self.assertEqual(again["by_status"]["open"], 28)

    def test_identifying_text_is_refused_without_echo(self) -> None:
        secret = "Patient Jane Doe MRN-12345"
        response = client.post(
            "/api/incidents",
            headers=self.headers,
            json={
                "title": "Front desk note",
                "description": secret,
                "category": "patient_experience",
                "origin": "customer",
                "branch": "central",
            },
        )
        self.assertEqual(response.status_code, 400)
        self.assertNotIn("Jane", response.text)
        self.assertEqual(client.get("/api/incidents", headers=self.headers).json(), [])


if __name__ == "__main__":
    unittest.main()
