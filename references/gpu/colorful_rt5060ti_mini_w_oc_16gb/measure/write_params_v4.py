import json
import pprint
from pathlib import Path

ROOT = Path("references/gpu/colorful_rt5060ti_mini_w_oc_16gb")
SAFE = ROOT / "measure" / "main_thread"
ext = json.loads((SAFE / "exterior_profiles.json").read_text(encoding="utf-8"))
fc = ext["front_cage"]
bp_ext = ext["backplate"]
io_ext = ext["io_bracket"]

# Compute backplate MINI bbox under agent-6 verified H via local high-pass
import numpy as np
from PIL import Image

g = np.asarray(Image.open(ROOT / "expreview_hi1200/backplate_outer_full.jpg").convert("L"), dtype=float)
H_bp = np.array(bp_ext["homography"]["H_px_to_XY"], dtype=float)
Hi_bp = np.linalg.inv(H_bp)
# Approx MINI region from photo x_px 295..440, y_px 590..630 -> map to mm
P = np.array([[x, y, 1.0] for x in range(295, 442, 4) for y in range(590, 632, 4)]).T
mm = H_bp @ P
mx = mm[0] / mm[2]
my = mm[1] / mm[2]
print("Approx MINI ROI mm bbox:", mx.min(), mx.max(), my.min(), my.max())
# Use ROI corners inverse-sampled at 0.2mm to find letter contrast extents
Xs = np.arange(14.0, 42.0, 0.2)
Ys = np.arange(96.0, 108.0, 0.2)
XX, YY = np.meshgrid(Xs, Ys)
PP = np.stack([XX.ravel(), YY.ravel(), np.ones(XX.size)])
pp = Hi_bp @ PP
px = np.clip(np.round(pp[0] / pp[2]).astype(int).reshape(XX.shape), 0, g.shape[1] - 1)
py = np.clip(np.round(pp[1] / pp[2]).astype(int).reshape(YY.shape), 0, g.shape[0] - 1)
Gm = g[py, px]
hp = np.abs(Gm - (np.roll(Gm, 8, 0) + np.roll(Gm, -8, 0) + np.roll(Gm, 8, 1) + np.roll(Gm, -8, 1)) / 4.0)
# restrict to inner area away from groove lines
valid = np.zeros_like(Gm, dtype=bool)
valid[5:-5, 5:-5] = True
m = (hp > 3.5) & valid
ys_i, xs_i = np.where(m)
if len(xs_i):
    x0m, x1m = float(Xs[xs_i.min()]), float(Xs[xs_i.max()])
    y0m, y1m = float(Ys[ys_i.min()]), float(Ys[ys_i.max()])
else:
    x0m, x1m, y0m, y1m = 18.0, 40.0, 99.0, 104.5
print("MINI highpass mm bbox under agent-6 H:", round(x0m, 2), round(x1m, 2), round(y0m, 2), round(y1m, 2))
mini_cx, mini_cy = round(0.5 * (x0m + x1m), 2), round(0.5 * (y0m + y1m), 2)
mini_cap_h = round(min(6.0, max(4.6, y1m - y0m)), 2)
mini_target_w = round(min(28.0, max(20.0, x1m - x0m)), 2)

# IO bracket outer polygon (Y, Z): clamp fork min Y to -15.2 for exact overall envelope height 138.2
outer_poly_yz = []
for y, z in io_ext["outer_contour_and_flanges"]["outer_polygon_yz"]:
    yy = max(-15.2, float(y))
    outer_poly_yz.append([round(yy, 3), round(float(z), 3)])

port_cuts_yz = []
for p in io_ext["ports"]:
    bc = p["bracket_cutout"]
    port_cuts_yz.append({
        "kind": "HDMI" if p["kind"] == "HDMI" else "DP",
        "y_min": round(bc["y_min"], 3),
        "y_max": round(bc["y_max"], 3),
        "z_min": round(bc["z_min"], 3),
        "z_max": round(bc["z_max"], 3),
        "y_center": round(bc["y_center"], 3),
        "z_center": round(bc["z_center"], 3),
    })

vent_wins_yz = []
for w in io_ext["vent_windows"]["windows"]:
    vent_wins_yz.append({
        "y_min": round(w["y_min"], 3), "y_max": round(w["y_max"], 3),
        "z_min": round(w["z_min"], 3), "z_max": round(w["z_max"], 3),
        "r": round(min(w["corner_r"], 1.8), 3),
    })

bp_screws = [[round(float(x), 3), round(float(y), 3)] for x, y in bp_ext["perimeter_screws_xy"]]
vent_slots_bp = []
for s in bp_ext["vent_slots"]:
    vent_slots_bp.append({
        "center": [round(float(s["center"][0]), 3), round(float(s["center"][1]), 3)],
        "length": round(float(s["length"]), 3),
        "width": 1.65,
        "angle_deg": 134.74,
    })

t_cut_poly = [list(pt) for pt in bp_ext["power_8pin_cutout"]["open_polygon_xy"]]
t_cut_poly[0][1] = 123.6
t_cut_poly[-1][1] = 123.6

top_slots_x = [round(9.02 + k * 5.90, 3) for k in range(22)] + [170.9, 175.6]

# Bracket screws measured (Y, Z)
io_screws_yz = [[round(float(s["Y"]), 3), round(float(s["Z"]), 3)] for s in io_ext["screws_and_holes"]["screws"]]

O = {
    "front_cage": {
        "bezel_corner_r": fc["outer_contour"]["corner_radius"],
        "fan_center_xy": fc["fan_and_rings"]["center_xy"],
        "bezel_fan_aperture_r": fc["fan_and_rings"]["big_white_ring_outer_r_highlight"],
        "front_win_x_outer_left": fc["left_window_complete_rounded_rect"]["x_min"],
        "front_win_x_outer_right": fc["right_window_complete_rounded_rect"]["x_max"],
        "front_win_y_min": fc["left_window_complete_rounded_rect"]["y_min"],
        "front_win_y_max": fc["left_window_complete_rounded_rect"]["y_max"],
        "front_win_corner_r": fc["left_window_complete_rounded_rect"]["corner_radius"],
        "win_inner_rect_x_left": fc["left_window_complete_rounded_rect"]["x_max"],
        "win_inner_rect_x_right": fc["right_window_complete_rounded_rect"]["x_min"],
        "inner_stadium_groove_xyxy_r": [fc["inner_stadium_groove"]["x_min"], fc["inner_stadium_groove"]["y_min"], fc["inner_stadium_groove"]["x_max"], fc["inner_stadium_groove"]["y_max"], fc["inner_stadium_groove"]["corner_radius"]],
        "black_ring_line_r": fc["fan_and_rings"]["big_white_ring_outer_blackline_r"],
        "front_emboss_left": {
            "text": "Mini", "center_xy": fc["emboss_left_Mini"]["center_xy"], "height": fc["emboss_left_Mini"]["letter_height_x_mm"],
            "str_w": fc["emboss_left_Mini"]["string_length_y_mm"],
            "y_centers": [round(0.5 * (a + b), 3) for a, b in fc["emboss_left_Mini"]["letter_y_intervals_bottom_to_top"]],
        },
        "front_emboss_right": {
            "text": "iGame", "center_xy": fc["emboss_right_iGame"]["center_xy"], "height": 4.6,
            "str_w": fc["emboss_right_iGame"]["string_length_y_mm"],
            "y_centers": [43.32, 53.32, 63.32, 73.32, 83.32],
        },
        "top_grille_slot_centers_x": top_slots_x,
        "top_grille_slot_w": 2.5,
        "top_grille_z_min": 7.6,
        "top_grille_z_max": 19.8,
        "top_8pin_pocket": {"x_min": 140.5, "x_max": 168.2, "z_min": 3.8, "z_max": 22.6},
        "top_nameplate_recess": {"x_min": 5.5, "x_max": 177.5, "z_min": 20.2, "z_max": 35.5, "y_floor": 122.15},
        "top_mini": {"center_xz": [25.3, 28.0], "cap_h": 7.0, "target_w": 31.0, "frame_xz": [7.75, 23.2, 42.4, 33.4]},
        "top_geforce": {"center_xz": [90.0, 27.8], "height": 8.4, "width": 91.2},
    },
    "fan": {
        "center_xy": [89.52, 67.1],
        "hub_r": 13.22, "hub_z_bottom": 30.0, "hub_z_top": 38.1, "sticker_r": 11.6,
        "blade_count": 7, "blade_r_root": 12.8, "blade_r_tip": 45.6,
        "blade_chord_root": 19.0, "blade_chord_tip": 29.5, "blade_sweep_deg": -46.0,
        "blade_z_center": 34.0, "blade_thickness": 1.15, "blade_pitch_root": 14.0, "blade_pitch_tip": 18.0,
        "tip_ring_r_in": 44.8, "tip_ring_r_out": 47.02, "tip_ring_z_bottom": 29.6, "tip_ring_z_top": 38.3,
        "frame_ring_r_in": 49.33, "frame_ring_r_out": 55.1, "frame_ring_z_bottom": 36.52, "frame_ring_z_top": 39.2,
        "strut_count": 4, "strut_z_bottom": 26.7, "strut_z_top": 29.4, "strut_width": 5.5,
    },
    "cooler": {
        "fin_x_min": 8.2, "fin_x_max": 173.3, "fin_stack_y_min": 25.5, "fin_stack_y_max": 111.8,
        "fin_z_min": 13.5, "fin_z_max": 28.6, "fin_pitch": 1.6, "fin_thickness": 0.32,
        "baseplate_x_min": 70.6, "baseplate_x_max": 133.5, "baseplate_y_min": 23.0, "baseplate_y_max": 100.0,
        "baseplate_z_bottom": 8.6, "baseplate_z_top": 13.5,
        "copper_contact_center": [95.5, 60.5], "copper_contact_size": [32.5, 32.2],
        "vrm_contact_bar": {"x_min": 30.9, "x_max": 37.5, "y_min": 24.5, "y_max": 107.5, "boss_y_min": 42.0, "boss_y_max": 94.8, "z_bar_bottom": 10.5, "z_boss_bottom": 8.35},
        "fan_fin_recess_r": 55.5, "fan_fin_recess_z_below": 26.4,
        "front_sec_fin_z_min": 28.4, "front_sec_fin_z_max": 38.4,
        "front_sec_fin_pitch": 1.60, "front_sec_fin_thickness": 0.35,
        "win_main_fin_cut_z": 26.4, "fan_well_inner_floor_z": 20.2,
    },
    "vrm": {
        "core_phase_ys": [88.4, 79.9, 71.2, 62.7, 54.1, 45.5],
        "core_drmos_x": 34.4,
        "core_ind_x": 44.2, "core_ind_body_xy": [9.2, 6.8],
        "core_left_caps_x": 24.5, "core_left_caps_ys": [88.7, 80.2, 71.6, 63.0, 54.4, 45.8],
        "core_left_cap_size_xy": [6.6, 4.3],
        "core_right_caps_ys": [],
        "core_c_col_x": 54.3, "core_c_col_ys": [round(41.5 + i * 5.55, 3) for i in range(10)], "core_c_col_size_xy": [3.0, 4.2],
        "r22_center": [143.0, 86.67], "r22_body_xy": [7.7, 11.4],
        "r20_centers": [[141.64, 75.28], [141.82, 48.87]], "r20_body_xy": [9.1, 6.65],
        "mem_mosfet_centers": [[143.59, 66.97], [143.59, 58.27]],
        "aux_inductors": [
            {"center": [43.5, 28.4], "size_xy": [5.0, 5.0], "h": 3.2, "mark": "2R2"},
            {"center": [42.0, 20.0], "size_xy": [4.5, 4.5], "h": 2.8, "mark": "1R0"},
            {"center": [128.4, 26.3], "size_xy": [3.8, 3.8], "h": 2.5, "mark": ""},
        ],
        "bios_ic": {"center": [76.5, 108.2], "size_xy": [4.0, 5.5], "h": 0.85},
        "ind_330_top": {"center": [87.0, 105.4], "size_xy": [4.4, 8.0], "h": 1.8, "mark": ""},
    },
    "gpu_package": {"center": [95.5, 60.8], "substrate_w": 34.5, "substrate_h": 34.5, "substrate_t": 1.25, "die_w": 12.6, "die_h": 15.0, "die_t": 1.05},
    "memory_front": [
        {"name": "M3", "center": [86.7, 88.3], "size_xy": [12.5, 14.2], "label": "M3"},
        {"name": "M4", "center": [104.0, 88.3], "size_xy": [12.5, 14.2], "label": "M4"},
        {"name": "M1", "center": [122.9, 67.2], "size_xy": [14.2, 12.3], "label": "M1"},
        {"name": "M2", "center": [122.9, 50.4], "size_xy": [14.2, 12.3], "label": "M2"},
    ],
    "memory_back": [
        {"name": "M503", "center": [86.5, 88.2], "size_xy": [13.0, 14.5], "label": "M503"},
        {"name": "M504", "center": [104.2, 88.2], "size_xy": [13.0, 14.5], "label": "M504"},
        {"name": "M501", "center": [122.5, 66.8], "size_xy": [14.3, 12.5], "label": "M501"},
        {"name": "M502", "center": [122.5, 49.8], "size_xy": [14.3, 12.5], "label": "M502"},
    ],
    "headers_pcb_front": [
        {"name": "LED1", "center": [141.56, 18.9], "size_xy": [10.4, 4.6], "h": 4.2},
        {"name": "FAN", "center": [155.06, 19.0], "size_xy": [10.4, 4.6], "h": 4.2},
    ],
    "pcb_back_ics": [
        {"name": "U21", "part": "uS5650Q", "center": [8.2, 68.8], "mark": "uS5650Q"},
        {"name": "U10", "part": "AOZ73004CQI", "center": [6.2, 50.4], "mark": "ENCO"},
    ],
    "silkscreen_pcb": {"board_id": "GB206MW8", "board_id_center": [53.0, 103.2], "board_id_size": 2.3, "board_id_target_w": 20.0},
}

# pcb dict updates
pcb_upd = {
    "core_spring_holes": [[71.8, 83.8], [119.6, 83.9], [71.6, 36.6], [119.8, 36.8]],
    "extra_drill_holes": [[148.2, 104.7, 2.6], [163.3, 104.7, 2.6]],
}

backplate_over = {
    "outer_x_min": bp_ext["outer_contour"]["x_min"],
    "outer_x_max": bp_ext["outer_contour"]["x_max"],
    "outer_y_min": bp_ext["outer_contour"]["y_min"],
    "outer_y_max": bp_ext["outer_contour"]["y_max"],
    "corner_radius": bp_ext["outer_contour"]["corner_radius"],
    "perimeter_screws_xy": bp_screws,
    "perimeter_screw_head_r": 2.15,
    "core_spring_screws_xy": pcb_upd["core_spring_holes"],
    "vent_slots": vent_slots_bp,
    "slot_angle_deg": 134.74,
    "groove_angle_deg": 134.95,
    "groove_pitch_normal": 3.48,
    "groove_width": 1.0,
    "inner_groove_filleted_xy": [[round(float(x), 3), round(float(y), 3)] for x, y in bp_ext["inner_groove"]["filleted_polygon_xy"]],
    "outer_groove_rect_xyxy_r": bp_ext["inner_groove"]["outer_reference_groove"]["cyan_approx_rounded_rect_xyxy_r"],
    "emboss_clip_poly_xy": [[round(float(x), 3), round(float(y), 3)] for x, y in bp_ext["embossed_field"]["polygon_vertices_xy"]],
    "geforce_box": {"center": bp_ext["GEFORCE"]["center_xy"], "size_xy": bp_ext["GEFORCE"]["size_xy"], "text": "GEFORCE"},
    "rtx_box": {"center": bp_ext["RTX"]["center_xy"], "size_xy": bp_ext["RTX"]["size_xy"], "text": "RTX"},
    "tm_pos": [40.29, 42.87],
    "mini_deboss_box": {"center": [mini_cx, mini_cy], "size_xy": [mini_target_w, mini_cap_h], "text": "MINI"},
    "sticker_box": {"x_min": 16.65, "x_max": 60.98, "y_min": 54.48, "y_max": 66.7},
    "power_cutout_poly_xy": t_cut_poly,
    "inner_pads": [
        {"center": [86.5, 88.2], "size_xy": [13.8, 15.2], "role": "Back memory M503 pad"},
        {"center": [104.2, 88.2], "size_xy": [13.8, 15.2], "role": "Back memory M504 pad"},
        {"center": [122.5, 66.8], "size_xy": [15.0, 13.3], "role": "Back memory M501 pad"},
        {"center": [122.5, 49.8], "size_xy": [15.0, 13.3], "role": "Back memory M502 pad"},
    ],
}

io_over = {
    "plate_x_front": -3.0, "plate_thickness": 1.0,
    "plate_z_min": 4.7, "plate_z_max": 31.1,
    "flange_outer_x": -13.5,
    "hook_bottom_y": -15.2,
    "outer_polygon_yz": outer_poly_yz,
    "port_cutouts_yz": port_cuts_yz,
    "vent_windows_yz": vent_wins_yz,
    "screws_yz": io_screws_yz,
}

lines = []
lines.append("")
lines.append("# === VERIFIED_V4_OVERRIDES_START ===")
lines.append("# Cross-verified homography overlays (exterior_profiles.json, Expreview close-ups) and independent PCB/cooler teardown audit.")
lines.append("import copy as _copy")
lines.append("P['exterior'].update(" + pprint.pformat(O["front_cage"], width=110, sort_dicts=False) + ")")
lines.append("P['fan'].update(" + pprint.pformat(O["fan"], width=110, sort_dicts=False) + ")")
lines.append("P['cooler'].update(" + pprint.pformat(O["cooler"], width=110, sort_dicts=False) + ")")
for k, v in O["vrm"].items():
    lines.append("P['vrm'][%r] = " % k + pprint.pformat(v, width=110, sort_dicts=False))
lines.append("P['gpu_package'].update(" + pprint.pformat(O["gpu_package"], width=110, sort_dicts=False) + ")")
lines.append("P['memory_front'] = " + pprint.pformat(O["memory_front"], width=110, sort_dicts=False))
lines.append("P['memory_back'] = " + pprint.pformat(O["memory_back"], width=110, sort_dicts=False))
lines.append("P['headers_pcb_front'] = " + pprint.pformat(O["headers_pcb_front"], width=110, sort_dicts=False))
lines.append("P['pcb_back_ics'] = " + pprint.pformat(O["pcb_back_ics"], width=110, sort_dicts=False))
lines.append("P['silkscreen_pcb'].update(" + pprint.pformat(O["silkscreen_pcb"], width=110, sort_dicts=False) + ")")
for k, v in pcb_upd.items():
    lines.append("P['pcb'][%r] = " % k + pprint.pformat(v, width=110, sort_dicts=False))
# Extra aux ICs handled by mod_pcb
lines.append("P['pcb']['extra_small_ics'] = [{'name': 'U4', 'center': [30.0, 27.5], 'size_xy': [3.8, 4.4], 'h': 1.0, 'kind': 'qfn'}, {'name': 'U5', 'center': [152.2, 32.5], 'size_xy': [5.2, 5.0], 'h': 0.85, 'kind': 'qfn'}, {'name': 'U51', 'center': [136.5, 98.0], 'size_xy': [3.2, 3.2], 'h': 0.8, 'kind': 'qfn'}, {'name': 'U61', 'center': [132.5, 101.5], 'size_xy': [4.0, 3.0], 'h': 0.9, 'kind': 'soic'}]")
lines.append("P['pcb']['aux_copper_pads'] = True")
lines.append("P['pcb']['aux_inductor_pad_expand'] = 1.5")
# pcb_back_extra updates
lines.append("P['pcb_back_extra']['barcode_sticker'] = {'x_min': 75.9, 'x_max': 97.7, 'y_min': 6.7, 'y_max': 13.7}")
lines.append("P['pcb_back_extra']['cap330_back'] = [{'center': [135.7, 69.6], 'size_xy': [4.5, 7.7]}, {'center': [135.7, 52.4], 'size_xy': [4.5, 7.7]}]")
lines.append("P['pcb_back_extra']['core_mlcc_box'] = {'center': [94.5, 60.0], 'size_xy': [17.0, 15.0]}")
for k, v in backplate_over.items():
    lines.append("P['backplate'][%r] = " % k + pprint.pformat(v, width=110, sort_dicts=False))
for k, v in io_over.items():
    lines.append("P['io_bracket'][%r] = " % k + pprint.pformat(v, width=110, sort_dicts=False))
# PCB outline small bottom-edge step correction per audit B-F10
lines.append("_oc = []")
lines.append("for _p in P['pcb']['outline_clean_xy']:")
lines.append("    if abs(_p[0] - 139.5) < 0.05 and abs(_p[1] - 11.65) < 0.05:")
lines.append("        continue")
lines.append("    if abs(_p[0] - 128.78) < 0.05 and abs(_p[1] - 11.65) < 0.05:")
lines.append("        _p = [128.78, 14.3]")
lines.append("    if not _oc or (abs(_p[0] - _oc[-1][0]) > 1e-4 or abs(_p[1] - _oc[-1][1]) > 1e-4):")
lines.append("        _oc.append([float(_p[0]), float(_p[1])])")
lines.append("P['pcb']['outline_clean_xy'] = _oc")
lines.append("P['pcb']['rohs_sticker'] = {'center': [134.5, 15.3], 'size_xy': [8.6, 4.4]}")
lines.append("# === VERIFIED_V4_OVERRIDES_END ===")

params_path = Path("scripts/colorful_5060ti_mini_w_oc/params.py")
txt = params_path.read_text(encoding="utf-8")
start_tag = "# === VERIFIED_V4_OVERRIDES_START ==="
end_tag = "# === VERIFIED_V4_OVERRIDES_END ==="
if start_tag in txt:
    i0 = txt.index(start_tag)
    i1 = txt.index(end_tag) + len(end_tag)
    txt = txt[:i0].rstrip() + "\n" + "\n".join(lines) + "\n" + txt[i1:].lstrip("\n")
else:
    txt = txt.rstrip() + "\n" + "\n".join(lines) + "\n"
params_path.write_text(txt, encoding="utf-8")
print("Wrote v4 params block. MINI box:", mini_cx, mini_cy, mini_target_w, mini_cap_h)
