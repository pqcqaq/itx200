# -*- coding: utf-8 -*-
"""Split CPU_Cooler_IS53XT.FCStd into two standalone components (heatsink body + fan).

Native feature boundary (verified from component labels and local Z extents):
- Fan (P000..P026, 27 features): fan frame, flanges, corner pads, fan screws, stator arms,
  motor can, rotor hub, 7 blades, hub cap/trim/emblem. Local z in [36.0, 53.0].
- Heatsink body (P027..P108, 82 features): 55 aluminium fins, folded shrouds, alignment strips,
  4 U-heatpipes + tips, copper base, silver contact face, contact screws, pipe saddle,
  spring brackets, captive screws, springs, washers. Local z in [0.0, 36.0].

Both split components keep the exact original local coordinates and shapes (no boolean surgery),
and use the same master LinkPlacement as the original combined cooler link -> reassembled union
is identical to the original cooler.

Run headless (freecadcmd) for component files + verification + previews; never saves master here.
"""
import json
import os
import zlib
import struct
from pathlib import Path

import numpy as np
import FreeCAD as App
import Part
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
SRC_PATH = ROOT / "cad" / "components" / "CPU_Cooler_IS53XT.FCStd"
HS_PATH = ROOT / "cad" / "components" / "CPU_Cooler_IS53XT_Heatsink.FCStd"
FAN_PATH = ROOT / "cad" / "components" / "CPU_Cooler_IS53XT_Fan.FCStd"
REPORT_PATH = ROOT / "references" / "normal_assembly" / "cpu_cooler_split_report.json"
PREVIEW_DIR = ROOT / "previews" / "fix_checks"

HS_KEY = "CPU_Cooler_IS53XT_Heatsink"
FAN_KEY = "CPU_Cooler_IS53XT_Fan"
HS_LABEL = "CPU散热器本体（IS-53-XT 鳍片/热管/底座）"
FAN_LABEL = "CPU散热器风扇（IS-53-XT 92mm 风扇）"

V = App.Vector


def is_fan_feature(feat):
    # Fan features are exactly P000..P026 (also verified by label / z >= 35.99 and not fin/heatsink parts)
    idx = int(feat.Name.split("_P")[-1])
    return idx <= 26


def make_component_doc(key, label, src_feats):
    if key in App.listDocuments():
        App.closeDocument(key)
    doc = App.newDocument(key)
    doc.Label = label
    root = doc.addObject("App::Part", "ComponentRoot")
    root.Label = label
    root.addProperty("App::PropertyString", "ComponentKey", "Spec")
    root.ComponentKey = key

    for s in src_feats:
        feat = doc.addObject("Part::Feature", s["name"])
        feat.Label = s["label"]
        feat.Shape = s["shape"]
        feat.Placement = s["placement"]
        if "BaseColor" not in feat.PropertiesList:
            feat.addProperty("App::PropertyColor", "BaseColor", "Style")
        feat.BaseColor = s["color"]
        root.addObject(feat)
    doc.recompute()

    # Per-feature shape equivalence check against source
    for s, feat in zip(src_feats, [o for o in root.Group if o.TypeId == "Part::Feature"]):
        assert feat.Shape.isValid(), f"invalid feature {feat.Name}"
        assert abs(feat.Shape.Volume - s["shape"].Volume) < 1e-4
        b0, b1 = s["shape"].BoundBox, feat.Shape.BoundBox
        assert max(abs(a - b) for a, b in zip(
            (b0.XMin, b0.YMin, b0.ZMin, b0.XMax, b0.YMax, b0.ZMax),
            (b1.XMin, b1.YMin, b1.ZMin, b1.XMax, b1.YMax, b1.ZMax),
        )) < 1e-5, f"bbox mismatch on {feat.Name}"

    if doc.getObject("Origin") is not None:
        pass
    out = HS_PATH if key == HS_KEY else FAN_PATH
    if out.exists():
        out.unlink()
    doc.saveAs(str(out))
    App.closeDocument(doc.Name)
    return out


def pair_overlap_vol(a, b):
    ab, bb = a.BoundBox, b.BoundBox
    if not ab.intersect(bb):
        return 0.0
    v = a.common(b).Volume
    return max(0.0, v)


# ---------------- Software renderer (with camera target explicit & crisp colors) ----------------
def write_png(path, rgb):
    h, w, _ = rgb.shape
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        raw.extend(rgb[y].tobytes())

    def ch(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    Path(path).write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + ch(b"IDAT", zlib.compress(bytes(raw), 6))
        + ch(b"IEND", b"")
    )


def render_scene(items, cam_pos, target, up_hint, W, H, path):
    cam_pos = np.array(cam_pos, dtype=np.float64)
    target = np.array(target, dtype=np.float64)
    fwd = target - cam_pos
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, np.array(up_hint, dtype=np.float64))
    right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    zbuf = np.full((H, W), 1e18, dtype=np.float64)
    img = np.empty((H, W, 3), dtype=np.float64)
    img[:] = (238, 240, 244)
    key = (-right * 0.45 + up * 0.65 - fwd * 0.65)
    key /= np.linalg.norm(key)
    fill = (right * 0.6 - up * 0.25 - fwd * 0.5)
    fill /= np.linalg.norm(fill)
    tris = []
    us, vs = [], []
    for sh, col in items:
        verts, facs = sh.tessellate(0.05)
        if not verts or not facs:
            continue
        v = np.array([[p.x, p.y, p.z] for p in verts], dtype=np.float64)
        f = np.array(facs, dtype=np.int32)
        rel = v - cam_pos
        u = rel @ right
        vv = rel @ up
        dd = rel @ fwd
        us.append(u)
        vs.append(vv)
        e1 = v[f[:, 1]] - v[f[:, 0]]
        e2 = v[f[:, 2]] - v[f[:, 0]]
        n = np.cross(e1, e2)
        nl = np.linalg.norm(n, axis=1, keepdims=True)
        nl[nl < 1e-12] = 1
        n /= nl
        nd = np.einsum('ij,j->i', n, -fwd)
        n[nd < 0] *= -1
        shade = 0.38 + 0.52 * np.clip(n @ key, 0, 1) + 0.14 * np.clip(n @ fill, 0, 1)
        cols = np.clip(np.array(col)[None, :] * shade[:, None], 0, 1) * 255
        tris.append((u, vv, dd, f, cols))
    uu = np.concatenate(us)
    vv_ = np.concatenate(vs)
    uc = (uu.max() + uu.min()) / 2
    vc = (vv_.max() + vv_.min()) / 2
    sc = min(W / ((uu.max() - uu.min()) * 1.10), H / ((vv_.max() - vv_.min()) * 1.10))
    for u, vv, dd, f, cols in tris:
        px = (u - uc) * sc + W / 2
        py = H / 2 - (vv - vc) * sc
        for ti in range(len(f)):
            i0, i1, i2 = f[ti]
            x0, x1, x2 = px[i0], px[i1], px[i2]
            y0, y1, y2 = py[i0], py[i1], py[i2]
            a2 = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(a2) < 1e-6:
                continue
            xmin_i = max(0, int(min(x0, x1, x2)))
            xmax_i = min(W - 1, int(max(x0, x1, x2)) + 1)
            ymin_i = max(0, int(min(y0, y1, y2)))
            ymax_i = min(H - 1, int(max(y0, y1, y2)) + 1)
            if xmin_i > xmax_i or ymin_i > ymax_i:
                continue
            XX, YY = np.meshgrid(np.arange(xmin_i, xmax_i + 1) + 0.5, np.arange(ymin_i, ymax_i + 1) + 0.5)
            w0 = ((x1 - XX) * (y2 - YY) - (x2 - XX) * (y1 - YY)) / a2
            w1 = ((x2 - XX) * (y0 - YY) - (x0 - XX) * (y2 - YY)) / a2
            w2 = 1 - w0 - w1
            ins = (w0 >= -1e-5) & (w1 >= -1e-5) & (w2 >= -1e-5)
            if not ins.any():
                continue
            zz = w0 * dd[i0] + w1 * dd[i1] + w2 * dd[i2]
            sz = zbuf[ymin_i:ymax_i + 1, xmin_i:xmax_i + 1]
            upd = ins & (zz < sz)
            if upd.any():
                sz[upd] = zz[upd]
                img[ymin_i:ymax_i + 1, xmin_i:xmax_i + 1][upd] = cols[ti]
    write_png(path, np.clip(img, 0, 255).astype(np.uint8))
    print("Saved render:", path, flush=True)


def draw_split_diagram(path):
    font_path = "C:/Windows/Fonts/msyh.ttc"
    def F(sz):
        return ImageFont.truetype(font_path, sz) if Path(font_path).exists() else ImageFont.load_default()
    W, H = 1600, 900
    im = Image.new("RGB", (W, H), (247, 249, 252))
    d = ImageDraw.Draw(im)
    d.text((50, 28), "CPU_Cooler_IS53XT 拆分结构说明（109 个原生零件按 z=36.0 分界面直接分组，零布尔切割）", font=F(30), fill=(25, 30, 38))
    # Simple schematic stacked bars in local z with real dimensions
    ox, top = 260, 170
    zscale = 9.0
    # coordinate direction: local z grows from CPU IHS (z=0) outward toward fan (z=53)
    def py(z):
        return top + z * zscale
    # Heatsink bar z=0..36 (display horizontally instead: x = z * scale)
    def px(z):
        return ox + z * 22.0
    # Heatsink block
    d.rectangle([px(0), py(8), px(36), py(8) + 300], fill=(90, 98, 112), outline=(25, 28, 34), width=3)
    # fins lines
    for zz in np.linspace(1, 35, 34):
        d.line([(px(zz), py(8)), (px(zz), py(8) + 300)], fill=(50, 56, 68), width=2)
    # copper base
    d.rectangle([px(0), py(8) + 90, px(3), py(8) + 210], fill=(176, 96, 52), outline=(60, 30, 10), width=2)
    d.text((px(0) + 6, py(8) - 38), "底座 z=0（贴 CPU）", font=F(20), fill=(130, 60, 20))
    # Fan block z=36..53
    d.rectangle([px(36), py(4), px(53), py(4) + 380], fill=(36, 40, 46), outline=(15, 15, 18), width=3)
    for bz in (37.0, 52.0):
        d.line([(px(bz), py(4)), (px(bz), py(4) + 380)], fill=(80, 88, 100), width=3)
    # Split line at z=36
    d.line([(px(36), py(2)), (px(36), py(4) + 400)], fill=(210, 45, 45), width=4)
    d.text((px(36) - 110, py(4) + 405), "分界面 z = 36.0 mm（严丝合缝对接）", font=F(22), fill=(200, 40, 40))
    # Labels
    d.text((px(8), py(8) + 330), "本体 CPU_Cooler_IS53XT_Heatsink（82 个零件）", font=F(24), fill=(40, 50, 70))
    d.text((px(8), py(8) + 365), "55 片鳍片 + 包边 + 4 热管 + 铜底座 + 弹簧扣具", font=F(20), fill=(40, 50, 70))
    d.text((px(37.2), py(4) + 330), "风扇 Fan", font=F(23), fill=(25, 30, 40))
    d.text((px(37.2), py(4) + 362), "27 个零件", font=F(19), fill=(25, 30, 40))
    d.text((px(37.2) + 10, py(4) + 392), "92×92 风扇", font=F(18), fill=(25, 30, 40))
    im.save(str(path))


def main():
    for key in (HS_KEY, FAN_KEY, "CPU_Cooler_IS53XT"):
        for dn in list(App.listDocuments().keys()):
            if dn == key or dn.startswith(key + "1"):
                App.closeDocument(dn)

    sdoc = App.openDocument(str(SRC_PATH))
    root_src = sdoc.getObject("ComponentRoot")
    src_feats_all = [o for o in root_src.Group if o.TypeId == "Part::Feature"]
    assert len(src_feats_all) == 109, f"expected 109 features, got {len(src_feats_all)}"

    fan_feats, hs_feats = [], []
    for o in src_feats_all:
        b = o.Shape.BoundBox
        col = tuple(float(c) for c in o.BaseColor[:3]) if hasattr(o, "BaseColor") else (0.2, 0.2, 0.22)
        item = {
            "name": o.Name,
            "label": o.Label,
            "shape": o.Shape.copy(),
            "placement": App.Placement(o.Placement),
            "color": col,
        }
        if is_fan_feature(o):
            assert b.ZMin >= 35.99 and b.ZMax <= 53.01, f"fan feature z out of expected range: {o.Label} {b.ZMin}..{b.ZMax}"
            fan_feats.append(item)
        else:
            assert b.ZMin >= -1e-4 and b.ZMax <= 36.01, f"heatsink feature z out of expected range: {o.Label} {b.ZMin}..{b.ZMax}"
            hs_feats.append(item)
    assert len(fan_feats) == 27 and len(hs_feats) == 82, (len(fan_feats), len(hs_feats))

    # Pairwise overlap between fan features and heatsink body features (should be 0)
    cross_ov = 0.0
    for a in fan_feats:
        for b in hs_feats:
            cross_ov += pair_overlap_vol(a["shape"], b["shape"])
    assert cross_ov < 1e-3, f"fan-body cross overlap {cross_ov} mm^3"

    make_component_doc(HS_KEY, HS_LABEL, hs_feats)
    make_component_doc(FAN_KEY, FAN_LABEL, fan_feats)

    # Reopen both from disk and verify combined world geometry vs original combined link in master
    hs_doc = App.openDocument(str(HS_PATH))
    fan_doc = App.openDocument(str(FAN_PATH))
    mdoc = App.openDocument(str(ROOT / "cad" / "final" / "ITX200_MASTER_ASSEMBLY.FCStd"))
    old_lk = next(o for o in mdoc.Objects if o.TypeId == "App::Link" and getattr(o, "ComponentKey", o.Name) == "CPU_Cooler_IS53XT")
    plc = App.Placement(old_lk.LinkPlacement)
    old_world = old_lk.Shape.copy()

    hs_root_sh = hs_doc.getObject("ComponentRoot").Shape.copy()
    fan_root_sh = fan_doc.getObject("ComponentRoot").Shape.copy()
    hs_world = hs_root_sh.copy(); hs_world.Placement = plc.multiply(hs_world.Placement)
    fan_world = fan_root_sh.copy(); fan_world.Placement = plc.multiply(fan_world.Placement)

    re_comp = Part.makeCompound(list(hs_world.Solids) + list(fan_world.Solids))
    old_nsolids = len(old_world.Solids)
    new_nsolids = len(re_comp.Solids)
    old_vol = sum(s.Volume for s in old_world.Solids)
    new_vol = sum(s.Volume for s in re_comp.Solids)
    ob, nb = old_world.BoundBox, re_comp.BoundBox
    bb_diff = max(abs(a - b) for a, b in zip(
        (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax),
        (nb.XMin, nb.YMin, nb.ZMin, nb.XMax, nb.YMax, nb.ZMax),
    ))
    assert old_nsolids == new_nsolids, (old_nsolids, new_nsolids)
    assert abs(old_vol - new_vol) < 1e-3, (old_vol, new_vol)
    assert bb_diff < 1e-5, bb_diff

    # Interference check of assembled new cooler vs all visible links except itself
    new_solids = list(hs_world.Solids) + list(fan_world.Solids)
    overlaps = {}
    for lk in mdoc.Objects:
        if lk.TypeId != "App::Link" or lk.Name == old_lk.Name or lk.Name in (HS_KEY, FAN_KEY) or not lk.Visibility:
            continue
        croot = lk.LinkedObject
        if croot is None or not hasattr(croot, "Group"):
            continue
        tot = 0.0
        for f in croot.Group:
            if not hasattr(f, "Shape") or f.Shape.isNull() or not f.Shape.Solids:
                continue
            for s0 in f.Shape.Solids:
                cs = s0.copy()
                cs.Placement = lk.LinkPlacement.multiply(cs.Placement)
                cb = cs.BoundBox
                # prefilter to cooler world bbox
                if not cb.intersect(ob):
                    continue
                for ns in new_solids:
                    if ns.BoundBox.intersect(cb):
                        v = ns.common(cs).Volume
                        if v > 1e-4:
                            tot += v
        if tot > 1e-3:
            overlaps[lk.Name] = round(tot, 4)
    App.closeDocument(mdoc.Name)

    report = {
        "split_from": str(SRC_PATH),
        "heatsink_file": str(HS_PATH),
        "fan_file": str(FAN_PATH),
        "heatsink_feature_count": len(hs_feats),
        "fan_feature_count": len(fan_feats),
        "heatsink_local_z_range": [0.0, 36.0],
        "fan_local_z_range": [36.0, 53.0],
        "fan_to_heatsink_cross_overlap_mm3": round(cross_ov, 6),
        "master_linkplacement_base": [round(v, 6) for v in (plc.Base.x, plc.Base.y, plc.Base.z)],
        "master_linkplacement_q": [round(v, 8) for v in plc.Rotation.Q],
        "reassembled_solids_old": old_nsolids,
        "reassembled_solids_new": new_nsolids,
        "reassembled_volume_old_mm3": round(old_vol, 4),
        "reassembled_volume_new_mm3": round(new_vol, 4),
        "reassembled_world_bb": [round(v, 3) for v in (ob.XMin, ob.YMin, ob.ZMin, ob.XMax, ob.YMax, ob.ZMax)],
        "reassembled_bbox_max_diff_mm": round(bb_diff, 8),
        "overlaps_other_visible_links_mm3": overlaps,
        "interference_free": not overlaps,
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("REPORT:", json.dumps(report, ensure_ascii=False), flush=True)
    assert not overlaps, f"New cooler overlaps other links: {overlaps}"

    # ---- Previews in local cooler coords (z=0 base touching CPU, z=53 fan top) ----
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    hs_local = hs_doc.getObject("ComponentRoot").Shape.copy()
    fan_local = fan_doc.getObject("ComponentRoot").Shape.copy()

    # Render with nicer material colors so dark anodized heatsink fins & black fan read clearly
    def colored_items(root_obj, brighten=1.55, add=0.05):
        out = []
        for f in root_obj.Group:
            if not hasattr(f, "Shape") or f.Shape.isNull() or not f.Shape.Solids:
                continue
            bc = tuple(float(c) for c in f.BaseColor[:3]) if hasattr(f, "BaseColor") else (0.3, 0.3, 0.32)
            c2 = tuple(min(0.92, v * brighten + add) for v in bc)
            for s in f.Shape.Solids:
                out.append((s, c2))
        return out

    hs_items = colored_items(hs_doc.getObject("ComponentRoot"))
    fan_items = colored_items(fan_doc.getObject("ComponentRoot"))

    # 1. Assembled cooler 3/4 view from fan side (local +Z high) -> identical to original cooler
    render_scene(hs_items + fan_items, cam_pos=(85.0, -95.0, 165.0), target=(0.0, 0.0, 26.0), up_hint=(0, 0, 1),
                 W=1400, H=1150, path=str(PREVIEW_DIR / "cpu_cooler_split_assembled.png"))

    # 2. Exploded view: fan lifted +38 mm along local +Z (fan local z 36..53 -> 74..91)
    fan_exp_items = []
    for s, c in fan_items:
        sc = s.copy()
        sc.translate(V(0, 0, 38.0))
        fan_exp_items.append((sc, c))
    # Draw dashed alignment line between body and lifted fan using thin cylinders? Render simple guide pins visually
    render_scene(hs_items + fan_exp_items, cam_pos=(95.0, -105.0, 195.0), target=(0.0, 0.0, 45.0), up_hint=(0, 0, 1),
                 W=1400, H=1350, path=str(PREVIEW_DIR / "cpu_cooler_split_exploded.png"))

    # 3. Heatsink body only (fan hidden) from slightly above so bare fins, heatpipes and copper base are clear
    render_scene(hs_items, cam_pos=(80.0, -85.0, 110.0), target=(0.0, 0.0, 16.0), up_hint=(0, 0, 1),
                 W=1400, H=1100, path=str(PREVIEW_DIR / "cpu_cooler_heatsink_only.png"))

    # 4. Fan only view
    render_scene(fan_items, cam_pos=(55.0, -65.0, 135.0), target=(0.0, 0.0, 44.0), up_hint=(0, 0, 1),
                 W=1200, H=1200, path=str(PREVIEW_DIR / "cpu_cooler_fan_only.png"))

    draw_split_diagram(PREVIEW_DIR / "cpu_cooler_split_diagram.png")
    print("SPLIT_CPU_COOLER_OK", flush=True)


main()
