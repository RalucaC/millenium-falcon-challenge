"""API tests: POST /api/odds and GET /api/healthz, on app databases built from the fixtures.

Each test class builds its own app database in a temporary folder with `populate()`, so the
tests never touch backend/db.sqlite3. Run from backend/: `../.venv/bin/python manage.py test`.
"""

import json
import tempfile
from pathlib import Path
from typing import Any, ClassVar

from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from odds.loader import populate

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"
EXAMPLES = FIXTURES / "examples"


class AppDbTestCase(SimpleTestCase):
    """Builds the app database from `config` once for the class."""

    config: ClassVar[Path] = EXAMPLES / "millennium-falcon.json"
    _tmp: ClassVar[tempfile.TemporaryDirectory[str]]
    _settings: ClassVar[override_settings]

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        cls._tmp = tempfile.TemporaryDirectory(prefix="odds-test-")
        cls._settings = override_settings(CONFIG_PATH=cls.config, APP_DB_PATH=Path(cls._tmp.name) / "app.sqlite3")
        cls._settings.enable()
        populate()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._settings.disable()
        cls._tmp.cleanup()
        super().tearDownClass()

    def post_odds(self, body: Any) -> Any:
        return self.client.post("/api/odds", data=json.dumps(body), content_type="application/json")


class ChallengeExamplesTests(AppDbTestCase):
    def test_examples_give_the_expected_odds(self) -> None:
        for example in sorted(EXAMPLES.glob("example*")):
            with self.subTest(example=example.name):
                empire = json.loads((example / "empire.json").read_text())
                expected = json.loads((example / "expected.json").read_text())["odds"]
                response = self.post_odds(empire)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"odds": expected})

    def test_no_hunters_gives_100(self) -> None:
        response = self.post_odds({"countdown": 8, "bounty_hunters": []})
        self.assertEqual(response.json(), {"odds": 100})

    def test_countdown_below_fastest_path_gives_0(self) -> None:
        response = self.post_odds({"countdown": 0, "bounty_hunters": []})
        self.assertEqual(response.json(), {"odds": 0})


class TriangleLoopTests(AppDbTestCase):
    """Phase 1 alone gives 90; only the whole-graph search (phase 2) finds the 100 loop."""

    config = FIXTURES / "triangle_loop" / "millennium-falcon.json"

    def test_phase_2_finds_the_loop(self) -> None:
        empire = json.loads((FIXTURES / "triangle_loop" / "empire.json").read_text())
        response = self.post_odds(empire)
        self.assertEqual(response.json(), {"odds": 100})


class InvalidRequestTests(AppDbTestCase):
    def test_invalid_empire_lists_every_field(self) -> None:
        response = self.post_odds({"countdown": -1, "bounty_hunters": [{"planet": "", "day": "x"}]})
        self.assertEqual(response.status_code, 400)
        errors = response.json()["errors"]
        self.assertEqual(set(errors), {"countdown", "bounty_hunters[0].planet", "bounty_hunters[0].day"})

    def test_not_an_object(self) -> None:
        response = self.post_odds([1, 2])
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"errors": {"": "must be a JSON object"}})

    def test_invalid_json(self) -> None:
        response = self.client.post("/api/odds", data="{not json", content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"errors": {"": "invalid JSON"}})

    def test_json_nested_too_deeply(self) -> None:
        response = self.client.post("/api/odds", data="[" * 100_000, content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"errors": {"": "invalid JSON"}})

    def test_not_json_content_type(self) -> None:
        response = self.client.post("/api/odds", data="countdown=8", content_type="text/plain")
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json(), {"errors": {"": "must be sent as application/json"}})

    @override_settings(DATA_UPLOAD_MAX_MEMORY_SIZE=100)
    def test_body_too_large(self) -> None:
        with self.assertLogs("common.errors", "WARNING"):
            response = self.post_odds({"countdown": 8, "bounty_hunters": [{"planet": "Hoth", "day": 1}] * 10})
        self.assertEqual(response.status_code, 413)
        self.assertIn("request body too large", response.json()["errors"][""])

    def test_get_is_not_allowed(self) -> None:
        response = self.client.get("/api/odds")
        self.assertEqual(response.status_code, 405)
        self.assertIn("POST", response["Allow"])
        self.assertEqual(set(response.json()), {"errors"})

    def test_unknown_url_gives_json_404(self) -> None:
        for url in ("/api/odds/", "/nothing"):
            with self.subTest(url=url):
                response = self.client.post(url)
                self.assertEqual(response.status_code, 404)
                self.assertEqual(response.json(), {"errors": {"": "not found"}})


class HealthTests(AppDbTestCase):
    def test_ready(self) -> None:
        response = self.client.get("/api/healthz")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_not_ready_without_app_database(self) -> None:
        with (
            tempfile.TemporaryDirectory() as empty,
            override_settings(APP_DB_PATH=Path(empty) / "missing.sqlite3"),
            self.assertLogs("odds.views", "WARNING"),
            self.assertLogs("django.request", "ERROR"),
        ):
            response = self.client.get("/api/healthz")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"errors": {"": "not ready"}})


class InitOddsTests(SimpleTestCase):
    def test_command_builds_the_app_database(self) -> None:
        with (
            tempfile.TemporaryDirectory() as tmp,
            override_settings(CONFIG_PATH=EXAMPLES / "millennium-falcon.json", APP_DB_PATH=Path(tmp) / "app.sqlite3"),
        ):
            call_command("init_odds", stdout=(out := _Output()))
            self.assertIn("App database built: 5 routes", out.text)
            self.assertTrue((Path(tmp) / "app.sqlite3").is_file())

    def test_invalid_config_stops_the_server(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "millennium-falcon.json"
            config.write_text(json.dumps({"autonomy": "six", "departure": "Tatooine", "arrival": "Endor"}))
            with (
                override_settings(CONFIG_PATH=config, APP_DB_PATH=Path(tmp) / "app.sqlite3"),
                self.assertRaises(ImproperlyConfigured),
            ):
                populate()


class _Output:
    """Minimal stdout for call_command."""

    def __init__(self) -> None:
        self.text = ""

    def write(self, text: str) -> None:
        self.text += text

    def flush(self) -> None:
        pass
