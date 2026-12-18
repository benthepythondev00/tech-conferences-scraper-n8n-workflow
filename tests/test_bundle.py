#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "tech-conferences-cfp-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/tech-conferences-scraper"
RUNNER_PATH = ROOT / "scripts" / "run_tech_conferences.py"
TODAY = "2026-12-17"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_tech_conferences", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()
        cls.real_rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

    def test_workflow_shape(self):
        self.assertEqual(self.workflow["name"], "Watch tech conferences and CFP deadlines with Slack and Google Sheets")
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        self.assertEqual(self.workflow["versionId"], "tech-conferences-cfp-watch-v1")
        expected = {
            "Daily schedule",
            "Set watch settings",
            "Run Tech Conferences Scraper",
            "Filter conferences and build digest",
            "Send Slack digest",
            "Split conference rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(self.workflow["connections"]["Daily schedule"]["main"][0][0]["node"], "Set watch settings")
        self.assertEqual(self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"], "Run Tech Conferences Scraper")
        self.assertEqual(self.workflow["connections"]["Run Tech Conferences Scraper"]["main"][0][0]["node"], "Filter conferences and build digest")
        targets = [row["node"] for row in self.workflow["connections"]["Filter conferences and build digest"]["main"][0]]
        self.assertEqual(targets, ["Send Slack digest", "Split conference rows"])
        self.assertEqual(self.workflow["connections"]["Split conference rows"]["main"][0][0]["node"], "Append to Google Sheets")

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 4)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertIn("https://github.com/tech-conferences/conference-data", all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        self.assertIn("techConferencesSeen", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "maxResults": "number",
            "daysAhead": "number",
            "keywords": "string",
            "country": "string",
            "onlineOnly": "boolean",
            "cfpOpenOnly": "boolean",
            "includePast": "boolean",
            "onlyNew": "boolean",
            "stateDays": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertEqual(assignments["maxResults"]["value"], 100)
        self.assertEqual(assignments["daysAhead"]["value"], 365)
        self.assertEqual(assignments["keywords"]["value"], "")
        self.assertEqual(assignments["country"]["value"], "")
        self.assertEqual(assignments["onlineOnly"]["value"], False)
        self.assertEqual(assignments["cfpOpenOnly"]["value"], False)
        self.assertEqual(assignments["includePast"]["value"], True)
        self.assertEqual(assignments["onlyNew"]["value"], True)
        self.assertEqual(assignments["stateDays"]["value"], 365)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Tech Conferences Scraper"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/acts/benthepythondev~tech-conferences-scraper/run-sync-get-dataset-items",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        body = params["body"]
        self.assertTrue(body.startswith("={{ JSON.stringify("))
        self.assertIn("maxResults", body)
        for local_only in ("daysAhead", "keywords", "country", "onlineOnly", "cfpOpenOnly", "includePast", "onlyNew"):
            self.assertNotIn(local_only, body)

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_build_input(self):
        self.assertEqual(self.runner.build_input(), {"maxResults": 100})
        self.assertEqual(self.runner.build_input(max_results=10), {"maxResults": 10})
        for bad in (0, 1001, -5, "abc", True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.runner.build_input(max_results=bad)

    def test_runner_build_filters(self):
        self.assertEqual(self.runner.build_filters(), {
            "days_ahead": 365,
            "keywords": "",
            "country": "",
            "online_only": False,
            "cfp_open_only": False,
            "include_past": True,
        })
        self.assertEqual(
            self.runner.build_filters(
                days_ahead=30,
                keywords="react, GraphQL, react",
                country=" Germany ",
                online_only=True,
                cfp_open_only=True,
                include_past=False,
            ),
            {
                "days_ahead": 30,
                "keywords": "react,GraphQL",
                "country": "Germany",
                "online_only": True,
                "cfp_open_only": True,
                "include_past": False,
            },
        )
        for bad in (
            {"days_ahead": 0},
            {"days_ahead": 3651},
            {"days_ahead": "x"},
            {"keywords": "x" * 101},
            {"keywords": ",".join(f"k{i}" for i in range(21))},
            {"country": "x" * 121},
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    self.runner.build_filters(**bad)

    def test_runner_parse_events_real_rows(self):
        events = self.runner.parse_events(self.real_rows, today=TODAY)
        self.assertEqual(len(events), 10)
        self.assertEqual([event["event_key"] for event in events], [
            "cityjs-singapore-2026-02-04",
            "cityjs-new-delhi-2026-02-12",
            "ai-coding-summit-2026-02-26",
            "vuejs-amsterdam-2026-03-12",
            "javascript-angular-days-2026-03-16",
            "react-advanced-canada-2026-03-24",
            "node-congress-2026-03-26",
            "react-paris-2026-03-26",
            "cityjs-london-2026-04-08",
            "jsdays-2026-04-14",
        ])
        singapore = events[0]
        self.assertEqual(singapore["name"], "CityJS Singapore")
        self.assertEqual(singapore["url"], "https://singapore.cityjsconf.org")
        self.assertEqual(singapore["country"], "Singapore")
        self.assertEqual(singapore["city"], "Singapore")
        self.assertEqual(singapore["startdate"], "2026-02-04")
        self.assertEqual(singapore["enddate"], "2026-02-06")
        self.assertEqual(singapore["cfpenddate"], "2025-12-31")
        self.assertTrue(singapore["cfpurl"].startswith("https://docs.google.com/forms/"))
        self.assertEqual(singapore["cocurl"], "https://singapore.cityjsconf.org/coc")
        self.assertFalse(singapore["online"])
        self.assertEqual(singapore["twitter"], "@cityjsconf")
        self.assertEqual(singapore["bluesky"], "cityjsconf.bsky")
        self.assertEqual(singapore["locales"], "EN")
        self.assertEqual(singapore["days_until"], -316)
        self.assertEqual(singapore["duration_days"], 3)
        self.assertEqual(singapore["status"], "past")
        self.assertEqual(singapore["cfp_status"], "closed")
        self.assertEqual(singapore["cfp_days_left"], -351)
        self.assertEqual(singapore["source"], "Tech Conferences Data")
        self.assertEqual(singapore["scraped_at"], "2026-12-17T22:43:29.261969+00:00")
        self.assertEqual(events[2]["name"], "AI Coding Summit")
        self.assertTrue(events[2]["online"])
        self.assertEqual(events[2]["country"], "")
        self.assertEqual(events[2]["duration_days"], 2)
        self.assertEqual(events[4]["cfp_status"], "none")
        self.assertEqual(events[4]["cfpenddate"], "")
        self.assertIsNone(events[4]["cfp_days_left"])

    def test_runner_parse_events_derived_and_edge_cases(self):
        rows = [
            {"status": "no_results"},
            {"name": "", "startdate": "2026-02-04"},
            {"name": "Bad date", "startdate": "2026-02-30"},
            {
                "name": "Open CFP Summit",
                "url": "https://open.example/",
                "country": "Germany",
                "city": "Berlin",
                "startdate": "2026-12-20",
                "enddate": "2026-12-22",
                "online": True,
                "cfpurl": "https://open.example/cfp",
                "cfpenddate": "2026-12-10",
            },
            {
                "name": "No Deadline Conf",
                "startdate": "2027-01-10",
                "enddate": "2027-01-10",
                "cfpurl": "https://nodeadline.example/cfp",
            },
            {
                "name": "No CFP Conf",
                "startdate": "2026-12-17",
                "enddate": "",
            },
            {
                "name": "Long Conf",
                "startdate": "2027-06-01",
                "enddate": "2027-06-03",
                "online": False,
            },
            {"name": "Long Conf", "startdate": "2027-06-01", "enddate": "2027-06-03"},
        ]
        events = self.runner.parse_events(rows, today=TODAY)
        self.assertEqual([event["name"] for event in events], ["No CFP Conf", "Open CFP Summit", "No Deadline Conf", "Long Conf"])
        by_name = {event["name"]: event for event in events}
        open_summit = by_name["Open CFP Summit"]
        self.assertEqual(open_summit["status"], "upcoming")
        self.assertEqual(open_summit["days_until"], 3)
        self.assertEqual(open_summit["duration_days"], 3)
        self.assertEqual(open_summit["cfp_status"], "closed")
        self.assertEqual(open_summit["cfp_days_left"], -7)
        no_deadline = by_name["No Deadline Conf"]
        self.assertEqual(no_deadline["cfp_status"], "open")
        self.assertIsNone(no_deadline["cfp_days_left"])
        no_cfp = by_name["No CFP Conf"]
        self.assertEqual(no_cfp["status"], "ongoing")
        self.assertEqual(no_cfp["duration_days"], 1)
        self.assertEqual(no_cfp["enddate"], "2026-12-17")
        self.assertEqual(no_cfp["cfp_status"], "none")
        self.assertEqual(len(self.runner.parse_events({"data": [self.real_rows[0]]}, today=TODAY)), 1)
        self.assertEqual(len(self.runner.parse_events({"items": [self.real_rows[0]]}, today=TODAY)), 1)
        self.assertEqual(len(self.runner.parse_events(self.real_rows[0], today=TODAY)), 1)
        self.assertEqual(self.runner.parse_events("bad", today=TODAY), [])
        open_events = self.runner.parse_events(
            [{"name": "Open CFP", "startdate": "2027-01-05", "cfpurl": "https://x.example/cfp", "cfpenddate": "2027-01-01"}],
            cfp_open_only=True,
            today=TODAY,
        )
        self.assertEqual(len(open_events), 1)
        self.assertEqual(open_events[0]["cfp_status"], "open")
        self.assertEqual(open_events[0]["cfp_days_left"], 15)

    def test_runner_filters(self):
        events = self.runner.parse_events(self.real_rows, today=TODAY)
        by_keyword = self.runner.parse_events(self.real_rows, keywords="react", today=TODAY)
        self.assertEqual([event["event_key"] for event in by_keyword], [
            "react-advanced-canada-2026-03-24",
            "react-paris-2026-03-26",
        ])
        by_country = self.runner.parse_events(self.real_rows, country="germany", today=TODAY)
        self.assertEqual([event["event_key"] for event in by_country], ["javascript-angular-days-2026-03-16"])
        online = self.runner.parse_events(self.real_rows, online_only=True, today=TODAY)
        self.assertEqual(len(online), 6)
        self.assertTrue(all(event["online"] for event in online))
        self.assertEqual(self.runner.parse_events(self.real_rows, include_past=False, today=TODAY), [])
        self.assertEqual(self.runner.parse_events(self.real_rows, cfp_open_only=True, today=TODAY), [])
        self.assertEqual(len(events), 10)
        future = [
            {"name": "Near Conf", "startdate": "2027-01-05", "enddate": "2027-01-06"},
            {"name": "Far Conf", "startdate": "2028-06-01", "enddate": "2028-06-02"},
        ]
        windowed = self.runner.parse_events(future, days_ahead=30, include_past=False, today=TODAY)
        self.assertEqual([event["name"] for event in windowed], ["Near Conf"])
        past_and_future = [
            {"name": "Past Conf", "startdate": "2026-01-01", "enddate": "2026-01-02"},
            {"name": "Near Conf", "startdate": "2027-01-05", "enddate": "2027-01-06"},
        ]
        upcoming = self.runner.parse_events(past_and_future, include_past=False, today=TODAY)
        self.assertEqual([event["name"] for event in upcoming], ["Near Conf"])

    def test_runner_filter_new(self):
        events = self.runner.parse_events(self.real_rows, today=TODAY)
        now = int(datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc).timestamp() * 1000)
        fresh, state = self.runner.filter_new(events, {"seen": {}}, now_ms=now, days=365)
        self.assertEqual(len(fresh), 10)
        self.assertEqual(len(state["seen"]), 10)
        self.assertEqual(state["seen"]["cityjs-singapore-2026-02-04"], now)
        again, state2 = self.runner.filter_new(events, state, now_ms=now + 1000, days=365)
        self.assertEqual(again, [])
        self.assertEqual(state2["seen"], state["seen"])
        stale = {
            "seen": {
                "cityjs-singapore-2026-02-04": now - 30 * 86400000,
                "old-key": now - 400 * 86400000,
                "bad": "x",
            }
        }
        fresh2, state3 = self.runner.filter_new([events[1]], stale, now_ms=now, days=365)
        self.assertEqual([event["event_key"] for event in fresh2], ["cityjs-new-delhi-2026-02-12"])
        self.assertEqual(set(state3["seen"]), {"cityjs-singapore-2026-02-04", "cityjs-new-delhi-2026-02-12"})
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "nested" / "state.json"
            self.runner.save_state(path, state)
            roundtrip = self.runner.load_state(path)
            self.assertEqual(roundtrip, state)
            self.assertEqual(self.runner.load_state(pathlib.Path(tmp) / "missing.json"), {"seen": {}})
            bad = pathlib.Path(tmp) / "bad.json"
            bad.write_text("{not json", encoding="utf-8")
            self.assertEqual(self.runner.load_state(bad), {"seen": {}})

    def test_runner_format_digest(self):
        events = self.runner.parse_events(self.real_rows, today=TODAY)
        digest = self.runner.format_digest(events, days_ahead=365, include_past=True)
        self.assertTrue(digest.startswith("Tech conferences: 10 new conferences (next 365 days | include past)"))
        self.assertIn("1. CityJS Singapore\n2026-02-04 to 2026-02-06 | Singapore, Singapore | CFP closed 2025-12-31 | https://singapore.cityjsconf.org", digest)
        self.assertIn("AI Coding Summit", digest)
        self.assertIn("Online", digest)
        self.assertIn("Powered by https://apify.com/benthepythondev/tech-conferences-scraper", digest)
        self.assertEqual(digest.count("Powered by"), 1)
        self.assertEqual(self.runner.format_digest([]), "Tech conferences: 0 new conferences")
        one = self.runner.format_digest([events[0]], days_ahead=30, include_past=False)
        self.assertTrue(one.startswith("Tech conferences: 1 new conference (next 30 days)"))
        self.assertNotIn("include past", one)

    def test_runner_format_ics(self):
        events = self.runner.parse_events(self.real_rows, today=TODAY)
        ics = self.runner.format_ics(events, dtstamp="20261217T224500Z")
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n"))
        self.assertTrue(ics.endswith("END:VCALENDAR\r\n"))
        self.assertIn("BEGIN:VEVENT\r\nUID:cityjs-singapore-2026-02-04@confs.tech\r\nDTSTAMP:20261217T224500Z\r\nDTSTART;VALUE=DATE:20260204\r\nDTEND;VALUE=DATE:20260207\r\nSUMMARY:CityJS Singapore", ics)
        self.assertIn("URL:https://singapore.cityjsconf.org\r\n", ics)
        unfolded = ics.replace("\r\n ", "")
        self.assertIn("CFP: https://docs.google.com/forms/", unfolded)
        self.assertIn("(deadline 2025-12-31)", unfolded)
        self.assertIn("Powered by https://apify.com/benthepythondev/tech-conferences-scraper", unfolded)
        self.assertEqual(ics.count("BEGIN:VEVENT"), 10)
        self.assertEqual(ics.count("END:VEVENT"), 10)
        self.assertIn("SUMMARY:JavaScript & Angular Days", unfolded)
        special = self.runner.parse_events([
            {
                "name": "Conf, with; special\\chars and a very long name that has to be folded across calendar lines cleanly",
                "startdate": "2027-01-05",
                "enddate": "2027-01-05",
                "online": True,
                "cfpurl": "https://x.example/cfp",
                "cfpenddate": "2027-01-01",
            }
        ], today=TODAY)
        special_ics = self.runner.format_ics(special, dtstamp="20261217T224500Z")
        special_unfolded = special_ics.replace("\r\n ", "")
        self.assertIn("SUMMARY:Conf\\, with\\; special\\\\chars", special_unfolded)
        folded = [line for line in special_ics.split("\r\n") if line.startswith(" ")]
        self.assertTrue(folded, "long ICS lines are folded with a leading space")
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in special_ics.split("\r\n")), "folded lines stay within 75 octets")

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--max-results", "45",
                "--days-ahead", "30",
                "--keywords", "react, graphql",
                "--country", "Germany",
                "--online-only",
                "--cfp-open-only",
                "--no-include-past",
                "--state-days", "14",
                "--state-file", "state.json",
                "--ics", "conferences.ics",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["input"], {"maxResults": 45})
        self.assertEqual(data["filters"], {
            "days_ahead": 30,
            "keywords": "react,graphql",
            "country": "Germany",
            "online_only": True,
            "cfp_open_only": True,
            "include_past": False,
        })
        self.assertEqual(data["state_file"], "state.json")
        self.assertEqual(data["state_days"], 14)
        self.assertEqual(data["only_new"], True)
        self.assertEqual(data["ics"], "conferences.ics")

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = {}
        rows = self.real_rows

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["auth"] = self.headers.get("Authorization")
                captured["probe"] = self.headers.get("X-IE-Probe")
                captured["body"] = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = pathlib.Path(tmp)
                state_path = tmp_path / "state.json"
                out_path = tmp_path / "conferences.json"
                ics_path = tmp_path / "conferences.ics"
                gh_out = tmp_path / "github_output.txt"
                cmd = [
                    sys.executable, str(RUNNER_PATH),
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run",
                    "--token", "test-token",
                    "--max-results", "10",
                    "--state-file", str(state_path),
                    "--output", str(out_path),
                    "--ics", str(ics_path),
                    "--github-output", str(gh_out),
                    "--probe",
                ]
                first = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(first.returncode, 0, first.stderr)
                self.assertIn("Tech conferences: 10 new conferences", first.stdout)
                self.assertIn("Saved ICS calendar", first.stdout)
                self.assertEqual(captured["auth"], "Bearer test-token")
                self.assertEqual(captured["probe"], "1")
                self.assertIn("/run?timeout=300", captured["path"])
                self.assertEqual(captured["body"], {"maxResults": 10})
                saved = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(saved), 10)
                self.assertEqual(saved[0]["event_key"], "cityjs-singapore-2026-02-04")
                self.assertEqual(saved[0]["cfp_status"], "closed")
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(state["seen"]), 10)
                self.assertIn("BEGIN:VCALENDAR", ics_path.read_text(encoding="utf-8"))
                gh_text = gh_out.read_text(encoding="utf-8")
                self.assertIn("count=10\n", gh_text)
                self.assertIn("output_path=", gh_text)
                self.assertIn("ics_path=", gh_text)
                self.assertIn("digest<<TECH_CONFERENCES_EOF", gh_text)
                second = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, timeout=60)
                self.assertEqual(second.returncode, 0, second.stderr)
                self.assertIn("Tech conferences: 0 new conferences", second.stdout)
                self.assertEqual(json.loads(out_path.read_text(encoding="utf-8")), [])
                self.assertIn("BEGIN:VCALENDAR", ics_path.read_text(encoding="utf-8"))
                report_all = subprocess.run(
                    cmd + ["--no-only-new", "--output", str(tmp_path / "all.json")],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(report_all.returncode, 0, report_all.stderr)
                self.assertEqual(len(json.loads((tmp_path / "all.json").read_text(encoding="utf-8"))), 10)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":"boom"}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                state_path = pathlib.Path(tmp) / "state.json"
                state_path.write_text('{"seen": {"keep": 1}}', encoding="utf-8")
                proc = subprocess.run(
                    [
                        sys.executable, str(RUNNER_PATH),
                        "--endpoint", f"http://127.0.0.1:{server.server_port}/run",
                        "--token", "test-token",
                        "--state-file", str(state_path),
                        "--output", str(pathlib.Path(tmp) / "conferences.json"),
                    ],
                    cwd=ROOT,
                    text=True,
                    capture_output=True,
                    timeout=60,
                )
                self.assertEqual(proc.returncode, 1)
                self.assertIn("HTTP 500", proc.stderr)
                self.assertEqual(state_path.read_text(encoding="utf-8"), '{"seen": {"keep": 1}}')
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = self.real_rows
        self.assertEqual(len(rows), 10)
        self.assertEqual(rows[0]["name"], "CityJS Singapore")
        self.assertEqual(rows[0]["startdate"], "2026-02-04")
        self.assertEqual(rows[0]["cfpenddate"], "2025-12-31")
        self.assertEqual(rows[2]["name"], "AI Coding Summit")
        self.assertTrue(rows[2]["online"])
        self.assertEqual(rows[9]["name"], "JSDays")
        self.assertEqual(rows[0]["scraped_at"], "2026-12-17T22:43:29.261969+00:00")
        inp = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(inp, {"maxResults": 10})
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/tech-conferences-scraper")
        self.assertEqual(snapshot["actor_id"], "A9kAhPJ4yXOh36e9A")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {row["event"]: row["price_usd"] for row in snapshot["pricing_events"]}
        self.assertEqual(prices, {"apify-actor-start": 5e-05, "apify-default-dataset-item": 0.0025})
        self.assertIsNone(snapshot["upcoming_pricing"])

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for needle in (
            "Tech Conferences & CFP Watch",
            "Import from File",
            "Authorization: Bearer",
            "GitHub Action",
            "How the 365-day dedupe works",
            "How CFP status is calculated",
            "How the ICS calendar works",
            "Cost",
            "Data source, terms and attribution",
            "Compared with other tech conference tools",
            "FAQ",
            "Attribution",
            "Powered by https://apify.com/benthepythondev/tech-conferences-scraper",
            "confs.tech",
            "MIT",
            "45 rows",
        ):
            self.assertIn(needle, readme)
        research = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for needle in (
            "# Listing research:",
            "Date: 2026-12-17",
            "## Search terms",
            "## Rivals",
            "## Applied",
            "## Feature baseline",
            "## AI search (GEO/AEO)",
            "## Rank after live",
        ):
            self.assertIn(needle, research)
        plan = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for needle in ("# Launch week:", "Date: 2026-12-17", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(needle, plan)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        for name in (
            "apify_token", "max_results", "days_ahead", "keywords", "country", "online_only",
            "cfp_open_only", "include_past", "only_new", "state_days", "state_file", "output_path",
            "ics_path", "TECH_CONFERENCES_KEYWORDS", "TECH_CONFERENCES_CFP_OPEN_ONLY",
            "github.action_path", "using: composite",
        ):
            self.assertIn(name, action)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("Tech Conferences & CFP Watch", llms)
        self.assertIn(ACTOR_URL, llms)
        self.assertIn("MIT License", (ROOT / "LICENSE").read_text(encoding="utf-8"))

    def test_prohibited_links_and_dashes(self):
        prohibited = ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_")
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in prohibited:
                self.assertNotIn(bad, text.lower(), f"prohibited {bad!r} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
