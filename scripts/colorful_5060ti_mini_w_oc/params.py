# -*- coding: utf-8 -*-
"""Verified geometric parameters for Colorful iGame GeForce RTX 5060 Ti Mini W OC 16GB.

Coordinate system (all mm):
  X: card length. X = 0 at PCB main rectangular left edge (I/O bracket side), +X toward tail.
  Y: card height. Y = 0 at PCIe gold-finger bottom tip (card bottom edge), +Y upward.
  Z: card thickness. Z = 0 at outer back surface of metal backplate, +Z toward fan/front face.

Cross-verification sources:
  - Official Colorful API/product page: 180*123*39.8 mm (excl. bracket), 0.85 kg, 128-bit,
    GDDR7 16GB, 28 Gbps, 448 GB/s, 180 W TDP, 600 W PSU, 3xDP2.1b + 1xHDMI2.1b, single 8-pin,
    Boost 2632 MHz / Base 2407 MHz.
  - PCIe CEM 4.0 / KiCad BUS_PCIexpress_x16: 1.000 mm pin pitch, x16 82 pins/side,
    key notch after pin 11, notch walls x=10.55..12.45 mm from pin1, radius 0.95 mm,
    card tab width 84.30 mm; card body height standard 111.15/111.28 mm; dual-slot primary
    component height restriction 34.80 mm; 2x4 right-angle through-hole aux power receptacle.
  - PCIe bracket standards: full-height bracket 120.65 mm, single-slot width 18.42 mm, slot pitch 20.32 mm.
  - Vendors datasheets: Vishay SiC653A MLP55-31L 5.0x5.0x0.75 mm; AOS AOZ73004CQI QFN-32 4x4 mm;
    uPI uS5650Q WQFN-32 4x4 mm; Samsung GDDR7 K4VAF325ZC-SC28 16Gb (2GB) 28Gbps FBGA266.
  - Orthographic PCB photo img_07 calibrated by 1.000 mm gold-finger pitch template fit:
    px/mm = 4.2154, pin1 center at px x=347.23, card bottom tip at px y=597.0 (verified by notch center
    u=11.50 mm and notch round top Y=8.40 mm). Scale verified by FFT (4.2235 px/mm).
  - Official front render official_03 calibrated by gold-finger comb fit: px/mm = 4.317, pin1 x_px=396.0
    (predicted notch center 445.65 px vs observed 445.5 px).
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PADS_JSON = ROOT / "references/gpu/colorful_rt5060ti_mini_w_oc_16gb/standards/kicad_pcie_x16_pads.json"

PCB_X_PIN1 = 45.13  # X of PCIe pin 1 center (pin1 is 45.13 mm right of PCB left edge X=0)

P = {
    "model_name": "iGame GeForce RTX 5060 Ti Mini W OC 16GB",
    "card_envelope": {
        "official_L_x_H_x_T_excl_bracket": [180.0, 123.0, 39.8],
        "overall_height_incl_bracket_measured": 138.2,
        "overall_length_incl_bracket_measured": 193.5,
        "caliper_thickness_measured": 39.99,
        "slot_count": 2,
        "slot_pitch_cem": 20.32,
        "bracket_height_cem": 120.65,
        "bracket_width_single_cem": 18.42,
        "dual_slot_primary_component_limit_cem": 34.80,
    },
    # Z stackup (refined against cooler measurements; modules must read from here)
    "z_stack": {
        "backplate_outer_z": 0.0,
        "backplate_thickness": 1.5,
        "pcb_back_z": 4.3,
        "pcb_thickness": 1.6,
        "pcb_front_z": 5.9,
        "gpu_die_top_z": 8.2,
        "cage_front_top_z": 39.8,
    },
    "pcb": {
        "thickness": 1.6,
        "left_x": 0.0,
        "top_y": 119.1,           # measured PCB top edge Y above gold finger bottom
        "main_bottom_y": 11.65,   # main PCB body bottom line (CEM gold tab shoulder reference)
        # Main outline polygon in (X, Y) before cutting PCIe notch (clockwise/CCW simple polygon)
        # Covers left foot tabs, main body, right concave airflow cutout, bottom-right ear.
        "outline_xy": [
            (0.0, 4.2),
            (13.6, 4.2),
            (13.6, 11.65),
            (31.6, 11.65),
            (31.6, 4.2),
            (42.4, 4.2),
            (42.4, 11.65),
            (128.78, 11.65),     # right shoulder of PCIe gold tab (X_pin1 + 83.65)
            (128.78, 0.0),       # bottom right of gold finger tab
            (44.48, 0.0),        # bottom left of gold finger tab (X_pin1 - 0.65)
            (44.48, 11.65),
            (13.6, 11.65),       # will be replaced by clean non-self-intersecting trace below
        ],
        # Clean non-self-intersecting outline traced CCW starting from bottom-left corner:
        "outline_clean_xy": [
            (0.0, 4.2),
            (13.6, 4.2),
            (13.6, 11.65),
            (31.6, 11.65),
            (31.6, 4.2),
            (42.4, 4.2),
            (42.4, 11.65),
            (44.48, 11.65),
            (44.48, 0.0),
            (128.78, 0.0),
            (128.78, 11.65),
            (139.5, 11.65),
            (139.5, 14.3),
            (166.7, 14.3),
            (166.7, 32.5),
            (149.8, 46.5),       # concave right notch lower diagonal corner
            (149.8, 80.0),       # concave right notch vertical segment top
            (165.83, 103.5),     # upper diagonal to 8-pin right edge
            (165.83, 119.1),     # top-right PCB corner
            (0.0, 119.1),        # top-left PCB corner
        ],
        # PCIe x16 key notch (cut from PCB): walls and semicircular end per KiCad/CEM
        "notch": {
            "x_left": 45.13 + 10.55,   # 55.68
            "x_right": 45.13 + 12.45,  # 57.58
            "y_straight_top": 7.45,    # v above card bottom where straight walls end
            "radius": 0.95,            # round end radius -> top at Y=8.40
            "mouth_chamfer": 0.5,      # 0.5x0.5 mouth chamfers at card bottom
        },
        # 7 copper-ring mounting/retention holes: (X, Y, hole_diam, copper_ring_outer_diam)
        "copper_mount_holes": [
            (5.08, 105.55, 3.2, 7.2),
            (33.79, 106.59, 2.6, 5.6),
            (132.74, 111.79, 2.6, 5.7),
            (6.89, 8.02, 3.2, 7.0),
            (17.59, 17.05, 2.6, 5.5),
            (119.85, 17.04, 2.6, 5.5),
            (161.88, 27.60, 2.5, 5.0),
        ],
        # 4 GPU core spring screw holes around die (48 x 48 mm square)
        "core_spring_holes": [
            (71.7, 84.1), (119.7, 84.1), (71.7, 36.1), (119.7, 36.1),
        ],
        "core_spring_hole_diam": 3.2,
        "gold_finger_pads_json": str(PADS_JSON),
        "pin1_x": PCB_X_PIN1,
        "gold_thickness": 0.035,
    },
    "gpu_package": {
        "center": (95.55, 60.3),       # X, Y of package center
        "substrate_w": 34.3,           # measured 34.4 x 34.2 mm BGA package substrate
        "substrate_h": 34.3,
        "substrate_t": 1.25,           # height above PCB front
        "die_w": 12.3,                 # measured ~12.3 x 14.9 -> ~181 mm2 GB206 die
        "die_h": 14.75,
        "die_t": 0.75,                 # bare die thickness above substrate
        "die_label": "GB206-300-A1",
    },
    # 4 front GDDR7 chips (2 GB each = 8 GB front) + 4 back GDDR7 chips (8 GB back) = 16 GB, 128-bit clamshell.
    # Sizes measured: above GPU oriented portrait (12.3 X x 14.3 Y); right of GPU rotated 90 deg (14.3 X x 12.3 Y).
    "memory_front": [
        {"name": "M3", "center": (86.71, 88.55), "size_xy": [12.3, 14.3], "label": "M3"},
        {"name": "M4", "center": (104.03, 88.55), "size_xy": [12.3, 14.3], "label": "M4"},
        {"name": "M1", "center": (123.23, 67.26), "size_xy": [14.3, 12.3], "label": "M1"},
        {"name": "M2", "center": (123.23, 50.41), "size_xy": [14.3, 12.3], "label": "M2"},
    ],
    # 4 back memory chips registered from backplate/back registration (clamshell behind front 4)
    # Positions align with front memory (clamshell), heights on PCB back side.
    "memory_back": [
        {"name": "M503", "center": (85.57, 88.34), "size_xy": [12.3, 14.3], "label": "M3_B"},
        {"name": "M504", "center": (104.92, 88.42), "size_xy": [12.3, 14.3], "label": "M4_B"},
        {"name": "M501", "center": (123.66, 65.91), "size_xy": [14.3, 12.3], "label": "M1_B"},
        {"name": "M502", "center": (123.79, 48.84), "size_xy": [14.3, 12.3], "label": "M2_B"},
    ],
    "memory_part": "K4VAF325ZC-SC28",
    "memory_height": 1.2,             # package Z height above PCB

    # Front VRM measured from calibrated grid crops (vrm_left_XY_grid, vrm_right_XY_grid)
    "vrm": {
        # 6 core phases: DrMOS column at X~31.5 and 6 R10 inductors at X~44.7, same Y centers (pitch 8.6 mm)
        "core_phase_ys": [88.25, 79.66, 71.07, 62.48, 53.89, 45.30],
        "core_drmos_x": 31.5,
        "core_drmos_size_xy": [5.0, 5.0],   # SiC653A MLP55 5x5x0.75
        "core_drmos_h": 0.85,
        "core_ind_x": 44.7,
        "core_ind_body_xy": [9.5, 7.0],     # grey molded body measured ~9.5 x 6.8-7.0
        "core_ind_total_y_pad_span": 7.0,
        "core_ind_h": 3.8,
        # Left input polymer caps (between ports and DrMOS) and right output polymer caps (right of R10)
        "core_left_caps_x": 24.3,
        "core_left_caps_count": 6,
        "core_right_caps_x": 55.2,
        "core_right_caps_ys": [89.0, 80.4, 71.8, 63.2, 54.6, 46.0, 38.5],
        # Right side inductors (measured from vrm_right_XY_grid):
        "r22_center": (142.8, 86.5), "r22_body_xy": [7.0, 9.5],
        "r20_centers": [(141.6, 75.0), (141.6, 48.3)], "r20_body_xy": [9.5, 7.0],
        # 2 memory MOSFETs QA311N6N (5x6 mm) between R20 inductors, labeled Q
        "mem_mosfet_centers": [(143.3, 66.2), (143.3, 56.8)], "mem_mosfet_size_xy": [5.0, 5.8], "mem_mosfet_h": 1.05,
        # Right polymer caps (marked 100, with + polarity bar) to left of Q MOSFETs
        "mem_cap_centers": [(136.3, 66.4), (136.3, 57.0)],
        # Aux small inductors near bottom-left and bottom-right
        "aux_inductors": [
            {"center": (43.18, 27.99), "size_xy": [7.5, 7.5], "h": 3.5, "mark": "2R2"},
            {"center": (43.3, 19.57), "size_xy": [7.0, 6.5], "h": 3.2, "mark": "330"},
            {"center": (83.09 + 45.13 - 45.13 + 45.13, 26.45), "size_xy": [5.5, 5.5], "h": 2.8, "mark": "R33"},
        ],
        # correct AuxR X (u=83.09 -> X = 128.22 mm)
        "poly_cap_size_xy": [4.3, 7.3],    # 7343 polymer cap rotated (X width 4.3, Y length 7.3) on left/right columns
        "poly_cap_h": 1.9,
    },
    # Fix AuxR X value cleanly
    "power_8pin": {
        # Right-angle 2x4 header lying on PCB front, mating opening faces +Y (upward)
        "pin_cols_x": [148.13, 152.33, 156.53, 160.73],  # 4.2 mm pitch (measured u 103.0..115.6 + 45.13)
        "solder_rows_y": [101.3, 97.1],                  # 4.2 mm pitch on PCB (measured)
        "body_x_center": 154.43,
        "body_w_x": 18.0,             # Molex 5569 standard width 18.0 mm (measured 18.3)
        "body_y_front": 116.7,        # front mating face Y (2.4 mm below PCB top edge Y=119.1)
        "body_y_back": 103.0,         # rear body face on PCB side toward solder tails
        "body_h_z": 11.0,             # height above PCB front in +Z
        "pin_hole_pitch_z": 4.2,      # 2 rows of pins along Z on +Y mating face
    },
    # 4 display connectors on PCB left edge: measured orthographic metal shells on img_07
    # Ordered low Y -> high Y: HDMI, DP1, DP2, DP3 (verified by shell shape + it_022 + orig_11)
    "video_ports_pcb": [
        {"kind": "HDMI", "y_center": 25.50, "shell_w_y": 14.00, "shell_x_front": -1.66, "shell_x_back": 10.91},
        {"kind": "DP",   "y_center": 47.56, "shell_w_y": 15.89, "shell_x_front": -1.90, "shell_x_back": 13.05},
        {"kind": "DP",   "y_center": 68.68, "shell_w_y": 15.89, "shell_x_front": -1.90, "shell_x_back": 13.05},
        {"kind": "DP",   "y_center": 89.67, "shell_w_y": 15.66, "shell_x_front": -1.66, "shell_x_back": 13.29},
    ],
    # Backside PWM / monitoring ICs located by 3-point hole correspondence fit on img_11 (scale 6.91 px/mm)
    "pcb_back_ics": [
        {"name": "U21", "part": "AOZ73004CQI", "center": (75.08, 66.63), "size_xy": [4.0, 4.0], "pins": 32},
        {"name": "U10", "part": "uS5650Q", "center": (127.47, 98.58), "size_xy": [4.0, 4.0], "pins": 32},
    ],
    "headers_pcb_front": [
        {"name": "LED1", "center": (136.5, 18.0), "size_xy": [12.5, 4.2], "h": 4.2},
        {"name": "FAN1", "center": (155.0, 18.0), "size_xy": [12.5, 4.2], "h": 4.2},
    ],
    "silkscreen_pcb": {
        "board_id": "GB206MW8",
        "board_id_center": (51.7, 105.6),
        "board_id_size": 2.3,
    },
    # Exterior / cooler sections will be filled/refined from dedicated measurements and cross-checks.
    "exterior": {
        "shroud_x_min": -1.0,       # white cage left outer face X relative to PCB left edge (measured -1.1..-1.8)
        "shroud_length": 180.0,     # official length -> x from -1.0 to 179.0 (right edge measured ~180.18)
        "shroud_y_bottom": 11.65,   # cage bottom face (louvered bottom wall, gold shoulder level)
        "shroud_y_top": 123.0,      # cage top face -> cage height 111.35 mm (~CEM 111.15); official 123 from gold tip
        "shroud_z_back": 0.0,
        "shroud_z_front": 39.8,
    },
}
# Fix aux inductor 3 center X properly (u=83.09 -> X = u + 45.13 = 128.22)
P["vrm"]["aux_inductors"][2]["center"] = (128.22, 26.45)
# Remove self-intersecting placeholder outline_xy to avoid misuse
P["pcb"].pop("outline_xy", None)

# Append detailed backplate exterior specification (measured via 4-point homography rectification of backplate_outer_full.jpg)
P["backplate"] = {
    "outer_x_min": -1.0,
    "outer_x_max": 178.5,
    "outer_y_min": 12.3,
    "outer_y_max": 121.3,
    "corner_radius": 5.5,
    "z_outer": 0.0,
    "thickness": 1.5,
    "inner_groove_inset": 4.0,        # stadium-shaped perimeter groove inset from outer edge
    "perimeter_screws_xy": [
        [13.47, 17.33], [119.08, 18.34], [171.85, 20.72],
        [4.5, 107.08], [129.90, 111.20], [167.45, 114.49],
    ],
    "core_spring_screws_xy": [
        [71.78, 35.92], [120.11, 36.48], [71.92, 83.94], [119.31, 83.77],
    ],
    "core_washer_outer_d": 10.2,
    "core_screw_head_d": 4.8,
    "text_dir_ux": [1, 0, 0],
    "text_dir_uy": [0, -1, 0],        # ux x uy = -Z (outward normal on backplate)
    "geforce_box": {"center": [37.75, 37.25], "size_xy": [49.5, 8.3], "text": "GEFORCE"},
    "rtx_box": {"center": [25.25, 48.70], "size_xy": [24.5, 8.3], "text": "RTX"},
    "tm_pos": [40.0, 45.0],
    "mini_deboss_box": {"center": [29.5, 101.8], "size_xy": [29.0, 5.8], "text": "MINI"},
    "sticker_box": {"x_min": 13.5, "x_max": 59.2, "y_min": 56.3, "y_max": 68.3},
    "power_cutout": {"x_min": 144.5, "x_max": 163.5, "y_open": 121.5, "y_bottom": 112.5},
    "vent_slots": [
        {"center": [159.79, 45.28], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.6, 50.1], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.5, 55.12], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.35, 59.95], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.2, 64.77], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.08, 69.51], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [158.9, 74.24], "length": 19.15, "width": 2.0, "angle_deg": 135.7},
        {"center": [158.7, 78.98], "length": 19.0, "width": 2.0, "angle_deg": 135.7},
        {"center": [159.38, 82.29], "length": 15.5, "width": 2.0, "angle_deg": 135.7},
        {"center": [160.4, 85.74], "length": 12.05, "width": 2.0, "angle_deg": 135.7},
        {"center": [161.38, 89.26], "length": 8.65, "width": 2.0, "angle_deg": 135.7},
        {"center": [162.44, 92.71], "length": 5.25, "width": 2.0, "angle_deg": 135.7},
    ],
    "slot_angle_deg": 135.7,
    "groove_angle_deg": 135.7,
    "groove_pitch_normal": 3.33,     # measured perpendicular spacing 3.34 mm (slots share same pitch)
    "groove_width": 1.3,
    "groove_depth": 0.35,
    "badge_tri_xy": [[135.5, 70.5], [150.8, 83.5], [150.8, 53.0]],
}


# ============================================================================
# FINAL RECONCILED CROSS-VERIFIED PARAMETERS (applied after initial definitions)
# ============================================================================
# Coordinate closed-loop (verified by 82/82 gold finger lattice fit on official_03):
#   m = 4.3170 px/mm, x_pin1 = 396.01 px, y_gold_bottom = 918.7 px -> X = (x_px-201.19)/m, Y = (y_px...).
#   - PCIe gold finger bottom tip: Y = 0.
#   - White cage outer top edge: Y = 123.0 (official 123 mm measured from gold finger bottom to cage top).
#   - White cage outer bottom edge: Y = 11.4 (shroud body height = 111.6 mm ~ CEM 111.15 mm; backplate bottom ~11.5-12.3).
#   - White cage outer length: X = 0..180 (official 180 mm). Total thickness Z = 0..39.8 (backplate outer at Z=0, cage front at Z=39.8).
#   - Bracket overall lowest point Y = -15.2 and leftmost point X = -13.5 -> overall incl bracket = 193.5 x 138.2 mm (IT Home measured!).

P["z_stack"].update({
    "backplate_outer_z": 0.0,
    "backplate_thickness": 1.5,
    "pcb_back_z": 4.3,
    "pcb_thickness": 1.6,
    "pcb_front_z": 5.9,
    "gpu_die_top_z": 8.2,
    "cage_front_top_z": 39.8,
})

P["exterior"].update({
    "shroud_x_min": 0.0,
    "shroud_length": 180.0,       # X from 0.0 to 180.0
    "shroud_x_max": 180.0,
    "shroud_y_bottom": 11.4,
    "shroud_y_top": 123.0,
    "shroud_z_back": 0.0,
    "shroud_z_front": 39.8,
    "bezel_thickness_z": 3.3,     # front bezel plate Z from 36.5 to 39.8
    "bezel_corner_r": 5.5,
    "fan_center_xy": [89.5, 67.2],
    "bezel_fan_aperture_r": 49.2,
    "bezel_outer_ring_r": 54.2,
    # Left/right secondary front fin windows (symmetric about fan center X=89.5, measured from official_03):
    # window outer bounds X in [11.8, 167.1], Y in [21.7, 117.8], inner boundary is fan circle R=49.2
    "front_win_x_outer_left": 11.8,
    "front_win_x_outer_right": 167.1,
    "front_win_y_min": 21.7,
    "front_win_y_max": 117.8,
    "front_win_corner_r": 4.5,
    "front_emboss_left": {"text": "Mini", "center_xy": [7.3, 67.0], "height": 4.6},   # left vertical chrome 'Mini' bottom-to-top
    "front_emboss_right": {"text": "iGame", "center_xy": [172.8, 67.0], "height": 4.4}, # right vertical chrome 'iGame' bottom-to-top
})

P["memory_front"] = [
    {"name": "M3", "center": [87.0, 88.8], "size_xy": [12.3, 14.3], "label": "M3"},
    {"name": "M4", "center": [104.0, 88.8], "size_xy": [12.3, 14.3], "label": "M4"},
    {"name": "M1", "center": [122.9, 67.2], "size_xy": [14.3, 12.3], "label": "M1"},
    {"name": "M2", "center": [122.9, 50.4], "size_xy": [14.3, 12.3], "label": "M2"},
]
P["memory_back"] = [
    {"name": "M503", "center": [87.0, 88.8], "size_xy": [12.3, 14.3], "label": "M3_B"},
    {"name": "M504", "center": [104.0, 88.8], "size_xy": [12.3, 14.3], "label": "M4_B"},
    {"name": "M501", "center": [122.9, 67.2], "size_xy": [14.3, 12.3], "label": "M1_B"},
    {"name": "M502", "center": [122.9, 50.4], "size_xy": [14.3, 12.3], "label": "M2_B"},
]

P["gpu_package"].update({"center": [95.5, 60.3], "substrate_w": 34.3, "substrate_h": 34.3, "substrate_t": 1.25, "die_w": 12.3, "die_h": 14.75, "die_t": 1.05})
P["z_stack"]["gpu_die_top_z"] = 5.9 + 1.25 + 1.05  # 8.20 exact

# VRM positions from 1200px verified_component_boxes_mm.json + orthographic grids
P["vrm"].update({
    "core_phase_ys": [89.04, 80.33, 71.62, 62.92, 54.21, 45.51],
    "core_drmos_x": 33.3,
    "core_drmos_size_xy": [5.0, 5.0],
    "core_drmos_h": 0.85,
    "core_ind_x": 44.38,
    "core_ind_body_xy": [8.2, 7.1],
    "core_ind_h": 3.8,
    "core_left_caps_x": 24.44,
    "core_left_caps_ys": [89.23, 80.33, 71.62, 62.72, 54.01, 45.11],
    "core_right_caps_x": 55.4,
    "core_right_caps_ys": [89.0, 80.4, 71.8, 63.2, 54.6, 46.0, 38.5],
    "r22_center": [142.11, 87.16], "r22_body_xy": [7.2, 10.0],
    "r20_centers": [[140.75, 75.48], [140.80, 48.77]], "r20_body_xy": [9.5, 6.9],
    "mem_mosfet_centers": [[143.59, 66.97], [143.59, 58.27]], "mem_mosfet_size_xy": [5.0, 5.8], "mem_mosfet_h": 1.05,
    "mem_cap_centers": [[136.38, 66.68], [136.38, 58.37]],
    "aux_inductors": [
        {"center": [44.18, 28.49], "size_xy": [8.2, 6.5], "h": 3.5, "mark": "2R2"},
        {"center": [41.52, 20.18], "size_xy": [5.5, 5.5], "h": 3.0, "mark": "1R0"},
        {"center": [128.2, 26.45], "size_xy": [5.5, 5.5], "h": 2.8, "mark": "R33"},
    ],
    "poly_cap_size_xy": [4.6, 6.8],
    "poly_cap_h": 1.9,
    "bios_ic": {"center": [76.17, 107.73], "size_xy": [6.0, 6.0], "h": 0.8},
    "ind_330_top": {"center": [86.33, 107.5], "size_xy": [4.5, 8.5], "h": 2.5},
    "ht32_ic": {"center": [137.66, 33.44], "size_xy": [8.5, 3.9], "h": 1.0},
})

P["power_8pin"].update({
    "pin_cols_x": [149.4, 153.6, 157.8, 162.0],  # 4.2 pitch centered 155.7 (matches back solder pads via homography!)
    "solder_rows_y": [97.1, 101.3],              # 4.2 pitch on PCB
    "body_x_center": 155.7,
    "body_w_x": 18.0,
    "body_y_front": 116.6,
    "body_y_back": 103.0,
    "body_h_z": 11.0,
    "pin_hole_pitch_z": 4.2,
})

P["pcb_back_ics"] = [
    {"name": "U21", "part": "AOZ73004CQI", "center": [9.3, 66.1], "size_xy": [4.0, 4.0], "pins": 32},
    {"name": "U10", "part": "uS5650Q", "center": [9.33, 49.42], "size_xy": [4.0, 4.0], "pins": 32},
]
P["pcb_back_extra"] = {
    "core_mlcc_box": {"center": [94.63, 59.29], "size_xy": [17.2, 17.2]},  # MLCC array behind GPU die on PCB back
    "cap330_back": [{"center": [136.86, 69.75], "size_xy": [4.5, 7.5]}, {"center": [136.99, 52.2], "size_xy": [4.5, 7.5]}],
    "barcode_sticker": {"x_min": 75.2, "x_max": 97.0, "y_min": 7.5, "y_max": 14.2},
    "made_in_china_pos": [95.0, 111.5],
}

P["headers_pcb_front"] = [
    {"name": "LED1", "center": [139.24, 19.69], "size_xy": [11.1, 4.5], "h": 4.2},
    {"name": "FAN1", "center": [152.67, 19.69], "size_xy": [11.1, 4.5], "h": 4.2},
]

P["backplate"].update({
    "outer_x_min": 0.3,
    "outer_x_max": 178.0,
    "outer_y_min": 12.3,
    "outer_y_max": 120.5,
    "corner_radius": 5.0,
    "z_outer": 0.0,
    "thickness": 1.5,
    "inner_pads": [
        # 4 back-memory thermal pads on inner side of backplate (Z from 1.5 to back memory inner face ~3.1)
        {"center": [87.0, 88.8], "size_xy": [13.4, 15.4], "role": "Back memory M503 pad"},
        {"center": [104.0, 88.8], "size_xy": [13.4, 15.4], "role": "Back memory M504 pad"},
        {"center": [122.9, 67.2], "size_xy": [15.4, 13.4], "role": "Back memory M501 pad"},
        {"center": [122.9, 50.4], "size_xy": [15.4, 13.4], "role": "Back memory M502 pad"},
    ],
})

# Cooler + 95 mm ring fan parameters (cross-verified from expw_18 bottom, expw_22 top, official_03 front, official_05 fan)
P["cooler"] = {
    # Fin stack measured X 8.2..173.0, Y 24..112, fin pitch 1.6 mm, thickness 0.3 mm, planes parallel XZ (stacked along Y)
    "fin_x_min": 8.5,
    "fin_x_max": 173.0,
    "fin_y_min": 24.0,
    "fin_y_max": 112.0,
    "fin_z_min": 13.5,
    "fin_z_max": 33.2,
    "fin_pitch": 1.6,
    "fin_thickness": 0.30,
    # Nickel baseplate cover plate bottom at Z=8.6 (so front memory pads are 1.5 mm from Z=7.1 to 8.6)
    "baseplate_z_bottom": 8.6,
    "baseplate_z_top": 13.5,
    "baseplate_x_min": 64.0,
    "baseplate_x_max": 135.0,
    "baseplate_y_min": 23.0,
    "baseplate_y_max": 102.0,
    # Bare copper contact boss centered on GPU die, bottom at gpu_die_top_z = 8.2, window in nickel plate 32.5x32.5
    "copper_contact_size": [32.5, 32.5],
    "copper_contact_center": [95.3, 60.3],
    # Left VRM heat-spreader shelf bottom at Z=11.2 (inductor pads 9.7..11.2 = 1.5 mm) + DrMOS boss down to Z=8.35 (pads 6.75..8.35)
    "vrm_left_shelf": {"x_min": 19.0, "x_max": 54.0, "y_min": 22.0, "y_max": 111.0, "z_bottom": 11.2, "z_top": 13.5},
    "drmos_boss": {"x_min": 30.8, "x_max": 35.8, "y_min": 41.5, "y_max": 92.5, "z_bottom": 8.35, "z_top": 11.2},
    # Heatpipes: 4 pipes x 6.0 mm diameter, nickel-plated, running along Y through XZ fins (holes cut in fins!)
    # Each heatpipe is a U-loop: 2 legs along Y through fins at paired X positions, U-bend alternating +Y / -Y ends (2 loops on top, 2 on bottom)
    "heatpipe_diameter": 6.0,
    "heatpipe_bend_r": 7.5,
    "heatpipes": [
        # Pair X positions & loop end (bottom=-Y loop or top=+Y loop); legs run through fin Z layer
        {"legs_x": [29.5, 42.5], "loop_side": "bottom", "loop_y_outer": 15.0, "leg_z": 18.5, "base_z": 11.5},
        {"legs_x": [61.0, 74.0], "loop_side": "top", "loop_y_outer": 119.5, "leg_z": 22.0, "base_z": 11.5},
        {"legs_x": [114.0, 127.0], "loop_side": "top", "loop_y_outer": 119.5, "leg_z": 22.0, "base_z": 11.5},
        {"legs_x": [144.0, 158.0], "loop_side": "bottom", "loop_y_outer": 15.0, "leg_z": 18.5, "base_z": 11.5},
    ],
    # Fan circular clearance recess in upper fins so fan rotor sits partially recessed without colliding with fins
    "fan_fin_recess_r": 50.2,
    "fan_fin_recess_z_below": 28.2,  # fins above Z=28.2 are cut within R=50.2 of fan axis
    # Secondary front fins (visible in front left/right windows) - horizontal plates along X, stacked along Y
    "front_sec_fin_z_min": 29.0,
    "front_sec_fin_z_max": 38.4,
    "front_sec_fin_pitch": 1.65,
    "front_sec_fin_thickness": 0.32,
}

P["fan"] = {
    "center_xy": [89.5, 67.2],
    "hub_r": 13.8,
    "hub_z_bottom": 29.5,
    "hub_z_top": 36.8,
    "sticker_r": 11.6,
    "blade_count": 7,
    "blade_r_root": 12.5,
    "blade_r_tip": 41.2,
    "blade_chord_root": 14.5,
    "blade_chord_tip": 23.0,
    "blade_sweep_deg": 50.0,
    "blade_z_center": 33.0,
    "blade_thickness": 1.25,
    "blade_pitch_root": 13.0,
    "blade_pitch_tip": 19.0,
    "tip_ring_r_in": 40.6,
    "tip_ring_r_out": 46.0,
    "tip_ring_z_bottom": 28.6,
    "tip_ring_z_top": 36.4,
    "frame_ring_r_in": 46.5,
    "frame_ring_r_out": 49.2,
    "frame_ring_z_bottom": 27.5,
    "frame_ring_z_top": 36.5,
    "strut_count": 4,
    "strut_z_bottom": 26.8,
    "strut_z_top": 29.5,
    "strut_width": 6.5,
}

P["io_bracket"] = {
    # Overall bracket extents produce IT Home measured 193.5 x 138.2 with card 180 / Y top 123:
    # leftmost X = -13.5, bottommost Y = -15.2 (max card Y = 123.0 -> 123.0 - (-15.2) = 138.2; 180 - (-13.5) = 193.5)
    "plate_x_front": -2.9,     # outer rear face of bracket (ports face -X)
    "plate_thickness": 1.1,    # plate from X=-2.9 to -1.8 (port shells start around -1.66..-1.9 -> flush fit!)
    "plate_z_min": 1.2,
    "plate_z_max": 20.4,       # bracket width in Z ~19.2 mm (standard single bracket 18.42-20mm)
    "port_z_center": 9.3,      # ports centered on connector Z (PCB front 5.9 + shell height/2 ~3.2)
    "plate_y_min": -11.9,      # main flat plate Y span 120.65 mm -> top at 108.75
    "plate_y_max": 108.75,
    "hook_bottom_y": -15.2,    # bottom forked hook tabs reach Y=-15.2
    "flange_outer_x": -13.5,   # top bent L-flange extends outward to X=-13.5 (overall length 193.5)
    "flange_top_y": 122.0,
    "thumbscrew_hole_xy": [-7.6, 115.0],  # (X, Y) on top L-flange horizontal tab? Flange bends in XY or XZ - see module notes
}

P["cooler"]["fan_fin_recess_z_below"] = 26.5
P["fan"]["strut_z_bottom"] = 26.7
P["fan"]["strut_z_top"] = 29.4

# Backplate & screw-head Z datum adjustment so overall thickness INCLUDING screw heads = official 39.8 mm
P["backplate"]["z_outer"] = 0.8          # outer painted metal surface at Z=0.8
P["backplate"]["thickness"] = 1.3        # inner metal face at Z=2.1 -> back memory inner face at Z=3.1 -> 1.0 mm pads
P["z_stack"]["backplate_outer_z"] = 0.8
P["exterior"]["bezel_fan_aperture_r"] = 49.8  # leaves 0.6 mm dark ring gap around static fan ring r_out=49.2
P["exterior"]["front_emboss_left"].update({"center_xy": [4.8, 67.5], "height": 6.2, "str_w": 45.0})
P["exterior"]["front_emboss_right"].update({"center_xy": [174.3, 67.5], "height": 6.2, "str_w": 51.0})
P["fan"].update({"blade_chord_root": 16.0, "blade_chord_tip": 25.0, "blade_sweep_deg": 54.0})

# v2 visual fidelity refinements from render-vs-photo comparison
P["cooler"]["front_sec_fin_pitch"] = 1.38
P["cooler"]["front_sec_fin_thickness"] = 1.00
P["cooler"]["fin_x_max"] = 175.2
P["exterior"]["front_emboss_left"].update({"height": 4.8, "str_w": 42.0})
P["exterior"]["front_emboss_right"].update({"height": 4.8, "str_w": 50.0})

# v3 final polish
P["exterior"]["bezel_fan_aperture_r"] = 50.2
P["exterior"]["win_inner_rect_x_left"] = 69.5
P["exterior"]["win_inner_rect_x_right"] = 109.5

# Eliminate Z overlap between main fin stack and front secondary louvers
P["cooler"]["fin_z_max"] = 28.6
P["cooler"]["front_sec_fin_z_min"] = 29.0

# === VERIFIED_V4_OVERRIDES_START ===
# Cross-verified homography overlays (exterior_profiles.json, Expreview close-ups) and independent PCB/cooler teardown audit.
import copy as _copy
P['exterior'].update({'bezel_corner_r': 2.2,
 'fan_center_xy': [89.52, 67.1],
 'bezel_fan_aperture_r': 55.1,
 'front_win_x_outer_left': 11.1,
 'front_win_x_outer_right': 168.0,
 'front_win_y_min': 23.2,
 'front_win_y_max': 110.8,
 'front_win_corner_r': 4.6,
 'win_inner_rect_x_left': 53.2,
 'win_inner_rect_x_right': 125.9,
 'inner_stadium_groove_xyxy_r': [2.37, 14.8, 177.15, 119.6, 16.2],
 'black_ring_line_r': 56.1,
 'front_emboss_left': {'text': 'Mini',
                       'center_xy': [6.68, 65.72],
                       'height': 4.17,
                       'str_w': 41.69,
                       'y_centers': [48.81, 60.875, 73.0, 84.78]},
 'front_emboss_right': {'text': 'iGame',
                        'center_xy': [172.53, 64.56],
                        'height': 4.6,
                        'str_w': 44.01,
                        'y_centers': [43.32, 53.32, 63.32, 73.32, 83.32]},
 'top_grille_slot_centers_x': [9.02,
                               14.92,
                               20.82,
                               26.72,
                               32.62,
                               38.52,
                               44.42,
                               50.32,
                               56.22,
                               62.12,
                               68.02,
                               73.92,
                               79.82,
                               85.72,
                               91.62,
                               97.52,
                               103.42,
                               109.32,
                               115.22,
                               121.12,
                               127.02,
                               132.92,
                               170.9,
                               175.6],
 'top_grille_slot_w': 2.5,
 'top_grille_z_min': 7.6,
 'top_grille_z_max': 19.8,
 'top_8pin_pocket': {'x_min': 140.5, 'x_max': 168.2, 'z_min': 3.8, 'z_max': 22.6},
 'top_nameplate_recess': {'x_min': 5.5, 'x_max': 177.5, 'z_min': 20.2, 'z_max': 35.5, 'y_floor': 122.15},
 'top_mini': {'center_xz': [25.3, 28.0],
              'cap_h': 7.0,
              'target_w': 31.0,
              'frame_xz': [7.75, 23.2, 42.4, 33.4]},
 'top_geforce': {'center_xz': [90.0, 27.8], 'height': 8.4, 'width': 91.2}})
P['fan'].update({'center_xy': [89.52, 67.1],
 'hub_r': 13.22,
 'hub_z_bottom': 30.0,
 'hub_z_top': 38.1,
 'sticker_r': 11.6,
 'blade_count': 7,
 'blade_r_root': 12.8,
 'blade_r_tip': 45.6,
 'blade_chord_root': 19.0,
 'blade_chord_tip': 29.5,
 'blade_sweep_deg': -46.0,
 'blade_z_center': 34.0,
 'blade_thickness': 1.15,
 'blade_pitch_root': 14.0,
 'blade_pitch_tip': 18.0,
 'tip_ring_r_in': 44.8,
 'tip_ring_r_out': 47.02,
 'tip_ring_z_bottom': 29.6,
 'tip_ring_z_top': 38.3,
 'frame_ring_r_in': 49.33,
 'frame_ring_r_out': 55.1,
 'frame_ring_z_bottom': 36.52,
 'frame_ring_z_top': 39.2,
 'strut_count': 4,
 'strut_z_bottom': 26.7,
 'strut_z_top': 29.4,
 'strut_width': 5.5})
P['cooler'].update({'fin_x_min': 8.2,
 'fin_x_max': 173.3,
 'fin_stack_y_min': 25.5,
 'fin_stack_y_max': 111.8,
 'fin_z_min': 13.5,
 'fin_z_max': 28.6,
 'fin_pitch': 1.6,
 'fin_thickness': 0.32,
 'baseplate_x_min': 70.6,
 'baseplate_x_max': 133.5,
 'baseplate_y_min': 23.0,
 'baseplate_y_max': 100.0,
 'baseplate_z_bottom': 8.6,
 'baseplate_z_top': 13.5,
 'copper_contact_center': [95.5, 60.5],
 'copper_contact_size': [32.5, 32.2],
 'vrm_contact_bar': {'x_min': 30.9,
                     'x_max': 37.5,
                     'y_min': 24.5,
                     'y_max': 107.5,
                     'boss_y_min': 42.0,
                     'boss_y_max': 94.8,
                     'z_bar_bottom': 10.5,
                     'z_boss_bottom': 8.35},
 'fan_fin_recess_r': 55.5,
 'fan_fin_recess_z_below': 26.4,
 'front_sec_fin_z_min': 28.4,
 'front_sec_fin_z_max': 38.4,
 'front_sec_fin_pitch': 1.6,
 'front_sec_fin_thickness': 0.35,
 'win_main_fin_cut_z': 26.4,
 'fan_well_inner_floor_z': 20.2})
P['vrm']['core_phase_ys'] = [88.4, 79.9, 71.2, 62.7, 54.1, 45.5]
P['vrm']['core_drmos_x'] = 34.4
P['vrm']['core_ind_x'] = 44.2
P['vrm']['core_ind_body_xy'] = [9.2, 6.8]
P['vrm']['core_left_caps_x'] = 24.5
P['vrm']['core_left_caps_ys'] = [88.7, 80.2, 71.6, 63.0, 54.4, 45.8]
P['vrm']['core_left_cap_size_xy'] = [6.6, 4.3]
P['vrm']['core_right_caps_ys'] = []
P['vrm']['core_c_col_x'] = 54.3
P['vrm']['core_c_col_ys'] = [41.5, 47.05, 52.6, 58.15, 63.7, 69.25, 74.8, 80.35, 85.9, 91.45]
P['vrm']['core_c_col_size_xy'] = [3.0, 4.2]
P['vrm']['r22_center'] = [143.0, 86.67]
P['vrm']['r22_body_xy'] = [7.7, 11.4]
P['vrm']['r20_centers'] = [[141.64, 75.28], [141.82, 48.87]]
P['vrm']['r20_body_xy'] = [9.1, 6.65]
P['vrm']['mem_mosfet_centers'] = [[143.59, 66.97], [143.59, 58.27]]
P['vrm']['aux_inductors'] = [{'center': [43.5, 28.4], 'size_xy': [5.0, 5.0], 'h': 3.2, 'mark': '2R2'},
 {'center': [42.0, 20.0], 'size_xy': [4.5, 4.5], 'h': 2.8, 'mark': '1R0'},
 {'center': [128.4, 26.3], 'size_xy': [3.8, 3.8], 'h': 2.5, 'mark': ''}]
P['vrm']['bios_ic'] = {'center': [76.5, 108.2], 'size_xy': [4.0, 5.5], 'h': 0.85}
P['vrm']['ind_330_top'] = {'center': [87.0, 105.4], 'size_xy': [4.4, 8.0], 'h': 1.8, 'mark': ''}
P['gpu_package'].update({'center': [95.5, 60.8],
 'substrate_w': 34.5,
 'substrate_h': 34.5,
 'substrate_t': 1.25,
 'die_w': 12.6,
 'die_h': 15.0,
 'die_t': 1.05})
P['memory_front'] = [{'name': 'M3', 'center': [86.7, 88.3], 'size_xy': [12.5, 14.2], 'label': 'M3'},
 {'name': 'M4', 'center': [104.0, 88.3], 'size_xy': [12.5, 14.2], 'label': 'M4'},
 {'name': 'M1', 'center': [122.9, 67.2], 'size_xy': [14.2, 12.3], 'label': 'M1'},
 {'name': 'M2', 'center': [122.9, 50.4], 'size_xy': [14.2, 12.3], 'label': 'M2'}]
P['memory_back'] = [{'name': 'M503', 'center': [86.5, 88.2], 'size_xy': [13.0, 14.5], 'label': 'M503'},
 {'name': 'M504', 'center': [104.2, 88.2], 'size_xy': [13.0, 14.5], 'label': 'M504'},
 {'name': 'M501', 'center': [122.5, 66.8], 'size_xy': [14.3, 12.5], 'label': 'M501'},
 {'name': 'M502', 'center': [122.5, 49.8], 'size_xy': [14.3, 12.5], 'label': 'M502'}]
P['headers_pcb_front'] = [{'name': 'LED1', 'center': [141.56, 18.9], 'size_xy': [10.4, 4.6], 'h': 4.2},
 {'name': 'FAN', 'center': [155.06, 19.0], 'size_xy': [10.4, 4.6], 'h': 4.2}]
P['pcb_back_ics'] = [{'name': 'U21', 'part': 'uS5650Q', 'center': [8.2, 68.8], 'mark': 'uS5650Q'},
 {'name': 'U10', 'part': 'AOZ73004CQI', 'center': [6.2, 50.4], 'mark': 'ENCO'}]
P['silkscreen_pcb'].update({'board_id': 'GB206MW8', 'board_id_center': [53.0, 103.2], 'board_id_size': 2.3, 'board_id_target_w': 20.0})
P['pcb']['core_spring_holes'] = [[71.8, 83.8], [119.6, 83.9], [71.6, 36.6], [119.8, 36.8]]
P['pcb']['extra_drill_holes'] = [[148.2, 104.7, 2.6], [163.3, 104.7, 2.6]]
P['pcb']['extra_small_ics'] = [{'name': 'U4', 'center': [30.0, 27.5], 'size_xy': [3.8, 4.4], 'h': 1.0, 'kind': 'qfn'}, {'name': 'U5', 'center': [152.2, 32.5], 'size_xy': [5.2, 5.0], 'h': 0.85, 'kind': 'qfn'}, {'name': 'U51', 'center': [136.5, 98.0], 'size_xy': [3.2, 3.2], 'h': 0.8, 'kind': 'qfn'}, {'name': 'U61', 'center': [132.5, 101.5], 'size_xy': [4.0, 3.0], 'h': 0.9, 'kind': 'soic'}]
P['pcb']['aux_copper_pads'] = True
P['pcb']['aux_inductor_pad_expand'] = 1.5
P['pcb_back_extra']['barcode_sticker'] = {'x_min': 75.9, 'x_max': 97.7, 'y_min': 6.7, 'y_max': 13.7}
P['pcb_back_extra']['cap330_back'] = [{'center': [135.7, 69.6], 'size_xy': [4.5, 7.7]}, {'center': [135.7, 52.4], 'size_xy': [4.5, 7.7]}]
P['pcb_back_extra']['core_mlcc_box'] = {'center': [94.5, 60.0], 'size_xy': [17.0, 15.0]}
P['backplate']['outer_x_min'] = 1.19
P['backplate']['outer_x_max'] = 179.93
P['backplate']['outer_y_min'] = 12.22
P['backplate']['outer_y_max'] = 122.53
P['backplate']['corner_radius'] = 4.5
P['backplate']['perimeter_screws_xy'] = [[17.26, 16.77], [119.78, 16.59], [173.71, 18.52], [4.88, 105.45], [133.53, 111.77], [173.72, 116.5]]
P['backplate']['perimeter_screw_head_r'] = 2.15
P['backplate']['core_spring_screws_xy'] = [[71.8, 83.8], [119.6, 83.9], [71.6, 36.6], [119.8, 36.8]]
P['backplate']['vent_slots'] = [{'center': [162.54, 43.28], 'length': 19.25, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.55, 48.21], 'length': 19.3, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.57, 53.13], 'length': 19.25, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.63, 58.07], 'length': 19.3, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.63, 63.01], 'length': 19.3, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.65, 67.92], 'length': 19.35, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.6, 72.86], 'length': 19.3, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [162.57, 77.85], 'length': 19.35, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [163.79, 81.55], 'length': 15.95, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [165.04, 85.23], 'length': 12.4, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [166.26, 88.94], 'length': 8.95, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [167.53, 92.63], 'length': 5.5, 'width': 1.65, 'angle_deg': 134.74},
 {'center': [168.2, 96.92], 'length': 2.15, 'width': 1.65, 'angle_deg': 134.74}]
P['backplate']['slot_angle_deg'] = 134.74
P['backplate']['groove_angle_deg'] = 134.95
P['backplate']['groove_pitch_normal'] = 3.48
P['backplate']['groove_width'] = 1.0
P['backplate']['inner_groove_filleted_xy'] = [[10.51, 30.25],
 [10.576, 29.074],
 [10.773, 27.914],
 [11.099, 26.782],
 [11.55, 25.694],
 [12.119, 24.664],
 [12.801, 23.703],
 [13.585, 22.825],
 [14.463, 22.041],
 [15.424, 21.359],
 [16.454, 20.79],
 [17.542, 20.339],
 [18.674, 20.013],
 [19.834, 19.816],
 [21.01, 19.75],
 [154.234, 19.75],
 [154.653, 19.785],
 [155.06, 19.89],
 [155.444, 20.062],
 [155.793, 20.295],
 [156.099, 20.584],
 [156.351, 20.92],
 [156.544, 21.293],
 [156.672, 21.694],
 [156.731, 22.11],
 [156.719, 22.53],
 [156.637, 22.942],
 [156.487, 23.335],
 [156.273, 23.697],
 [156.002, 24.018],
 [70.106, 109.914],
 [70.024, 109.991],
 [69.939, 110.064],
 [69.849, 110.131],
 [69.756, 110.193],
 [69.659, 110.25],
 [69.559, 110.302],
 [69.457, 110.348],
 [69.352, 110.388],
 [69.245, 110.422],
 [69.137, 110.45],
 [69.027, 110.472],
 [68.916, 110.487],
 [68.804, 110.497],
 [68.692, 110.5],
 [21.06, 110.5],
 [19.879, 110.434],
 [18.712, 110.235],
 [17.576, 109.908],
 [16.483, 109.455],
 [15.447, 108.883],
 [14.482, 108.198],
 [13.6, 107.41],
 [12.812, 106.528],
 [12.127, 105.563],
 [11.555, 104.527],
 [11.102, 103.434],
 [10.775, 102.298],
 [10.576, 101.131],
 [10.51, 99.95]]
P['backplate']['outer_groove_rect_xyxy_r'] = [5.3, 177.77, 14.52, 120.45, 9.5]
P['backplate']['emboss_clip_poly_xy'] = [[165.4, 24.4],
 [168.6, 31.4],
 [168.0, 101.2],
 [164.2, 105.0],
 [125.8, 109.0],
 [71.0, 109.0],
 [156.8, 22.6],
 [162.8, 22.2]]
P['backplate']['geforce_box'] = {'center': [40.66, 36.3], 'size_xy': [48.3, 8.24], 'text': 'GEFORCE'}
P['backplate']['rtx_box'] = {'center': [26.9, 47.33], 'size_xy': [19.75, 7.81], 'text': 'RTX'}
P['backplate']['tm_pos'] = [40.29, 42.87]
P['backplate']['mini_deboss_box'] = {'center': [28.5, 101.8], 'size_xy': [24.6, 6.0], 'text': 'MINI'}
P['backplate']['sticker_box'] = {'x_min': 16.65, 'x_max': 60.98, 'y_min': 54.48, 'y_max': 66.7}
P['backplate']['power_cutout_poly_xy'] = [[145.41, 123.6],
 [145.39, 115.8],
 [152.82, 115.59],
 [152.8, 109.62],
 [160.05, 109.4],
 [160.06, 115.38],
 [166.9, 115.39],
 [166.91, 123.6]]
P['backplate']['inner_pads'] = [{'center': [86.5, 88.2], 'size_xy': [13.8, 15.2], 'role': 'Back memory M503 pad'},
 {'center': [104.2, 88.2], 'size_xy': [13.8, 15.2], 'role': 'Back memory M504 pad'},
 {'center': [122.5, 66.8], 'size_xy': [15.0, 13.3], 'role': 'Back memory M501 pad'},
 {'center': [122.5, 49.8], 'size_xy': [15.0, 13.3], 'role': 'Back memory M502 pad'}]
P['io_bracket']['plate_x_front'] = -3.0
P['io_bracket']['plate_thickness'] = 1.0
P['io_bracket']['plate_z_min'] = 4.7
P['io_bracket']['plate_z_max'] = 31.1
P['io_bracket']['flange_outer_x'] = -13.5
P['io_bracket']['hook_bottom_y'] = -15.2
P['io_bracket']['outer_polygon_yz'] = [[104.71, 30.57],
 [99.21, 30.6],
 [93.73, 30.63],
 [88.26, 30.65],
 [82.81, 30.68],
 [77.37, 30.71],
 [71.96, 30.74],
 [66.56, 30.76],
 [61.17, 30.79],
 [55.8, 30.82],
 [50.45, 30.84],
 [45.12, 30.87],
 [39.8, 30.9],
 [34.49, 30.92],
 [29.21, 30.95],
 [23.93, 30.98],
 [18.68, 31.0],
 [13.44, 31.03],
 [8.21, 31.06],
 [3.0, 31.08],
 [-4.76, 30.69],
 [-5.5, 30.25],
 [-7.71, 29.16],
 [-14.57, 28.86],
 [-15.2, 28.23],
 [-15.2, 22.27],
 [-14.82, 21.48],
 [-9.18, 21.62],
 [-5.01, 18.71],
 [-9.19, 14.89],
 [-14.82, 14.68],
 [-15.2, 13.98],
 [-15.2, 7.84],
 [-14.82, 7.21],
 [-8.94, 7.43],
 [-5.26, 4.73],
 [3.0, 4.69],
 [3.0, 4.66],
 [8.21, 4.67],
 [13.43, 4.68],
 [18.68, 4.69],
 [23.93, 4.7],
 [29.2, 4.71],
 [34.49, 4.72],
 [39.8, 4.73],
 [45.12, 4.74],
 [50.45, 4.75],
 [55.8, 4.76],
 [61.17, 4.77],
 [66.56, 4.78],
 [71.96, 4.79],
 [77.37, 4.8],
 [82.81, 4.81],
 [88.26, 4.82],
 [93.73, 4.83],
 [99.21, 4.84],
 [104.71, 4.85]]
P['io_bracket']['port_cutouts_yz'] = [{'kind': 'DP',
  'y_min': 81.44,
  'y_max': 97.27,
  'z_min': 7.11,
  'z_max': 11.34,
  'y_center': 89.36,
  'z_center': 9.23},
 {'kind': 'DP',
  'y_min': 59.75,
  'y_max': 76.41,
  'z_min': 7.11,
  'z_max': 11.36,
  'y_center': 68.08,
  'z_center': 9.23},
 {'kind': 'DP',
  'y_min': 38.44,
  'y_max': 55.54,
  'z_min': 7.12,
  'z_max': 11.36,
  'y_center': 46.99,
  'z_center': 9.24},
 {'kind': 'HDMI',
  'y_min': 18.14,
  'y_max': 33.41,
  'z_min': 6.81,
  'z_max': 11.39,
  'y_center': 25.77,
  'z_center': 9.1}]
P['io_bracket']['vent_windows_yz'] = [{'y_min': 73.71, 'y_max': 93.49, 'z_min': 12.28, 'z_max': 27.88, 'r': 1.8},
 {'y_min': 67.04, 'y_max': 70.63, 'z_min': 18.15, 'z_max': 27.88, 'r': 1.5},
 {'y_min': 52.11, 'y_max': 65.24, 'z_min': 12.33, 'z_max': 28.0, 'r': 1.8},
 {'y_min': 45.77, 'y_max': 50.21, 'z_min': 18.01, 'z_max': 27.97, 'r': 1.5},
 {'y_min': 30.27, 'y_max': 43.75, 'z_min': 12.37, 'z_max': 28.13, 'r': 1.8},
 {'y_min': 24.13, 'y_max': 27.89, 'z_min': 17.34, 'z_max': 28.14, 'r': 1.5},
 {'y_min': 15.65, 'y_max': 22.13, 'z_min': 12.33, 'z_max': 28.07, 'r': 1.2}]
P['io_bracket']['screws_yz'] = [[98.09, 22.68], [97.93, 14.42], [89.96, 14.7], [69.27, 14.65], [48.15, 14.7], [25.64, 14.62]]
_oc = []
for _p in P['pcb']['outline_clean_xy']:
    if abs(_p[0] - 139.5) < 0.05 and abs(_p[1] - 11.65) < 0.05:
        continue
    if abs(_p[0] - 128.78) < 0.05 and abs(_p[1] - 11.65) < 0.05:
        _p = [128.78, 14.3]
    if not _oc or (abs(_p[0] - _oc[-1][0]) > 1e-4 or abs(_p[1] - _oc[-1][1]) > 1e-4):
        _oc.append([float(_p[0]), float(_p[1])])
P['pcb']['outline_clean_xy'] = _oc
P['pcb']['rohs_sticker'] = {'center': [134.5, 15.3], 'size_xy': [8.6, 4.4]}
# === VERIFIED_V4_OVERRIDES_END ===
