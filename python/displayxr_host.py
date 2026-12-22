# Copyright 2026, The DisplayXR Project
# SPDX-License-Identifier: Apache-2.0
"""ctypes binding of displayxr_host.dll and displayxr_host_gl.dll.

Only the standard library: it has to load in any host app's Python.

    import displayxr_host as dxrh
    host, gl = dxrh.load(folder_with_the_dlls, name="3D Slicer", app_id="displayxr-slicer")
    host.dxrh_start_in_viewport(hwnd, x, y, w, h)

The functions are documented in displayxr_host.h and displayxr_host_gl.h.
"""

import ctypes
import os
from ctypes import POINTER, c_char_p, c_float, c_int, c_int64, c_uint32, c_uint64, c_void_p, c_wchar_p

HOST_DLL = "displayxr_host.dll"
GL_DLL = "displayxr_host_gl.dll"


RIG_BUDGET = 0   # dxrh_rig
RIG_DISPLAY = 1
# dxrh_report_present kinds: what the reported present time is.
PRESENT_VSYNC, PRESENT_SWAP, PRESENT_DRAW = 1, 2, 3


class Pose(ctypes.Structure):
    _fields_ = [(n, c_float) for n in ("px", "py", "pz", "qx", "qy", "qz", "qw")]


class Camera(ctypes.Structure):
    _fields_ = [("pose", Pose), ("vertical_fov", c_float), ("glass_distance", c_float),
                ("near_z", c_float), ("far_z", c_float)]


class Eye(ctypes.Structure):
    _fields_ = [("pose", Pose)] + [(n, c_float) for n in ("angle_left", "angle_right", "angle_up", "angle_down")]


class DepthInfo(ctypes.Structure):
    _fields_ = [(n, c_float) for n in ("strength", "glass", "front_pct", "behind_pct", "ipd_factor")]


class App(ctypes.Structure):
    _fields_ = [("struct_size", c_uint32), ("name", c_char_p), ("id", c_char_p), ("log_name", c_char_p),
                ("window_class", c_char_p), ("window_title", c_char_p)]


class Input(ctypes.Structure):
    _fields_ = [("type", c_int), ("button", c_int), ("modifiers", c_int), ("x", c_float), ("y", c_float),
                ("wheel", c_int), ("key", c_int)]


class Gamepad(ctypes.Structure):
    _fields_ = [(n, c_float) for n in ("lx", "ly", "rx", "ry", "lt", "rt")] + [("buttons", ctypes.c_uint)]


# name: (result, arguments)
HOST_API = {
    "dxrh_version": (c_char_p, []),
    "dxrh_set_app": (c_int, [POINTER(App)]),
    "dxrh_start": (c_int, []),
    "dxrh_stop": (None, []),
    "dxrh_start_in_viewport": (c_int, [c_void_p] + [c_int] * 4),
    "dxrh_set_target": (None, [c_void_p] + [c_int] * 4),
    "dxrh_get_target": (c_int, [POINTER(c_void_p)] + [POINTER(c_int)] * 4),
    "dxrh_texture_info": (c_int, [POINTER(c_void_p), POINTER(c_int), POINTER(c_int), POINTER(c_uint64)]),
    "dxrh_toggle_fullscreen": (None, []),
    "dxrh_is_running": (c_int, []),
    "dxrh_status": (c_int, [c_char_p, c_int]),
    "dxrh_set_camera": (None, [POINTER(Camera)]),
    "dxrh_set_content_depth": (None, [c_float, c_float]),
    "dxrh_set_depth": (None, [c_float, c_int]),
    "dxrh_set_rig": (c_int, [c_int]),
    "dxrh_depth_limits": (c_int, [POINTER(c_float)] * 2),
    "dxrh_get_depth": (None, [POINTER(DepthInfo)]),
    "dxrh_get_eyes": (c_int, [POINTER(Eye * 2), POINTER(c_uint32)]),
    "dxrh_render_size": (c_int, [POINTER(c_int)] * 2),
    "dxrh_now_ns": (c_int64, []),
    "dxrh_woven_time": (c_int64, []),
    "dxrh_report_present": (c_int, [c_int64, c_int64, c_int]),
    "dxrh_window_size": (c_int, [POINTER(c_int)] * 2),
    "dxrh_submit_rgba8": (c_int, [c_void_p, c_void_p, c_int, c_int, c_int, c_uint32]),
    "dxrh_submit_files": (c_int, [c_wchar_p, c_wchar_p, c_uint32]),
    "dxrh_poll_input": (c_int, [POINTER(Input), c_int]),
    "dxrh_get_gamepad": (c_int, [POINTER(Gamepad)]),
}
GL_API = {
    "dxrh_gl_present": (c_int, []),
    "dxrh_gl_release": (None, []),
    "dxrh_gl_drawn": (c_int, []),
    "dxrh_gl_report_present": (c_int, [c_int64, c_int]),
    "dxrh_gl_info": (c_int, [c_char_p, c_int]),
}

_dll_dirs = []  # keeps the search paths alive


def _bind(dll, api):
    for name, (result, args) in api.items():
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
    return dll


def available(folder):
    """True if both DLLs are in `folder`."""
    return all(os.path.exists(os.path.join(folder, n)) for n in (HOST_DLL, GL_DLL))


def set_app(host, name, app_id, log_name=None, window_class=None, window_title=None):
    """Names the host app (before the first start). Raises ValueError if refused."""
    args = [None if s is None else s.encode("utf-8") for s in (name, app_id, log_name, window_class, window_title)]
    if host.dxrh_set_app(ctypes.byref(App(ctypes.sizeof(App), *args))) != 0:
        raise ValueError("dxrh_set_app refused the app identity (or 3D is running)")


def load(folder, name=None, app_id=None, **identity):
    """Loads both DLLs from `folder`; returns (host, gl)."""
    folder = os.path.abspath(folder)
    _dll_dirs.append(os.add_dll_directory(folder))
    host = _bind(ctypes.CDLL(os.path.join(folder, HOST_DLL)), HOST_API)
    gl = _bind(ctypes.CDLL(os.path.join(folder, GL_DLL)), GL_API)
    if name is not None:
        set_app(host, name, app_id, **identity)
    return host, gl


def status(host):
    buf = ctypes.create_string_buffer(512)
    host.dxrh_status(buf, len(buf))
    return buf.value.decode("utf-8", "replace")


def gl_info(gl):
    buf = ctypes.create_string_buffer(512)
    gl.dxrh_gl_info(buf, len(buf))
    return buf.value.decode("utf-8", "replace")
