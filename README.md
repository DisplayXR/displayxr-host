# DisplayXR Host Library

Shows 3D inside a desktop app's own viewport on a glasses-free 3D display. The
app draws two eye images with its own renderer. This library does the rest: the
OpenXR session, the viewer tracking, the stereo rig, and the woven image that
the app draws back into its viewport. Nothing covers the app's window.

**Status: 0.1, in development.** No release yet, and the API can still change.

Windows x64. Needs the [DisplayXR runtime](https://github.com/DisplayXR/displayxr-runtime) 2.55 or later.

## What is in it

| File | What it does |
|---|---|
| `displayxr_host.dll` | The session and the C API, [`displayxr_host.h`](include/displayxr_host.h) |
| `displayxr_host_gl.dll` | Draws the woven image in an OpenGL app, [`displayxr_host_gl.h`](include/displayxr_host_gl.h) |
| `displayxr_host.py` | Python binding (standard library only) |
| `displayxr_vtk.py` | For VTK apps: where the glass goes in what is on screen, eyes drawn at the size the runtime wants, volumes skipped under the woven image (needs VTK and NumPy) |
| `displayxr_placement.py` | Measures on the screen where the view really is, and corrects the origin given to the weave. A UI toolkit can report it a pixel or two off when the display scaling is not a whole number (needs NumPy) |
| `openxr_loader.dll` | The Khronos OpenXR loader; keep it next to `displayxr_host.dll` |

## How an adapter uses it

1. `dxrh_set_app`: say which app this is, once.
2. `dxrh_start_in_viewport`: give the top-level window and the viewport's rect in
   device pixels of that window's client area.
3. Each time the app redraws:
   - `dxrh_set_target` if the viewport moved or changed size.
   - `dxrh_set_camera` with the app's camera, and the depth range in view.
   - `dxrh_get_eyes`. If the serial is new, render both eyes with those poses and
     angles, then `dxrh_submit_rgba8` with **the same serial**.
   - Draw the woven image last: `dxrh_gl_present` in OpenGL, or open the shared
     texture from `dxrh_texture_info` in Direct3D 11. Draw it 1:1, never scaled,
     with sRGB conversion off.
4. `dxrh_stop`.

When the user turns the subject (a volume, a model), call
`dxrh_set_rig(DXRH_RIG_DISPLAY)`: the viewport is then a window into the scene
with natural depth. In a VTK app, `displayxr_vtk.py` finds the glass distance for it.

The app keeps its own navigation. The input calls only cover window mode, where
the library opens a 3D window of its own.

## Build

```
cmake -S . -B build -A x64
cmake --build build --config Release
ctest --test-dir build -C Release
cmake --install build --config Release --prefix dist
```

## Who uses it

The core comes from the [3D Slicer](https://github.com/DisplayXR/displayxr-slicer) and
[ParaView](https://github.com/DisplayXR/displayxr-paraview) adapters, which still carry their own
copy and move to this library first. The requirements come from
[discussion #2442](https://github.com/DisplayXR/displayxr-runtime/discussions/2442).

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
