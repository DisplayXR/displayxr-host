// Copyright 2026, The DisplayXR Project
// SPDX-License-Identifier: Apache-2.0
//
// The host app's identity, set with dxrh_set_app() before the first start.
// Only written while no session thread runs, so that thread reads it unlocked.
#pragma once

#include <string>

namespace dxr_host {

struct AppIdentity
{
	std::string name = "DisplayXR host app";
	std::string id = "displayxr-host";
	std::string logName = "displayxr-host.log";
	std::wstring windowClass = L"DisplayXR_Host_3D";
	std::wstring windowTitle = L"DisplayXR 3D";
};

AppIdentity &app();

} // namespace dxr_host
