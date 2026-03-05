import json
import logging
import pytest
from unittest.mock import patch

from backend.core.logging import StructuredFormatter, PlainFormatter, configure_logging


class TestStructuredFormatter:

    def test_outputs_valid_json(self):
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="Hello world", args=(), exc_info=None,
        )
        output = formatter.format(record)
        parsed = json.loads(output)
        assert parsed["message"] == "Hello world"

    def test_maps_severity(self):
        formatter = StructuredFormatter()
        for level, expected in [
            (logging.DEBUG, "DEBUG"),
            (logging.INFO, "INFO"),
            (logging.WARNING, "WARNING"),
            (logging.ERROR, "ERROR"),
            (logging.CRITICAL, "CRITICAL"),
        ]:
            record = logging.LogRecord(
                name="test", level=level, pathname="", lineno=0,
                msg="test", args=(), exc_info=None,
            )
            parsed = json.loads(formatter.format(record))
            assert parsed["severity"] == expected

    def test_includes_timestamp(self):
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert "timestamp" in parsed

    def test_includes_logger_name(self):
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="backend.api.jobs", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert parsed["logger"] == "backend.api.jobs"

    def test_includes_extra_fields(self):
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        record.request_id = "req-123"
        record.project_id = "proj-456"
        record.job_id = "job-789"
        parsed = json.loads(formatter.format(record))
        assert parsed["request_id"] == "req-123"
        assert parsed["project_id"] == "proj-456"
        assert parsed["job_id"] == "job-789"

    def test_omits_missing_extra_fields(self):
        formatter = StructuredFormatter()
        record = logging.LogRecord(
            name="test", level=logging.INFO, pathname="", lineno=0,
            msg="test", args=(), exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert "request_id" not in parsed
        assert "project_id" not in parsed
        assert "job_id" not in parsed

    def test_includes_exception_info(self):
        formatter = StructuredFormatter()
        try:
            raise ValueError("boom")
        except ValueError:
            import sys
            record = logging.LogRecord(
                name="test", level=logging.ERROR, pathname="", lineno=0,
                msg="error occurred", args=(), exc_info=sys.exc_info(),
            )
        parsed = json.loads(formatter.format(record))
        assert "exception" in parsed
        assert "ValueError" in parsed["exception"]


class TestPlainFormatter:

    def test_outputs_readable_format(self):
        formatter = PlainFormatter()
        record = logging.LogRecord(
            name="backend.api", level=logging.INFO, pathname="", lineno=0,
            msg="Starting up", args=(), exc_info=None,
        )
        output = formatter.format(record)
        assert "INFO" in output
        assert "backend.api" in output
        assert "Starting up" in output


class TestConfigureLogging:

    def test_sets_up_handler(self):
        with patch("backend.core.logging.settings") as mock_settings:
            mock_settings.ENVIRONMENT = "development"
            configure_logging()

        root = logging.getLogger()
        assert len(root.handlers) >= 1

    def test_uses_structured_formatter_in_production(self):
        with patch("backend.core.logging.settings") as mock_settings:
            mock_settings.ENVIRONMENT = "production"
            configure_logging()

        root = logging.getLogger()
        has_structured = any(
            isinstance(h.formatter, StructuredFormatter) for h in root.handlers
        )
        assert has_structured
