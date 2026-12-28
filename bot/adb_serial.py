# -*- coding: utf-8 -*-
"""Small ADB serial helpers shared by the panel and task runners.

The input-revision rules are intentionally modest adaptations of the
``SerialStr.revise_serial`` behavior used by AzurLaneAutoScript: strip spaces,
accept common Chinese punctuation and allow a bare emulator port.
"""
from __future__ import print_function

import re


def normalize_serial(value):
    serial = str(value or "").strip()
    for old, new in (("。", "."), ("，", "."), ("：", ":"), (" ", ""), ("\u3000", "")):
        serial = serial.replace(old, new)
    serial = serial.replace("127.0.0.1.", "127.0.0.1:")
    if serial.isdigit():
        port = int(serial)
        if 1000 <= port <= 65535:
            serial = "127.0.0.1:%d" % port
    return serial


def is_valid_serial(value):
    serial = normalize_serial(value)
    return bool(serial and len(serial) <= 128 and re.match(r"^[A-Za-z0-9_.:-]+$", serial))
