"""Common edge treatment in assembly coordinates, before print rotation."""
from build123d import Axis, Box, Solid, Wire, Pos, Rot, fillet


def finish_link(part, top):
    # The D-crown tips already slope 45 degrees. Continue that slope while
    # beveling the rest of the outline. A symmetric OCCT chamfer on a sloped
    # face would give the wrong angle and can fail on the short shoulders.
    bed = part.faces().sort_by(Axis.Z)[-1]
    outline = bed.outer_wire()
    points = [tuple(v)[:2] for v in outline.vertices()]
    # Walk the wire by adjacency (OCCT vertex enumeration is unordered).
    adjacent = {p: [] for p in points}
    for edge in outline.edges():
        a, b = [tuple(v)[:2] for v in edge.vertices()]
        adjacent[a].append(b)
        adjacent[b].append(a)
    path = points[:1]
    while len(path) < len(points):
        path.append(next(q for q in adjacent[path[-1]] if q not in path))
    if sum(x*v-y*u for (x,y),(u,v) in zip(path, path[1:]+path[:1])) < 0:
        path.reverse()

    def section(depth):
        corners = []
        for i, (x, y) in enumerate(path):
            a, b = path[i-1]
            c, d = path[(i+1) % len(path)]
            inset = 0.40 - depth
            dx = -depth if abs(x) > 9 else inset
            corners.append((x + (dx if d < b else -dx),
                            y + (inset if c > a else -inset), top-depth))
        return Wire.make_polygon(corners)

    cap = Solid.make_loft([section(0), section(0.40)], ruled=True)
    slab = Pos(0, 0, top-0.20) * Box(30, 55, 0.40)
    part = part - (slab - cap)

    # The HD centre rib is only 0.20 from the window. Relieve its tip
    # to the mouth width so no thin lip remains above the lead-in.
    for y in (-9.4, 9.4):
        def window(z, extra):
            return Wire.make_polygon([(sx*(2.6+extra), y+sy*(4+extra), z)
                                      for sx, sy in [(-1,-1),(1,-1),(1,1),(-1,1)]])
        part -= Solid.make_loft([window(-0.4, 0.35), window(-0.05, 0)], ruled=True)
        if top > 3:
            part -= Pos(0, y, -2.4) * Box(5.9, 8.7, 4)

    # Only the free ends of the slat and the exposed rib crests.
    def near(a, b):
        return abs(a-b) < 1e-5

    vertical = [e for e in part.edges().filter_by(Axis.Z)
                if near(e.center().X, 6.8) and near(abs(e.center().Y), 24)]
    assert len(vertical) == 2
    part = fillet(vertical, 0.60)
    crest = -3.4 if top > 3 else -2.6
    edges = [e for e in part.edges().filter_by(Axis.X)
             if near(e.center().Z, crest) and e.length > 6]
    assert len(edges) >= 4
    part = fillet(edges, 0.65)
    assert part.is_valid and len(part.solids()) == 1
    return part.moved(Rot(180, 0, 90))
