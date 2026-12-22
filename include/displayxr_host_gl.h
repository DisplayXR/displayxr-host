// Copyright 2026, The DisplayXR Project
// SPDX-License-Identifier: Apache-2.0
//
// C API of displayxr_host_gl.dll: draws the woven frame of a texture-mode
// session (dxrh_start_in_viewport) into the host app's OpenGL viewport.
// Every call needs the app's GL context current.
#pragma once

#ifdef DXRH_GL_BUILD
#define DXRH_GL_API __declspec(dllexport)
#else
#define DXRH_GL_API __declspec(dllimport)
#endif

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// Draws the woven frame over the current viewport of the bound draw
// framebuffer. Call it last, after everything else in the viewport is drawn.
// Returns 1 when drawn, 0 when 3D isn't in texture mode, negative when skipped
// (dxrh_gl_info has the reason). The viewport must have the size last given to
// dxrh_set_target, and the framebuffer must not be multisampled.
DXRH_GL_API int dxrh_gl_present(void);
// Releases the GL objects (after dxrh_stop).
DXRH_GL_API void dxrh_gl_release(void);
// Frames drawn so far.
DXRH_GL_API int dxrh_gl_drawn(void);
// Tells the runtime when the frame last drawn by dxrh_gl_present reached the screen
// (see dxrh_report_present). Call it once the frame is shown: after the swap, or, if
// the app cannot see the swap, after the render that drew it. present_ns 0 = now.
// Each woven frame is reported once. Returns 1 if a report was made.
DXRH_GL_API int dxrh_gl_report_present(int64_t present_ns, int kind);
// Why a frame wasn't drawn, or the first frames' state. Returns the length.
DXRH_GL_API int dxrh_gl_info(char *buf, int size);

#ifdef __cplusplus
}
#endif
