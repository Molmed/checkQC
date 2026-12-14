from pathlib import Path
from urllib.parse import urlencode

import tornado.web
from tornado.testing import *
import json
from unittest.mock import patch

from checkQC.web_app import CheckQCHandler, WebApp
from checkQC import __version__


class TestWebApp(AsyncHTTPTestCase):

    def get_app(self):
        routes = WebApp._routes(
            monitoring_path="tests/resources/monitored_dir",
            qc_config_file=None
        )
        return tornado.web.Application(routes)

    def test_qc_endpoint(self):
        response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX')
        self.assertEqual(response.code, 200)
        result = json.loads(response.body)
        # Test data produce fatal qc errors
        self.assertEqual(result["exit_status"], 1)

    def test_qc_invalid_endpoint(self):
        response = self.fetch('/qc/foo')
        self.assertEqual(response.code, 404)

    def test_unexpected_error_returns_500_with_output(self):
        with patch.object(
            CheckQCHandler,
            "_run_check_qc",
            side_effect=RuntimeError("unexpected failure"),
        ):
            response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX')

        self.assertEqual(response.code, 500)
        result = json.loads(response.body)
        error_substring = "An error occurred while processing the QC request: unexpected failure \nTraceback"
        self.assertIn(error_substring, result["reason"])

    def test_qc_downgrade_errors(self):
        response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX?downgrade=ReadsPerSampleHandler,UndeterminedPercentageHandler')
        result = json.loads(response.body)
        self.assertEqual(response.code, 200)
        # Test data no longer produce fatal qc errors
        self.assertEqual(result["exit_status"], 0)


class TestWebAppWithNonUsefulConfig(AsyncHTTPTestCase):

    def get_app(self):
        routes = WebApp._routes(
            monitoring_path="tests/resources/monitored_dir",
            qc_config_file="tests/resources/incomplete_config.yaml"
        )
        return tornado.web.Application(routes)

    def test_qc_fail_fast_for_unknown_config(self):
        response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX')
        self.assertEqual(response.code, 500)


class TestWebAppOverrideConfigFallback(AsyncHTTPTestCase):

    def get_app(self):
        routes = WebApp._routes(
            monitoring_path="tests/resources/monitored_dir",
            qc_config_file=str(
                Path("checkQC/default_config/config.yaml").resolve()
            ),
        )
        return tornado.web.Application(routes)

    def assert_override_falls_back(self, override_path):
        url = "/qc/170726_D00118_0303_BCB1TVANXX"
        expected = self.fetch(url)
        query = urlencode({"override_config": str(override_path)})
        response = self.fetch(f"{url}?{query}")

        self.assertEqual(expected.code, 200)
        self.assertEqual(response.code, 200)
        self.assertEqual(json.loads(response.body), json.loads(expected.body))

    def test_missing_override_falls_back_to_startup_config(self):
        self.assert_override_falls_back("/missing/config.yaml")

    def test_incomplete_override_falls_back_to_startup_config(self):
        incomplete_config = Path(
            "tests/resources/incomplete_config.yaml"
        ).resolve()
        self.assert_override_falls_back(incomplete_config)


class TestWebAppReadLengthNotInConfig(AsyncHTTPTestCase):

    def get_app(self):
        routes = WebApp._routes(
            monitoring_path="tests/resources/monitored_dir",
            qc_config_file="tests/resources/read_length_not_in_config.yaml",
        )
        return tornado.web.Application(routes)

    def test_use_closest_read_length(self):
        response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX?useClosestReadLength')
        result = json.loads(response.body)
        self.assertEqual(response.code, 200)
        # Test data produce fatal qc errors
        self.assertEqual(result["exit_status"], 1)

    def test_use_closest_read_length_and_downgrade_errors(self):
        response = self.fetch('/qc/170726_D00118_0303_BCB1TVANXX?useClosestReadLength&downgrade=ReadsPerSampleHandler')
        result = json.loads(response.body)
        self.assertEqual(response.code, 200)
        # Test data produce fatal qc errors
        self.assertEqual(result["exit_status"], 0)

    def test_qc_endpoint_bclconvert(self):
        expected_keys = [
            'qc_reports' ,
            'version',
            'exit_status'
        ]

        response = self.fetch(
            "/qc/200624_A00834_0183_BHMTFYTINY"
            "?demultiplexer=bclconvert"
            "&useClosestReadLength"
        )
        self.assertEqual(response.code, 200)
        result = json.loads(response.body)
        self.assertEqual(result["exit_status"], 1)
        self.assertEqual(result["version"], __version__)
        self.assertEqual(list(result.keys()), expected_keys)
