# -*- coding: utf-8 -*-
"""Minimal MuMu 12 external_renderer_ipc screenshot backend.

This is the same fast path ALAS uses for MuMu12 (`nemu_ipc`).  It is optional:
any failure returns control to AdbDevice and the raw/PNG fallback is used.
"""
from __future__ import print_function

import ctypes
import os
import time

import cv2
import numpy as np


class NemuIpcError(Exception):
    pass


def _serial_to_id(serial):
    try:
        port = int(str(serial).split(":")[1])
    except (IndexError, ValueError):
        return None
    index, offset = divmod(port - 16384 + 16, 32)
    offset -= 16
    if 0 <= index < 32 and offset in (-2, -1, 0, 1, 2):
        return index
    return None


def _candidate_folders():
    env = os.environ.get("MUMU_FOLDER")
    if env:
        yield env
    for p in (
        r"E:\MuMu Player 12",
        r"D:\MuMu Player 12",
        r"D:\Program Files\Netease\MuMuPlayer-12.0",
        r"C:\Program Files\Netease\MuMuPlayer-12.0",
        r"C:\Program Files\MuMuPlayer-12.0",
    ):
        yield p


def _load_dll(folder):
    for rel in (
        "shell/sdk/external_renderer_ipc.dll",
        "nx_device/12.0/shell/sdk/external_renderer_ipc.dll",
        "nx_main/sdk/external_renderer_ipc.dll",
    ):
        path = os.path.abspath(os.path.join(folder, rel))
        if not os.path.exists(path):
            continue
        try:
            return ctypes.CDLL(path), path
        except OSError:
            continue
    return None, None


class NemuIpc(object):
    def __init__(self, serial, folder=None, display_id=0):
        self.serial = str(serial)
        self.instance_id = _serial_to_id(serial)
        if self.instance_id is None:
            raise NemuIpcError("无法从 serial 推断 MuMu 实例编号")
        self.display_id = int(display_id)
        self.lib = None
        self.folder = None
        for candidate in ([folder] if folder else []) + list(_candidate_folders()):
            if not candidate:
                continue
            lib, path = _load_dll(candidate)
            if lib is not None:
                self.lib = lib
                self.folder = candidate
                break
        if self.lib is None:
            raise NemuIpcError("找不到可加载的 external_renderer_ipc.dll")
        self.connect_id = 0
        self.width = 0
        self.height = 0

    def connect(self):
        if self.connect_id:
            return
        cid = self.lib.nemu_connect(self.folder, self.instance_id)
        if not cid:
            raise NemuIpcError("nemu_connect 失败")
        self.connect_id = cid

    def disconnect(self):
        if self.connect_id:
            try:
                self.lib.nemu_disconnect(self.connect_id)
            except Exception:
                pass
            self.connect_id = 0

    def _resolution(self):
        w = ctypes.pointer(ctypes.c_int(0))
        h = ctypes.pointer(ctypes.c_int(0))
        null = ctypes.POINTER(ctypes.c_int)()
        ret = self.lib.nemu_capture_display(
            self.connect_id, self.display_id, 0, w, h, null)
        if ret > 0:
            raise NemuIpcError("nemu_capture_display 分辨率失败: %s" % ret)
        self.width = w.contents.value
        self.height = h.contents.value
        if self.width <= 0 or self.height <= 0:
            raise NemuIpcError("nemu 分辨率无效")

    def screenshot(self):
        self.connect()
        if not self.width or not self.height:
            self._resolution()
        length = self.width * self.height * 4
        w = ctypes.pointer(ctypes.c_int(self.width))
        h = ctypes.pointer(ctypes.c_int(self.height))
        buf = (ctypes.c_ubyte * length)()
        ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte))
        ret = self.lib.nemu_capture_display(
            self.connect_id, self.display_id, length, w, h, ptr)
        if ret > 0:
            raise NemuIpcError("nemu_capture_display 截图失败: %s" % ret)
        arr = np.ctypeslib.as_array(buf).reshape((self.height, self.width, 4))
        # MuMu returns RGBA bottom-up on this build.
        bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
        return cv2.flip(bgr, 0)
