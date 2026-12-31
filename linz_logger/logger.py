import os
import time
from enum import Enum
from functools import partial
from platform import node
from typing import Any, MutableMapping

import structlog
from structlog.contextvars import bind_contextvars, clear_contextvars, merge_contextvars, unbind_contextvars
from structlog.exceptions import DropEvent
from structlog.typing import Processor
from ulid import ULID


class LogLevel(Enum):
    """
    Convert to pinojs standard level numbers
    """

    critical = 60
    exception = 50
    error = 50
    warn = 40
    warning = 40
    info = 30
    debug = 20
    notset = 10
    trace = 10


current_level = LogLevel.debug
structlog.PrintLogger.trace = structlog.PrintLogger.msg  # type: ignore[attr-defined]
pid = os.getpid()
hostname = node()
ulid = str(ULID())
clear_contextvars()


def set_level(level: LogLevel):
    """
    Set the loggging level.
    All logs less than the given value will not be displayed.
    """
    global current_level
    current_level = level


def set_contextvars(key_value: dict):
    """Set the context variables.

    Args:
        key_value (dict): A dictionnary of key-value pairs.
    """
    bind_contextvars(**key_value)


def remove_contextvars(keys):
    """Remove the context variables.

    Args:
        keys (list): A list of keys.
    """
    unbind_contextvars(*keys)


def level_filter(_, __, event_dict: MutableMapping[str, Any], *, level: LogLevel | None = None):
    """
    Silently drop logs lower than the set level.
    """
    threshold = current_level if level is None else level
    if event_dict.get("level", 0) < threshold.value:
        raise DropEvent
    return event_dict


# This is a standard format for the function so it needs all three arguments
# Even thought we do not use them
# pylint: disable=unused-argument
def add_default_keys(current_logger, method_name: str, event_dict: MutableMapping[str, Any]):
    """
    Configure structlog to output the same format as pinojs
    {
        "level": 30,
        "time": 1571696532994,
        "pid": 10671,
        "hostname": "Ubuntu1",
        "id": "01DQR6KQG0K60TP4T1C4VC5P74",
        "msg": "SomeMessage",
        "v": 1
    }
    """
    event_dict["level"] = LogLevel[method_name].value if LogLevel[method_name] else 10
    # Time needs to be in ms
    event_dict["time"] = int(time.time() * 1000)
    # Standard keys that need to be added
    event_dict["v"] = 1
    event_dict["pid"] = pid
    event_dict["hostname"] = hostname
    event_dict["id"] = ulid
    # Remap event -> msg
    event_dict["msg"] = event_dict["event"]
    del event_dict["event"]
    return event_dict


def _processors(level: LogLevel | None = None) -> list[Processor]:
    return [
        merge_contextvars,
        add_default_keys,
        level_filter if level is None else partial(level_filter, level=level),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.JSONRenderer(),
    ]


structlog.configure(processors=_processors())


def get_log(level: LogLevel | None = None):
    """Get a JSON logger with a fixed level or follow the global level set by set_level()."""
    if level is None:
        log = structlog.get_logger()
    else:
        log = structlog.wrap_logger(None, processors=_processors(level))
    log.trace = partial(trace, log)
    return log


def trace(self, event, **kw):
    """
    add trace level
    """
    return self._proxy_to_logger("trace", event, **kw)
