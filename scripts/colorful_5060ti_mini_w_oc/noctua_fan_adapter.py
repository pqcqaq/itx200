# -*- coding: utf-8 -*-
"""Load Noctua official NF-A9x14 impeller from public CAD STEP and uniformly scale it into the GPU fan well."""

import math
from pathlib import Path

import FreeCAD as App
import Part
import Import

V = App.Vector

ROOT = Path(__file__).resolve().parents[2]
STEP_CANDIDATES = [
    ROOT / "build" / "noctua_nf_a9x14_public_cad" / "NF-A9x14_Public-CAD.stp",
    ROOT / "references" / "noctua" / "NF-A9x14_Public-CAD.stp",
]


def load_scaled_noctua_impeller(fc_x, fc_y, scale_k=1.05, bottom_z=28.4):
    step_path = next((p for p in STEP_CANDIDATES if p.exists()), None)
    if step_path is None:
        raise RuntimeError("Noctua NF-A9x14 official STEP not found in build/noctua_nf_a9x14_public_cad")

    tmp_name = "TmpNoctuaNFA9Extract"
    if tmp_name in App.listDocuments():
        App.closeDocument(tmp_name)
    doc = App.newDocument(tmp_name)
    try:
        Import.insert(str(step_path), doc.Name)
        doc.recompute()
        s = None
        for o in doc.Objects:
            lab = (o.Label or "").lower()
            if o.TypeId == "Part::Feature" and "impeller" in lab and "frame" not in lab:
                if o.TypeId == "Part::Feature" and not o.Shape.isNull() and len(o.Shape.Solids) >= 1:
                    s = o.Shape.copy()
                    break
        if s is None or not s.isValid():
            raise RuntimeError("Valid NF-A9x14 native impeller solid not found in official STEP")
    finally:
        App.closeDocument(tmp_name)

    best_cyl = None
    for f in s.Faces:
        surf = f.Surface
        if isinstance(surf, Part.Cylinder) and abs(abs(surf.Axis.z) - 1.0) < 1e-3 and surf.Radius > 8.0:
            if best_cyl is None or f.Area > best_cyl[0]:
                best_cyl = (f.Area, surf.Radius, surf.Center.x, surf.Center.y)
    _, r_hub_src, cx, cy = best_cyl
    z_planes_src = [
        f.Surface.Position.z
        for f in s.Faces
        if isinstance(f.Surface, Part.Plane) and abs(abs(f.Surface.Axis.z) - 1.0) < 1e-4 and f.Area > 300.0
    ]
    z_top_src = max(z_planes_src)
    z_min_src = min(z_planes_src)

    scaled = s.copy()
    scaled.scale(scale_k, App.Vector(cx, cy, z_top_src))
    if not scaled.isValid():
        raise RuntimeError("Uniform scale failed on native Noctua impeller")

    hub_top_target = bottom_z + (z_top_src - z_min_src) * scale_k
    scaled.translate(App.Vector(fc_x - cx, fc_y - cy, hub_top_target - z_top_src))
    if not scaled.isValid() or len(scaled.Solids) != 1:
        raise RuntimeError("Translated Noctua impeller invalid or not single solid")

    solid = scaled.Solids[0]
    z_planes_post = [
        f.Surface.Position.z
        for f in solid.Faces
        if isinstance(f.Surface, Part.Plane) and abs(abs(f.Surface.Axis.z) - 1.0) < 1e-4 and f.Area > 300.0
    ]
    hub_top_actual = max(z_planes_post)
    bottom_actual = min(z_planes_post)
    pts, _ = solid.tessellate(0.03)
    tip_r_actual = max(((p.x - fc_x) ** 2 + (p.y - fc_y) ** 2) ** 0.5 for p in pts)

    info = {
        "source_step": "NF-A9x14_Public-CAD.stp (native uncut impeller Solid, isotropic scale)",
        "scale_uniform": scale_k,
        "tip_radius_mm": round(tip_r_actual, 4),
        "hub_radius_mm": round(r_hub_src * scale_k, 4),
        "hub_top_z_mm": float(hub_top_actual),
        "bottom_z_mm": float(bottom_actual),
        "volume_mm3": round(solid.Volume, 3),
    }
    return solid, info


def trim_fan_stator_to_pocket(doc):
    st = doc.getObject("Fan_StatorFrameAndStruts")
    if st is None or st.Shape.isNull():
        return 0
    sb = st.Shape.BoundBox
    tools = []
    for o in doc.Objects:
        if o.TypeId != "Part::Feature" or o.Shape.isNull() or o.Name.startswith("Fan_"):
            continue
        if not (o.Name.startswith("Cage_") or o.Name.startswith("Cool_")):
            continue
        bb = o.Shape.BoundBox
        if bb.XMax < sb.XMin or bb.XMin > sb.XMax or bb.YMax < sb.YMin or bb.YMin > sb.YMax or bb.ZMax < sb.ZMin or bb.ZMin > sb.ZMax:
            continue
        tools.append(o.Shape)
    if not tools:
        return 0
    new_shape = st.Shape
    for sh in tools:
        new_shape = new_shape.cut(sh)
    new_shape = new_shape.removeSplitter()
    removed = st.Shape.Volume - new_shape.Volume
    if not new_shape.isValid() or len(new_shape.Solids) != 1:
        raise RuntimeError("Stator pocket trim produced invalid or non-single solid: nsol=%d" % len(new_shape.Solids))
    st.Shape = new_shape
    return removed


def build_thin_ring_rotor_and_stator(fcx, fcy):
    import Import
    step_path = Path(r"D:\Develop\Projects\computer cases\ITX200_AORUS_PROJECT\references\noctua\Noctua_NF-A8_PWM_official.step")
    tmp_name = "TmpNFA8ThinRingBuild"
    if tmp_name in App.listDocuments():
        App.closeDocument(tmp_name)
    doc = App.newDocument(tmp_name)
    try:
        Import.insert(str(step_path), doc.Name)
        doc.recompute()
        o_shell = [o for o in doc.Objects if o.TypeId == "Part::Feature" and "impeller" in (o.Label or "").lower() and len(o.Shape.Solids) == 0 and len(o.Shape.Shells) >= 1][0]
        ws = o_shell.Shape.copy()
    finally:
        App.closeDocument(tmp_name)
    ws.sewShape(1e-4)
    imp = Part.Solid(ws)
    r_cut_src = 16.5
    blades = [s for s in imp.cut(Part.makeCylinder(r_cut_src, 40, V(0, 0, -20))).Solids if s.Volume > 100]
    assert len(blades) == 7

    b_canon = blades[0].copy()
    if_inner = max([f for f in b_canon.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - r_cut_src) < 0.5], key=lambda f: f.Area)
    ang0 = math.atan2(if_inner.CenterOfMass.y, if_inner.CenterOfMass.x)
    b_canon.rotate(V(0, 0, 0), V(0, 0, 1), -math.degrees(ang0))
    if_c = [f for f in b_canon.Faces if isinstance(f.Surface, Part.Cylinder) and abs(f.Surface.Radius - r_cut_src) < 0.5][0]
    u_c = if_c.CenterOfMass.x
    pts_c, _ = b_canon.tessellate(0.03)
    z_min_s, z_max_s = min(p.z for p in pts_c), max(p.z for p in pts_c)
    u_max_c = max(p.x for p in pts_c)

    bottom_z, hub_top_z, R_hub = 28.5, 38.8, 14.8
    r_root_target = 12.8
    R_ring_in, R_ring_out = 45.5, 46.95
    blade_z_bot_target, blade_z_top_target = 28.6, 38.0
    R_tip_target = 46.3
    k_z = (blade_z_top_target - blade_z_bot_target) / (z_max_s - z_min_s)
    z_trans = blade_z_bot_target - k_z * z_min_s

    def build_proto(kr):
        m = App.Matrix()
        m.A11 = kr; m.A14 = r_root_target - kr * u_c
        m.A22 = 1.0
        m.A33 = k_z; m.A34 = z_trans
        m.A44 = 1.0
        tb = b_canon.transformGeometry(m)
        sh = Part.Shell(tb.Faces); sh.sewShape(1e-3)
        so = Part.Solid(sh)
        if not so.isValid():
            so.fix(0.02, 0.001, 0.2)
        return so

    kr = (R_tip_target - r_root_target) / 25.0
    for _ in range(5):
        so = build_proto(kr)
        pp, _ = so.tessellate(0.03)
        rmax_p = max(math.hypot(p.x, p.y) for p in pp)
        if abs(rmax_p - R_tip_target) < 0.08:
            break
        slope = (rmax_p - r_root_target) / kr
        kr = (R_tip_target - r_root_target) / slope

    proto = build_proto(kr).Solids[0]
    hub_cyl = Part.makeCylinder(R_hub, hub_top_z - bottom_z, V(0, 0, bottom_z))
    ring_band = Part.makeCylinder(R_ring_out, 37.8 - 29.0, V(0, 0, 29.0)).cut(Part.makeCylinder(R_ring_in, 37.8 - 29.0, V(0, 0, 29.0)))
    rotor = hub_cyl
    for k in range(7):
        bk = proto.copy(); bk.rotate(V(0, 0, 0), V(0, 0, 1), k * 360.0 / 7.0)
        rotor = rotor.fuse(bk)
    rotor = rotor.fuse(ring_band).removeSplitter()
    rotor.translate(V(fcx, fcy, 0))

    fr_out, fr_in, fr_z0, fr_z1 = 54.75, 48.4, 34.0, 39.1
    frame_ring = Part.makeCylinder(fr_out, fr_z1 - fr_z0, V(fcx, fcy, fr_z0)).cut(Part.makeCylinder(fr_in, fr_z1 - fr_z0, V(fcx, fcy, fr_z0)))
    housing_wall = Part.makeCylinder(49.6, 35.0 - 28.0, V(fcx, fcy, 28.0)).cut(Part.makeCylinder(48.4, 35.0 - 28.0, V(fcx, fcy, 28.0)))
    rear_disc = Part.makeCylinder(11.0, 1.3, V(fcx, fcy, 26.7)).cut(Part.makeCylinder(3.0, 1.3, V(fcx, fcy, 26.7)))
    stator = frame_ring.fuse(housing_wall).fuse(rear_disc)
    for k in range(4):
        st = Part.makeBox(40.0, 3.2, 1.3, V(10.0, -1.6, 26.7))
        st.rotate(V(0, 0, 0), V(0, 0, 1), 20 + 90 * k)
        st.translate(V(fcx, fcy, 0))
        stator = stator.fuse(st)
    stator = stator.removeSplitter()

    hub_top_exact = max(f.Surface.Position.z for f in rotor.Faces if isinstance(f.Surface, Part.Plane) and abs(abs(f.Surface.Axis.z) - 1) < 1e-4 and f.Area > 500)
    info = {"scale_kr_blade_radial": kr, "kz": k_z, "hub_r": R_hub, "ring_r_in": R_ring_in, "ring_r_out": R_ring_out, "hub_top_z": hub_top_exact}
    return rotor, stator, hub_top_exact, info
