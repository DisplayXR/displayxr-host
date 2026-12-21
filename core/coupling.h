// Copyright 2026, The DisplayXR Project
// SPDX-License-Identifier: Apache-2.0
//
// Everything the host core depends on that is NOT a published contract of
// DisplayXR or the host app. Each entry is "not a contract": it can change
// under us with an app or runtime update, so keep them here and nowhere else.
#pragma once

namespace dxr_host::coupling {

// DisplayXR: picks the runtime manifest for this process only (Khronos
// loader; ignored in elevated processes). Never touch ActiveRuntime.
inline constexpr const char *kRuntimeJsonEnv = "XR_RUNTIME_JSON";

// DisplayXR shared depth slider (runtime #2350 convention, tools/
// DisplayXR-DepthSlider.ps1): window properties on our 3D window. Relative
// pair: strength*1000 | focus_mm << 16, strength relative to our nominal
// (1.0 = comfort budget filled). Not a contract.
inline constexpr const wchar_t *kHostedDepthRelProp = L"DXR_HostedDepthRel";
inline constexpr const wchar_t *kHostedDepthRelNowProp = L"DXR_HostedDepthRelNow";

// DisplayXR: nominal viewer distance used when the runtime reports none (m).
inline constexpr float kFallbackViewerDistanceM = 0.6f;

// DisplayXR: panel width used when the runtime reports none (m).
inline constexpr double kFallbackDisplayWidthM = 0.344;

// DisplayXR: comfort budget, as a fraction of panel width in front of and
// behind the glass (calibrated with the user on the Leia panel, 2026-10-23).
// XR_DXR_display_info does not publish a budget yet (requested as
// layout.comfort {front_frac, behind_frac}); swap these for it when it does.
inline constexpr double kComfortFront = 0.0014;
inline constexpr double kComfortBehind = 0.0042;

// Comfort zone of the display rig, in diopters from the glass (the web SDK's
// comfortZone(); about 21 mm of screen parallax in front at 0.6 m). Reported,
// never enforced.
inline constexpr double kZoneFrontD = 0.55;
inline constexpr double kZoneBehindD = 0.65;

// Natural eye separation the runtime's ipdFactor scales (m).
inline constexpr double kNaturalIpdM = 0.063;

} // namespace dxr_host::coupling
