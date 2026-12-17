"""Intersect located TopoDS shapes directly, preserving nested STEP transforms."""

from functools import lru_cache
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from build123d import Compound


@lru_cache(maxsize=2048)
def _bounds(shape):
    box = Bnd_Box()
    BRepBndLib.Add_s(shape.wrapped, box, False)
    return box


def common_volume(a, b):
    # All check inputs are immutable snapshots. Only skip disjoint closed boxes.
    if _bounds(a).IsOut(_bounds(b)):
        return 0.0
    op = BRepAlgoAPI_Common(a.wrapped, b.wrapped)
    if not op.IsDone() or op.Shape().IsNull():
        raise RuntimeError("OCCT common failed")
    return sum(abs(s.volume) for s in Compound(op.Shape()).solids())
