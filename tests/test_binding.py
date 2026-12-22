# Copyright 2026, The DisplayXR Project
# SPDX-License-Identifier: Apache-2.0
"""The Python binding covers the C headers exactly and loads the built DLLs."""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python"))
import displayxr_host as dxrh  # noqa: E402


def declared(header, macro):
    """{name: argument count} of every exported function in a header."""
    text = open(os.path.join(ROOT, "include", header), encoding="utf-8").read()
    text = re.sub(r"//[^\n]*", "", text)
    out = {}
    for name, args in re.findall(macro + r"\s[^;(]*?(\w+)\(([^)]*)\);", text):
        out[name] = 0 if args.strip() == "void" else args.count(",") + 1
    return out


for header, macro, api in (("displayxr_host.h", "DXRH_API", dxrh.HOST_API),
                           ("displayxr_host_gl.h", "DXRH_GL_API", dxrh.GL_API)):
    want, have = declared(header, macro), {n: len(a) for n, (_, a) in api.items()}
    assert want and want == have, (header, {k: (want.get(k), have.get(k)) for k in want.keys() ^ have.keys()
                                            or {k for k in want if want[k] != have[k]}})
print("binding matches the headers")

if len(sys.argv) > 1:
    host, gl = dxrh.load(sys.argv[1], name="Binding test", app_id="displayxr-host-binding-test")
    version = re.search(r'DXRH_VERSION "([^"]+)"',
                        open(os.path.join(ROOT, "include", "displayxr_host.h"), encoding="utf-8").read()).group(1)
    assert host.dxrh_version().decode() == version
    assert host.dxrh_is_running() == 0 and gl.dxrh_gl_drawn() == 0
    # Present report: a clock that runs, and nothing taken while 3D is off.
    t = host.dxrh_now_ns()
    assert t > 0 and host.dxrh_now_ns() >= t and host.dxrh_woven_time() == 0
    assert host.dxrh_report_present(t, 0, dxrh.PRESENT_SWAP) == 0 and gl.dxrh_gl_report_present(0, dxrh.PRESENT_DRAW) == 0
    assert dxrh.status(host) == "3D off"
    try:
        dxrh.set_app(host, "", "x")
    except ValueError:
        pass
    else:
        raise AssertionError("empty name accepted")
    print("DLLs load, version", version)
