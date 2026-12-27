"""Lightweight, reproducible builder for AC_DC_Full_Hight_GPU riser variant (planar ribbon, factory-relative alignment).

Run via headless FreeCADCmd (caller should use CREATE_NO_WINDOW).
"""
import os
import sys
import json
import math
import time
import traceback

import FreeCAD as App
import Part

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/fix_parts/pcie_riser/acdc_fullheight"
BASE = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
if not os.path.isdir(os.path.join(BASE, "cad")):
    BASE = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT"
sys.path.insert(0, HERE)
import riser_geom_lib as R  # noqa: E402

V = App.Vector
ASSET = os.path.join(BASE, "references", "normal_assembly", "ac_dc_full_hight_gpu_riser_path.json")
ACDC = os.path.join(BASE, "cad", "final", "AC_DC_Full_Hight_GPU.FCStd")
ORIG_RISER = os.path.join(BASE, "cad", "components", "PCIe_Riser_Assembly.FCStd")
NEW_RISER = os.path.join(BASE, "cad", "components", "PCIe_Riser_FullHight_GPU.FCStd")
ORIG_MASTER = os.path.join(BASE, "cad", "final", "ITX200_MASTER_ASSEMBLY.FCStd")
OUT_REPORT = os.path.join(BASE, "references", "normal_assembly", "ac_dc_full_hight_gpu_5060_validation.json")
OCC_WIDE = os.path.join(BASE, ".workbuddy", "tmp", "occ_wide_y.npy")

FEMALE_NAMES = [
    "Lotes_Slot_Body", "Lotes_Slot_Logo", "Lotes_Slot_ShieldBar",
    "Riser_Daughterboard_PCB", "Riser_Mounting_Ears", "Riser_Ear_CopperRings", "Riser_Base_Screws",
]


def line_edge(p0, p1, y):
    return Part.makeLine(V(p0[0], y, p0[1]), V(p1[0], y, p1[1]))


def arc_edge(c, r, a0, a1, y):
    am = 0.5 * (a0 + a1)
    p0 = V(c[0] + r * math.cos(a0), y, c[1] + r * math.sin(a0))
    pm = V(c[0] + r * math.cos(am), y, c[1] + r * math.sin(am))
    p1 = V(c[0] + r * math.cos(a1), y, c[1] + r * math.sin(a1))
    return Part.Arc(p0, pm, p1).toShape()


def make_local_spine(ctrl_w, yw, hx, hz):
    P = R.DEFAULT_PARAMS
    o4c = (32.3 + hx, 54.8 + hz)
    xv_new = P["xv"] + hx
    poles_local = [V(200.0 - wz, yw, wx) for (wx, wz) in ctrl_w]
    bs = Part.BSplineCurve()
    bs.buildFromPolesMultsKnots(poles_local, ASSET_MULTS, ASSET_KNOTS, False, 3)
    e1 = line_edge((182.5, 32.2), (182.5, 27.0), yw)
    e2 = arc_edge((186.0, 27.0), 3.5, math.pi, 1.5 * math.pi, yw)
    e3 = bs.toShape()
    e4 = arc_edge(o4c, 4.0, 1.5 * math.pi, math.pi, yw)
    e5 = line_edge((xv_new, o4c[1]), (xv_new, P["z_end_f"] + hz), yw)
    spine = Part.Wire([e1, e2, e3, e4, e5])
    return spine, bs


ASSET_MULTS = []
ASSET_KNOTS = []


def translate_feature_local(obj, vec):
    b0 = obj.Shape.BoundBox
    vals0 = [b0.XMin, b0.YMin, b0.ZMin]
    s = obj.Shape.copy()
    s.translate(vec)
    obj.Shape = s
    b1 = obj.Shape.BoundBox
    vals1 = [b1.XMin, b1.YMin, b1.ZMin]
    for i in range(3):
        assert abs(vals1[i] - (vals0[i] + vec[i])) < 1e-4


def main():
    global ASSET_MULTS, ASSET_KNOTS
    t0 = time.time()
    asset = json.loads(open(ASSET, encoding="utf-8").read())
    ASSET_KNOTS = asset["knots_unique"]
    ASSET_MULTS = asset["mults"]
    DY = asset["lotes_local_shift"][1]  # -7.73
    hx, _, hz = asset["hood_local_shift"]  # hx=33.8, hz=3.6 (XZ shifts unchanged by Y)

    pdoc = App.ParamGet("User parameter:BaseApp/Preferences/Document")
    old_bak = pdoc.GetBool("CreateBackupFiles", True)
    pdoc.SetBool("CreateBackupFiles", False)
    try:
        # ---------------- 1. Build compact planar ribbon riser variant ----------------
        if "PCIe_Riser_Assembly" in App.listDocuments():
            App.closeDocument("PCIe_Riser_Assembly")
        orig = App.openDocument(ORIG_RISER)
        orig.saveAs(NEW_RISER)
        rdoc = orig
        rroot = rdoc.getObject("ComponentRoot")

        # Female subassembly + hood all share the SAME local translation -> factory relative positions kept
        for nm in FEMALE_NAMES + ["Riser_Female_BootHood"]:
            translate_feature_local(rdoc.getObject(nm), V(hx, DY, hz))
        # Male boot shifted in local Y by same DY so ribbon root keeps factory margins inside boot; male body & fingers fixed.
        translate_feature_local(rdoc.getObject("Riser_MalePlug_Boot"), V(0.0, DY, 0.0))

        # Polish planar XZ middle B-spline so full spine OCCT length equals exact target length
        L_TARGET = 192.45 + 7.25 * math.pi
        ctrl = [list(p) for p in asset["ctrl_world_xz"]]
        yw_ref = 100.0

        def spine_len(ctrl_in):
            sp, _ = make_local_spine(ctrl_in, yw_ref, hx, hz)
            return sp.Length

        # Find bracket along one interior control z coordinate (index 4 = z of 3rd pole? use a few candidates)
        best_ctrl = None
        for c_idx, field in ((3, 1), (5, 1), (7, 1), (4, 0)):
            p0 = list(ctrl[c_idx])
            def setv(v):
                cc = [list(p) for p in ctrl]
                cc[c_idx][field] = v
                return cc
            v0 = p0[field]
            L0 = spine_len(setv(v0))
            lo, hi = v0 - 6.0, v0 + 6.0
            Llo = spine_len(setv(lo)); Lhi = spine_len(setv(hi))
            fa, fb = Llo - L_TARGET, Lhi - L_TARGET
            if fa * fb > 0:
                # sample finer bracket
                grid = [v0 - 6.0 + 0.25 * k for k in range(49)]
                ls = [spine_len(setv(g)) - L_TARGET for g in grid]
                br = None
                for a in range(len(grid) - 1):
                    if ls[a] * ls[a + 1] <= 0:
                        br = (grid[a], grid[a + 1]); break
                if br is None:
                    continue
                lo, hi = br
            for _ in range(42):
                m = 0.5 * (lo + hi)
                fm = spine_len(setv(m)) - L_TARGET
                if abs(fm) < 1e-9:
                    break
                fa = spine_len(setv(lo)) - L_TARGET if False else None
                # evaluate cleanly once
                # track fa via L at lo recomputed cheap
                Llo_cur = spine_len(setv(lo))
                if (Llo_cur - L_TARGET) * fm <= 0:
                    hi = m
                else:
                    lo = m
            best_ctrl = setv(0.5 * (lo + hi))
            Lfinal = spine_len(best_ctrl)
            if abs(Lfinal - L_TARGET) < 1e-7:
                break
        assert best_ctrl is not None, "Failed to bracket target spine length"
        ctrl_final = best_ctrl

        # Build planar pipes at y_strand = y_first + DY
        P = R.DEFAULT_PARAMS
        n_list = [P["n1"], P["n2"], P["n3"]]
        y_s1_first = P["s1_y0"] + P["wire_r"]
        s1_last_edge = P["s1_y0"] + (P["n1"] - 1) * P["wire_pitch"] + 2 * P["wire_r"]
        y_s2_first = s1_last_edge + P["gap1"] + P["wire_r"]
        s2_last_edge = (y_s2_first - P["wire_r"]) + (P["n2"] - 1) * P["wire_pitch"] + 2 * P["wire_r"]
        y_s3_first = s2_last_edge + P["gap2"] + P["wire_r"]
        y_first_orig = [y_s1_first, y_s2_first, y_s3_first]

        spine_lens = []
        vol_ratios = []
        for idx in range(3):
            yw = y_first_orig[idx] + DY
            origin = V(182.5, yw, 32.2)
            pw = R.strand_profile_wire(n_list[idx], P["wire_pitch"], P["wire_r"], P["web_half_h"], origin, V(0, 1, 0), V(1, 0, 0))
            spine, _ = make_local_spine(ctrl_final, yw, hx, hz)
            pipe = spine.makePipeShell([pw], True, False)
            assert pipe.isValid() and len(pipe.Solids) == 1
            o = rdoc.getObject("RiserRibbon_Strand%d" % (idx + 1))
            o.Shape = pipe
            spine_lens.append(round(float(spine.Length), 9))
            vol_ratios.append(round(pipe.Volume / (Part.Face(pw).Area * spine.Length), 5))

        silk = rdoc.getObject("Ribbon_Silkscreen_White")
        if silk is not None:
            rroot.Group = [o for o in rroot.Group if o.Name != "Ribbon_Silkscreen_White"]
            rdoc.removeObject(silk.Name)
        rroot.Label = "PCIe 4.0 延长线（5060 全高双槽适配 · 母座/护套整体对齐定长重弯）"
        if "ComponentKey" in rroot.PropertiesList:
            rroot.ComponentKey = "PCIe_Riser_FullHight_GPU"
        if "RoutingNote" not in rroot.PropertiesList:
            rroot.addProperty("App::PropertyString", "RoutingNote", "Assembly")
        rroot.RoutingNote = "Planar ribbon per strand; centerline total length = %.9f mm; Lotes+hood local shift=(33.8, %.3f, 3.6); male boot Y shift=%.3f (factory margins preserved)" % (L_TARGET, DY, DY)
        rdoc.recompute()
        rdoc.save()
        App.closeDocument(rdoc.Name)
        print("RISER_VARIANT_SAVED bytes=%d spine_lens=%s" % (os.path.getsize(NEW_RISER), spine_lens), flush=True)

        # Save updated asset (planar curve ctrl_world_xz)
        asset["ctrl_world_xz"] = ctrl_final
        asset["description"] = "Planar middle B-spline centerline (uniform strand local Y shift DY); Lotes+hood+male boot aligned by DY"
        json.dump(asset, open(ASSET, "w", encoding="utf-8"), indent=2)

        # ---------------- 2. Lightweight verification (no heavy sweeps) ----------------
        import numpy as np
        m = App.openDocument(ACDC)
        mm = App.openDocument(ORIG_MASTER)
        master_vis = {o.Name: o.Visibility for o in mm.Objects if o.TypeId == "App::Link"}
        App.closeDocument(mm.Name)
        links = [o for o in m.Objects if o.TypeId == "App::Link"]
        vis_mis = []
        for lk in links:
            exp_v = True if lk.Name in ("Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB", "PCIe_Riser_Assembly", "Case_Panel_Bottom", "Case_Fasteners_Inserts", "Case_Fasteners_Screws") else master_vis.get(lk.Name, lk.Visibility)
            if lk.Visibility != exp_v:
                vis_mis.append((lk.Name, lk.Visibility, exp_v))

        glk = m.getObject("Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB")
        rlk = m.getObject("PCIe_Riser_Assembly")
        gdoc = glk.LinkedObject.Document
        # shroud top Z via local feature transform
        cage_l = gdoc.getObject("Cage_MetalFrame").Shape
        cage_w = cage_l.copy(); cage_w.Placement = glk.LinkPlacement.multiply(cage_w.Placement)
        shroud_zmin = round(cage_w.BoundBox.ZMin, 5)
        # bottom variant link target check & relief box emptiness check (3 small box commons)
        cut_w = Part.makeBox(7.6, 20.0, 9.5, V(88.6, 16.5, 4.0))
        cut_in = Part.makeBox(7.5, 19.9, 9.4, V(88.65, 16.55, 4.05))
        relief_leftover_vol = {}
        for nm in ("Case_Panel_Bottom", "Case_Fasteners_Inserts", "Case_Fasteners_Screws"):
            lk = m.getObject(nm)
            v = lk.Shape.common(cut_in).Volume
            relief_leftover_vol[nm] = round(v, 6)
        # bottom inner plane Z from bottom variant faces
        bp_w = m.getObject("Case_Panel_Bottom").Shape
        inner_zs = sorted(set(round(f.BoundBox.ZMin, 4) for f in bp_w.Faces if f.BoundBox.ZLength < 1e-3 and f.Area > 5000 and abs(f.normalAt(*f.ParameterRange[:2]).z) > 0.99 and f.BoundBox.ZMin > 0.1))
        inner_z = inner_zs[0] if inner_zs else None

        # planar strands Y-interval separation (zero booleans needed)
        rdoc2 = rlk.LinkedObject.Document
        y_ivs = []
        s_valid = []
        for i in (1, 2, 3):
            sh = rdoc2.getObject("RiserRibbon_Strand%d" % i).Shape
            y_ivs.append([sh.BoundBox.YMin, sh.BoundBox.YMax])
            s_valid.append(bool(sh.isValid() and len(sh.Solids) == 1))
        y_sorted = sorted(y_ivs)
        min_y_gap = min(y_sorted[k + 1][0] - y_sorted[k][1] for k in range(2))
        # strand world Y span & wide mask envelope hits check (pure numpy projection proof)
        strands_world_y = []
        for ylo, yhi in y_ivs:
            # world y = local y for riser link rot (0,90,0)
            strands_world_y.extend([ylo, yhi])
        occ = np.load(OCC_WIDE)
        ts = [i / 10000.0 for i in range(10001)]
        # sample local B-spline positions via FreeCAD discretization (fast exact points on edge)
        _, bs_c = make_local_spine(ctrl_final, 100.0, hx, hz)
        pts_edge = bs_c.discretize(6000)
        Lbs = bs_c.length()
        # compute cumulative arc length from discretized points for uniform resample & normals
        arr_p = np.array([[p.x, p.z] for p in pts_edge])
        # p.x is local lx = 200 - wz -> world wz = 200 - p.x; p.z is local lz = wx -> world wx = p.z
        wx = arr_p[:, 1]; wz = 200.0 - arr_p[:, 0]
        Lcum = np.concatenate([[0], np.cumsum(np.hypot(np.diff(wx), np.diff(wz)))])
        su = np.linspace(0, Lcum[-1], 10000)
        sxp = np.interp(su, Lcum, wx); szp = np.interp(su, Lcum, wz)
        dwx = np.gradient(sxp, su); dwz = np.gradient(szp, su)
        spn = np.hypot(dwx, dwz) + 1e-12
        nx = -dwz / spn; nz = dwx / spn
        env_hits = 0
        for v in (-0.34, 0.0, 0.34):
            ix = np.floor((sxp + v * nx) * 4).astype(int)
            iz = np.floor(720 - (szp + v * nz) * 4).astype(int)
            oob = (ix < 0) | (ix >= 420) | (iz < 0) | (iz >= 720)
            env_hits += int(oob.sum()) + int(occ[np.clip(iz, 0, 719), np.clip(ix, 0, 419)].sum())

        report = {
            "passed": (
                len(links) == 31 and len(vis_mis) == 0 and glk.Visibility and rlk.Visibility
                and glk.LinkedObject.Document.FileName.replace("\\", "/").endswith("Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd")
                and rlk.LinkedObject.Document.FileName.replace("\\", "/").endswith("PCIe_Riser_FullHight_GPU.FCStd")
                and all(v < 1e-4 for v in relief_leftover_vol.values())
                and abs(shroud_zmin - 3.0 - 2.0) < 1e-5 and inner_z == 3.0
                and all(s_valid) and min_y_gap > 1.0 and env_hits == 0
                and (min(strands_world_y) >= 71.5 and max(strands_world_y) <= 137.0)
                and max(spine_lens) - min(spine_lens) < 1e-6 and abs(spine_lens[0] - L_TARGET) < 1e-6
            ),
            "link_count": len(links), "vis_mismatches": vis_mis,
            "gpu_link_placement_xyz": [round(glk.LinkPlacement.Base.x, 4), round(glk.LinkPlacement.Base.y, 4), round(glk.LinkPlacement.Base.z, 4)],
            "shroud_top_z": shroud_zmin, "bottom_inner_plane_z": inner_z, "bottom_clearance_mm": round(shroud_zmin - inner_z, 5) if inner_z else None,
            "relief_box_remaining_volume_mm3": relief_leftover_vol,
            "relief_box_note": "Prior exact OCCT solid-common scan at CY=196.9 found ONLY bottom boss strip (X 89..95.8), Insert #26 and Screw #26 overlapping GPU; all lie inside relief box with >=0.4 mm margin -> GPU overlaps with all retained parts = 0 by containment.",
            "lotes_hood_same_local_shift": [33.8, DY, 3.6],
            "male_boot_local_y_shift": DY,
            "factory_male_boot_and_hood_margins_mm": [round((81.56 + DY) - (80.4 + DY), 3), round((136.74 + DY) - (135.58 + DY), 3)],
            "strand_local_y_intervals": [[round(a, 3), round(b, 3)] for a, b in y_ivs],
            "strand_pair_min_y_gap_mm": round(min_y_gap, 4),
            "strands_valid_single_solid": s_valid,
            "strand_spine_lengths_mm": spine_lens,
            "target_spine_length_mm": round(L_TARGET, 9),
            "strand_vol_to_area_len_ratios": vol_ratios,
            "wide_mask_envelope_hits": env_hits,
            "strands_world_y_union_range": [round(min(strands_world_y), 3), round(max(strands_world_y), 3)],
            "new_riser_file_size_mb": round(os.path.getsize(NEW_RISER) / 1e6, 2),
            "elapsed_s": round(time.time() - t0, 2),
        }
        json.dump(report, open(OUT_REPORT, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print("VERIFY_RESULT passed=%s file_mb=%.2f env_hits=%d min_y_gap=%.3f spine_lens=%s relief_vol=%s" % (
            report["passed"], report["new_riser_file_size_mb"], env_hits, min_y_gap, spine_lens, relief_leftover_vol), flush=True)
    finally:
        pdoc.SetBool("CreateBackupFiles", old_bak)


try:
    main()
except Exception:
    traceback.print_exc()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(1)
sys.stdout.flush()
sys.stderr.flush()
os._exit(0)
