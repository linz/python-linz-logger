import json
import os

from .logger import LogLevel, get_log, remove_contextvars, set_contextvars, set_level


def test_hello_without_name():
    """Test with no parameter."""
    assert get_log() is not None


def test_trace(capsys):
    """Test trace level"""
    set_level(LogLevel.trace)
    get_log().trace("abc")
    stdout, _ = capsys.readouterr()
    log = json.loads(stdout)
    assert log["level"] == 10
    assert log["msg"] == "abc"


def test_trace_at_debug_level(capsys):
    """Test trace level outputs nothing when log set to debug"""
    set_level(LogLevel.debug)
    get_log().trace("abc")
    stdout, _ = capsys.readouterr()
    assert stdout == ""


def test_per_logger_levels(capsys, monkeypatch):
    """Only loggers without their own level follow changes to the global level."""
    monkeypatch.setattr("linz_logger.logger.current_level", LogLevel.info)
    default = get_log()
    verbose = get_log(level=LogLevel.trace)
    quiet = get_log(level=LogLevel.warning)

    quiet.info("hidden")
    verbose.trace("details")
    default.info("before")
    set_level(LogLevel.error)
    default.info("hidden")
    quiet.warning("warning")
    verbose.debug("debug")

    stdout, _ = capsys.readouterr()
    assert [json.loads(line)["msg"] for line in stdout.splitlines()] == ["details", "before", "warning", "debug"]


def test_bound_logger_keeps_level(capsys):
    log = get_log(level=LogLevel.error).bind(task="import")
    log.warning("hidden")
    log.error("failure")

    stdout, _ = capsys.readouterr()
    event = json.loads(stdout)
    assert event["task"] == "import"
    assert event["level"] == LogLevel.error.value
    assert event["msg"] == "failure"


def test_timestamp(capsys):
    """Test timestamp is actually a timestamp"""
    set_level(LogLevel.trace)

    systime = int(os.popen("date +%s").read()) * 1000
    get_log().trace("abc")
    stdout, _ = capsys.readouterr()
    log = json.loads(stdout)

    assert -10000 < log["time"] - systime < 10000


def test_contextvars(capsys):
    set_contextvars({"ip": "192.168.0.2", "country": "NZ"})

    get_log().trace("abc")
    stdout, _ = capsys.readouterr()
    log = json.loads(stdout)

    assert log["ip"] == "192.168.0.2"
    assert log["country"] == "NZ"

    remove_contextvars(["country"])

    get_log().trace("def")
    stdout, _ = capsys.readouterr()
    log = json.loads(stdout)

    assert not "country" in log
