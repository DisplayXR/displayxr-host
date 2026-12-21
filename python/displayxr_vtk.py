# Copyright 2026, The DisplayXR Project
# SPDX-License-Identifier: Apache-2.0
"""Helpers for VTK apps: where the glass goes with the display rig
(DXRH_RIG_DISPLAY), and drawing the eyes without wasted work.

Subject. The glass sits a third of the way into the subject's range of distances from the
camera, taken between the 5th and 95th percentile so a thin outlier doesn't
stretch it. Distances, not depths along the view: turning the camera in place
doesn't move the glass. The subject is a fixed sample of what is drawn: mesh
vertices, and voxels the volume rendering's opacity shows.

    subject = displayxr_vtk.Subject()
    fit = subject.fit(renderer, camera)     # each frame; the sample is cached
    if fit: glass, near, far = fit          # distances along the view, scene units

eye_viewport. The runtime wants each eye smaller than the view it is shown in (a
quarter of the pixels on a Leia panel), so draw it into a corner of the window:

    with displayxr_vtk.eye_viewport(render_window, width, height):
        render_window.Render()          # then read back width x height at (0, 0)

HiddenVolumes. The app still renders its own 2D image under the woven one, where
nobody sees it. This leaves the volumes out of it, the costly part. Meshes stay:
picking reads their depth.

Needs VTK and NumPy, which VTK apps ship.
"""

import contextlib

import numpy as np

SAMPLES = 4096        # per volume, and for all meshes together
VOXELS = 200000       # voxels looked at per volume to find the visible ones
GLASS_FRACTION = 1.0 / 3.0
MIN_OPACITY = 0.1     # a voxel is part of the subject above this opacity
SKIP = ("Widget", "Representation", "Annotation", "Axes", "Text", "ScalarBar", "Skybox")


def _matrix(prop):
    m = prop.GetMatrix()
    return np.array([[m.GetElement(r, c) for c in range(4)] for r in range(4)])


def _transform(m, points):
    return points @ m[:3, :3].T + m[:3, 3]


def _leaves(data):
    """The datasets in `data`, which may be composite."""
    if data is None:
        return
    if hasattr(data, "NewIterator"):
        it = data.NewIterator()
        it.InitTraversal()
        while not it.IsDoneWithTraversal():
            yield it.GetCurrentDataObject()
            it.GoToNextItem()
    else:
        yield data


def _mesh_arrays(prop):
    from vtkmodules.util.numpy_support import vtk_to_numpy
    out = []
    for d in _leaves(prop.GetMapper().GetInputDataObject(0, 0)):
        if hasattr(d, "GetPoints") and d.GetNumberOfPoints() > 0 and d.GetPoints() is not None:
            out.append((vtk_to_numpy(d.GetPoints().GetData()), prop))
    return out


def _cropping_box(mapper):
    """The mapper's cropping planes, if they keep only the inside of a box."""
    if hasattr(mapper, "GetCropping") and mapper.GetCropping() and mapper.GetCroppingRegionFlags() == 0x2000:
        return mapper.GetCroppingRegionPlanes()
    return None


def _volume_points(prop):
    """World positions of a sample of the voxels the volume rendering shows."""
    from vtkmodules.util.numpy_support import vtk_to_numpy
    mapper = prop.GetMapper()
    image = mapper.GetInputDataObject(0, 0)
    if image is None or not hasattr(image, "GetDimensions") or not hasattr(image, "GetSpacing"):
        return None
    scalars = image.GetPointData().GetScalars()
    if scalars is None:
        return None
    nx, ny, nz = image.GetDimensions()
    step = max(1, int(np.ceil((nx * ny * nz / VOXELS) ** (1 / 3))))
    values = vtk_to_numpy(scalars)
    if values.ndim > 1:
        values = values[:, -1]  # the component that carries the opacity
    if values.size != nx * ny * nz:
        return None
    values = values.reshape(nz, ny, nx)[::step, ::step, ::step]
    lo, hi = float(values.min()), float(values.max())
    opacity = prop.GetProperty().GetScalarOpacity()
    n = 1024
    table = np.zeros(n)
    for i in range(n):
        table[i] = opacity.GetValue(lo + (hi - lo) * i / (n - 1))
    index = np.zeros(values.shape, int) if hi <= lo else ((values - lo) * ((n - 1) / (hi - lo))).astype(int)
    seen = table[index] > MIN_OPACITY
    k, j, i = np.nonzero(seen)
    if k.size == 0:
        return None
    ext = image.GetExtent()
    ijk = np.stack([i * step + ext[0], j * step + ext[2], k * step + ext[4]], axis=1).astype(float)
    points = ijk * np.array(image.GetSpacing())
    if hasattr(image, "GetDirectionMatrix"):
        d = image.GetDirectionMatrix()
        points = points @ np.array([[d.GetElement(r, c) for c in range(3)] for r in range(3)]).T
    points += np.array(image.GetOrigin())
    box = _cropping_box(mapper)
    if box:
        inside = np.all((points >= np.array(box[0::2])) & (points <= np.array(box[1::2])), axis=1)
        points = points[inside]
    points = _transform(_matrix(prop), points)
    planes = mapper.GetClippingPlanes()
    for p in range(planes.GetNumberOfItems() if planes is not None else 0):
        plane = planes.GetItem(p)
        points = points[(points - np.array(plane.GetOrigin())) @ np.array(plane.GetNormal()) >= 0]
    return points[:: max(1, len(points) // SAMPLES)] if len(points) else None


def _is_subject(prop):
    if not prop.GetVisibility() or any(s in prop.GetClassName() for s in SKIP):
        return False
    return hasattr(prop, "GetMapper") and prop.GetMapper() is not None and hasattr(prop, "GetMatrix")


def _props(renderer):
    props = renderer.GetViewProps()
    return [p for p in (props.GetItemAsObject(i) for i in range(props.GetNumberOfItems())) if _is_subject(p)]


class Subject:
    def __init__(self):
        self.points = None
        self._key = None

    def _signature(self, props):
        key = []
        for p in props:
            data = p.GetMapper().GetInputDataObject(0, 0)
            # Not the prop's own MTime: HiddenVolumes changes it every frame.
            key.append((p.GetAddressAsString(""), _matrix(p).tobytes(), p.GetMapper().GetMTime(),
                        data.GetMTime() if data is not None else 0,
                        p.GetProperty().GetScalarOpacity().GetMTime() if p.IsA("vtkVolume") else 0))
        return key

    def sample(self, renderer):
        """World positions of the subject, or None. Taken again only when what is drawn changed."""
        props = _props(renderer)
        key = self._signature(props)
        if key == self._key:
            return self.points
        self._key = key
        parts, meshes = [], []
        for p in props:
            if p.IsA("vtkVolume"):
                v = _volume_points(p)
                if v is not None:
                    parts.append(v)
            else:
                meshes += _mesh_arrays(p)
        total = sum(len(a) for a, _ in meshes)
        step = max(1, total // SAMPLES)
        for array, prop in meshes:
            parts.append(_transform(_matrix(prop), np.asarray(array[::step], float)))
        self.points = np.concatenate(parts) if parts else None
        return self.points

    def fit(self, renderer, camera):
        """(glass, near, far) in scene units in front of the camera, or None when
        nothing that can be sampled is drawn. near and far are the 5th and 95th
        percentile along the view, so far can lie behind a camera inside the subject."""
        points = self.sample(renderer)
        if points is None or len(points) == 0:
            return None
        rel = points - np.array(camera.GetPosition())
        a, b = np.percentile(np.linalg.norm(rel, axis=1), (5, 95))
        glass = float(a + GLASS_FRACTION * (b - a))
        if glass <= 0:
            return None
        near, far = np.percentile(rel @ np.array(camera.GetDirectionOfProjection()), (5, 95))
        return glass, max(float(near), glass * 0.01), max(float(far), glass * 0.02)


@contextlib.contextmanager
def eye_viewport(window, width, height):
    """All of the window's renderers squeezed into its lower left width x height pixels."""
    full_w, full_h = window.GetActualSize()
    sx, sy = width / full_w, height / full_h
    renderers = window.GetRenderers()
    saved = [(r, r.GetViewport()) for r in (renderers.GetItemAsObject(i) for i in range(renderers.GetNumberOfItems()))]
    try:
        for r, v in saved:
            r.SetViewport(v[0] * sx, v[1] * sy, v[2] * sx, v[3] * sy)
        yield
    finally:
        for r, v in saved:
            r.SetViewport(*v)


class HiddenVolumes:
    """Leaves the volumes of `renderer` out of a render whenever `covered()` is true."""

    def __init__(self, renderer, covered):
        self.renderer, self.covered = renderer, covered
        self._hidden = []
        self._tags = [renderer.AddObserver("StartEvent", self._start), renderer.AddObserver("EndEvent", self._end)]

    def _start(self, *_):
        self._end()
        if self.covered():
            volumes = self.renderer.GetVolumes()
            self._hidden = [v for v in (volumes.GetItemAsObject(i) for i in range(volumes.GetNumberOfItems()))
                            if v.GetVisibility()]
            for v in self._hidden:
                v.VisibilityOff()

    def _end(self, *_):
        for v in self._hidden:
            v.VisibilityOn()
        self._hidden = []

    def release(self):
        self._end()
        for tag in self._tags:
            self.renderer.RemoveObserver(tag)
        self._tags = []
