// Copyright 2026, The DisplayXR Project
// SPDX-License-Identifier: Apache-2.0
//
// What the API promises without a runtime or a display: identity checks, and a
// start that fails with a reason instead of crashing.

#include "displayxr_host.h"
#include "displayxr_host_gl.h"

#include <windows.h>

#include <cstdio>
#include <cstring>
#include <string>

static int g_failed = 0;

static void check(bool ok, const char *what)
{
	std::printf("%s  %s\n", ok ? "ok  " : "FAIL", what);
	g_failed += ok ? 0 : 1;
}

static std::string status()
{
	char buf[512] = "";
	dxrh_status(buf, sizeof(buf));
	return buf;
}

int main()
{
	// No runtime may be found, whatever this machine has installed.
	SetEnvironmentVariableA("XR_RUNTIME_JSON", "Z:\\no\\such\\runtime.json");
	char temp[MAX_PATH] = "";
	GetTempPathA(MAX_PATH, temp);
	SetEnvironmentVariableA("LOCALAPPDATA", temp);

	check(std::strcmp(dxrh_version(), DXRH_VERSION) == 0, "DLL and header versions agree");

	dxrh_app a{};
	a.struct_size = sizeof(a);
	check(dxrh_set_app(nullptr) != 0, "null app refused");
	check(dxrh_set_app(&a) != 0, "app without a name refused");
	a.name = "Test App";
	a.id = "displayxr-host-test";
	a.log_name = "..\\escape.log";
	check(dxrh_set_app(&a) != 0, "log name with a path refused");
	a.log_name = nullptr;
	a.struct_size = 4;
	check(dxrh_set_app(&a) != 0, "short struct refused");
	a.struct_size = sizeof(a);
	check(dxrh_set_app(&a) == 0, "valid app accepted");

	const std::string log = std::string(temp) + "DisplayXR\\displayxr-host-test.log";
	DeleteFileA(log.c_str());
	check(dxrh_start_in_viewport(nullptr, 0, 0, 100, 100) != 0, "start without a window refused");
	check(dxrh_start_in_viewport(GetDesktopWindow(), 0, 0, 640, 480) != 0, "start without a runtime fails");
	check(!status().empty() && status() != "3D starting", "and says why");
	std::printf("      status: %s\n", status().c_str());
	check(GetFileAttributesA(log.c_str()) != INVALID_FILE_ATTRIBUTES, "log is named after the app id");
	check(dxrh_is_running() == 0, "not running after a failed start");

	a.log_name = "renamed.log";
	const std::string log2 = std::string(temp) + "DisplayXR\\renamed.log";
	DeleteFileA(log2.c_str());
	check(dxrh_set_app(&a) == 0, "identity can change while stopped");
	dxrh_start_in_viewport(GetDesktopWindow(), 0, 0, 640, 480);
	check(GetFileAttributesA(log2.c_str()) != INVALID_FILE_ATTRIBUTES, "and the log follows it");

	dxrh_eye eyes[2];
	uint32_t serial = 0;
	check(dxrh_get_eyes(eyes, &serial) == 0, "no eyes without a session");
	check(dxrh_texture_info(nullptr, nullptr, nullptr, nullptr) == 0, "no texture without a session");
	check(dxrh_gl_present() == 0, "GL presenter idle without a session");
	float front = 0, behind = 0;
	check(dxrh_depth_limits(&front, &behind) == 0, "no depth limits without a session");
	check(dxrh_set_rig(DXRH_RIG_DISPLAY) == 0 && dxrh_set_rig(DXRH_RIG_BUDGET) == 0, "rigs can be chosen");
	check(dxrh_set_rig(7) != 0, "unknown rig refused");
	dxrh_stop();
	dxrh_stop();
	check(dxrh_is_running() == 0, "stop is safe twice");

	std::printf(g_failed ? "%d FAILED\n" : "all passed\n", g_failed);
	return g_failed ? 1 : 0;
}
