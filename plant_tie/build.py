"""Ratcheting plant tie-down: pot-rim clip + toothed strap. Units: mm.
Own geometry, built to the dimensions published for the reference product
(4 mm click, 18 mm hook, 10/20/30 cm straps, rims 2-13 mm).
Clip profile frame: x = along strap toward the tail, y = normal to strap, teeth up."""
import pickle
from pathlib import Path
import numpy as np, trimesh
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import set_precision

OUT = Path(__file__).parent
P = dict(pitch=4.0, strap_w=5.0, core=2.0, tooth=1.2, side_clear=0.3, floor_gap=0.3,
         top_gap=0.4, wall=2.0, hook_id=18.0, hook_ring=4.5, stem_max=12.0,
         strap_lengths=dict(S=100, XMAKER=160, M=200, L=300))
CLIP_W = P["strap_w"] + 2*P["side_clear"] + 2*P["wall"]
CH_TOP = P["core"] + P["tooth"] + P["top_gap"]

def extrude(poly, h):
    """Snap away near-duplicate points, then extrude to a closed mesh."""
    m = trimesh.creation.extrude_polygon(set_precision(poly.simplify(.005), .001), h)
    assert m.is_volume
    return m

def rnd(p, r):  # round convex, then concave corners
    return p.buffer(-r).buffer(2*r).buffer(-r)

def clip_profile():
    body = Polygon([(0,-2.5),(0,8.2),(1.5,9.2),(8,9.2),(8,5.6),(29,5.6),(29,-.3),(35.5,-.3),
                    (35.5,-2),(28,-15),(15,-18.5),(12,-17.2),(8,-12.5),
                    (14,-13.3),(19.5,-11.5),(22.5,-6.5),(21,-2.5)])
    # round only the lower hook region so the ratchet faces stay sharp
    low = rnd(body, .8).intersection(box(9,-30,60,-.8)).union(body.intersection(box(-9,-.8,60,30)))
    tip = body.intersection(box(7,-18,12,-11))       # keep the rim tip pointed
    body = unary_union([low, body.intersection(box(-1,-2.5,20,30)), tip])
    arm = Polygon([(4,7.4),(29.4,7.4),(29.4,3.4),(31.9,2.1),(32.2,2.1),(32.2,3.8),
                   (40,6.8),(40,8.4),(34,9.8),(29,9.2),(4,9.2)])
    fillet = Polygon([(7.9,5.5),(9.2,5.5),(8.3,6.5),(9.2,7.5),(7.9,7.5)])
    return unary_union([body, arm, fillet]).buffer(0)

def clip():
    prof = clip_profile()
    assert prof.geom_type == "Polygon", prof.geom_type
    m = extrude(prof, CLIP_W)
    ch = trimesh.creation.box(bounds=[[-1,-P["floor_gap"],P["wall"]],[29.2,CH_TOP,CLIP_W-P["wall"]]])
    return trimesh.boolean.difference([m, ch], engine="manifold")

def strap_side(L):
    """Side view: x from neck (0) to tail (L), y up."""
    c, h, p = P["core"], P["tooth"], P["pitch"]
    pts = [(-3,0),(L-1,0),(L,.8),(L,1.2),(L-10,c)]
    xs = np.arange(6, L-10-p, p)
    for x in xs[::-1]:
        pts += [(x+3.6,c),(x+.4,c+h),(x,c+h),(x,c)]
    pts += [(-3,c)]
    return Polygon(pts)

def strap(L):
    m = extrude(strap_side(L), P["strap_w"])
    m.apply_transform(np.array([[1,0,0,0],[0,0,-1,P["strap_w"]/2],[0,1,0,0],[0,0,0,1.]]))
    # taper the tail in plan so it starts easily
    w = P["strap_w"]/2
    plan = Polygon([(-4,-w),(L-10,-w),(L,-1.2),(L,1.2),(L-10,w),(-4,w)])
    cut = extrude(plan, 10); cut.apply_translation([0,0,-1])
    m = trimesh.boolean.intersection([m, cut], engine="manifold")
    r = (P["hook_id"]+P["hook_ring"])/2; cx = -(r+P["hook_ring"]/2)
    a = np.radians(np.linspace(124, 384, 160))
    arc = LineString(np.c_[cx+r*np.cos(a), r*np.sin(a)]).buffer(P["hook_ring"]/2, quad_segs=24)
    neck = Polygon([(-3,-6),(6,-w),(6,w),(-3,5)]).difference(Point(cx,0).buffer(P["hook_id"]/2, quad_segs=48))
    h = extrude(unary_union([arc, neck]).buffer(0), 4.0)
    # keep neck below tooth height so nothing blocks the first click
    return trimesh.boolean.union([m, h], engine="manifold")

def parts():
    return {"clip": clip(), **{f"strap_{k}": strap(v) for k, v in P["strap_lengths"].items()}}

if __name__ == "__main__":
    ps = parts(); data = {}
    for n, m in ps.items():
        m.apply_translation([0,0,-m.bounds[0][2]])
        assert m.is_watertight and m.body_count == 1, n
        out = m.copy()
        if n in ("strap_L", "strap_XMAKER"): out.apply_transform(trimesh.transformations.rotation_matrix(np.pi/4,[0,0,1]))
        out.export(OUT/f"{n}.stl")
        data[n] = dict(vertices=m.vertices.tolist(), faces=m.faces.tolist())
        print(n, "size", out.extents.round(1), "g(PETG)", round(m.volume*1.27e-3,1))
    with open(OUT/"plant_tie.pkl","wb") as f:   # builtin types only: loads without any library
        pickle.dump(dict(units="mm", params=P, parts=data), f, protocol=4)
