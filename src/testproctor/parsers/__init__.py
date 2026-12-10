"""Language parsers that produce the common test model."""

from testproctor.parsers.javascript import parse_javascript_tests
from testproctor.parsers.python import parse_python_tests

__all__ = ["parse_javascript_tests", "parse_python_tests"]
