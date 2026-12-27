from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC_ASSEMBLY = ROOT / "cad/final/ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd"
COOLER_SOURCE = ROOT / "cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd"
FAN_SOURCE = ROOT / "cad/components/rebuilt/ITX200_Case_FrontIO_Fans_REBUILT.FCStd"
KICAD_PADS_JSON = ROOT / "references/gpu/colorful_rt5060ti_mini_w_oc_16gb/standards/kicad_pcie_x16_pads.json"
COMP_DIR = ROOT / "cad/components/verified_parts"
MASTER_PATH = ROOT / "cad/final/ITX200_MASTER_ASSEMBLY.FCStd"
REPORT_DIR = ROOT / "references/normal_assembly"

# 180 deg about X: quaternion (x, y, z, w) = (1, 0, 0, 0)
IS53_ROT_Q = [1.0, 0.0, 0.0, 0.0]

NATIVE_COMPONENTS = [
    {"key": "Case_Panel_Front", "label": "机箱前面板（大圆角蜂窝窗 / 前置 USB / 电源按键）", "groups": [], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "rotation_q": [-0.707106781187, 0.0, 0.0, 0.707106781187]},
    {"key": "Case_Panel_Rear", "label": "机箱后面板（主板 I/O / 显卡挡板 / PSU 排风与 IEC 窗 / R10 斜接角）", "groups": [], "datum": [0.0, 200.0, 0.0], "local_offset": [0.0, 200.0, 0.0], "placement_t": [0.0, 200.0, 0.0], "rotation_q": [0.0, 0.707106781187, -0.707106781187, 0.0]},
    {"key": "Case_Panel_Left", "label": "机箱左侧板（121×121 风扇方孔 / 扩大蜂窝进风孔）", "groups": [], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.0, 0.0, 0.0, 1.0]},
    {"key": "Case_Panel_Right", "label": "机箱右侧板（斜边蜂窝散热阵 / 平行斜纹槽 / 内缩凹槽圈）", "groups": [], "datum": [0.0, 0.0, 100.0], "local_offset": [0.0, 0.0, 100.0], "placement_t": [0.0, 0.0, 100.0], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
    {"key": "Case_Panel_Top", "label": "机箱顶板（双 8015 风扇位 / 双圆环装饰槽）", "groups": [], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.5, 0.5, 0.5, 0.5]},
    {"key": "Case_Panel_Bottom", "label": "机箱底板（蜂窝散热格栅 / 斜向装饰槽）", "groups": [], "datum": [200.0, 0.0, 0.0], "local_offset": [200.0, 0.0, 0.0], "placement_t": [200.0, 0.0, 0.0], "rotation_q": [0.5, -0.5, -0.5, 0.5]},
    {"key": "Case_Midplate_Front", "label": "机箱前部中间隔板（保留原主板/延长线孔位，内藏牛腿沉头固定）", "groups": [], "datum": [0.0, 0.0, 55.0], "local_offset": [0.0, 0.0, 55.0], "placement_t": [0.0, 0.0, 55.0], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
    {"key": "Case_Midplate_Rear", "label": "机箱后部中间隔板（保留原孔位与中央通道，内藏牛腿沉头固定）", "groups": [], "datum": [0.0, 0.0, 55.0], "local_offset": [0.0, 0.0, 55.0], "placement_t": [0.0, 0.0, 55.0], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
    {"key": "Case_Fasteners_Inserts", "label": "机箱 M3×5.7 黄铜热熔螺母组（装配位置参考）", "groups": [], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.0, 0.0, 0.0, 1.0]},
    {"key": "Case_Fasteners_Screws", "label": "机箱 M3 ISO 10642 90° 沉头螺丝组（装配位置参考）", "groups": [], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.0, 0.0, 0.0, 1.0]},
    {"key": "Mainboard_X570", "label": "主板 X570 I AORUS PRO WIFI（含板载后置接口）", "groups": ["Mainboard"], "datum": [20.5, 23.9, 43.4], "local_offset": [20.5, 23.9, 43.4], "placement_t": [20.5, 23.9, 43.4]},
    {"key": "Board_Backplate_Armor", "label": "主板背板与背面护板装甲", "groups": ["BoardBack"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "CPU_Ryzen5800X", "label": "AMD Ryzen 7 5800X 处理器", "groups": [], "from_group_subset": ("CpuKit", ["Processor", "IHS"]), "datum": [79.7, 107.7, 36.9], "local_offset": [79.7, 107.7, 36.9], "placement_t": [79.7, 107.7, 36.9]},
    {
        "key": "CPU_Cooler_IS53XT",
        "label": "ID-COOLING IS-53-XT BLACK CPU 散热器（冷头贴 IHS）",
        "custom_is53": True,
        "local_offset": [0.0, 0.0, 0.0],
        "placement_t": [79.7, 107.7, 34.6],
        "rotation_q": IS53_ROT_Q,
        "datum": [0.0, 0.0, 0.0],
    },
    {"key": "Memory_DDR4_Kit", "label": "金士顿 FURY Beast DDR4 黑马甲内存（双通道已入槽）", "groups": ["MemoryKit"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "RearIO_Shield_Ports", "label": "X570 I AORUS PRO WIFI 一体式后置 I/O 罩（端口随主板）", "groups": ["RearIO"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "VRM_Heatsink_Armor", "label": "主板供电散热装甲", "groups": ["VRMArmor"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "Chipset_PCH_Cooling", "label": "X570 芯片组散热底座/装甲/风扇", "groups": ["PCHBaseSink", "PCHArmor", "PCHRotor"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {
        "key": "Case_Fans_Noctua_8015",
        "label": "机箱双 80×15 猫扇风扇（NF-A8 派生 15mm 薄扇）",
        "custom_noctua": True,
        "local_offset": [0.0, 0.0, 0.0],
        "placement_t": [0.0, 0.0, 0.0],
        "datum": [0.0, 0.0, 0.0],
    },
    {"key": "Front_USB_Ports", "label": "前置双 USB-A 接口（法兰避让安装柱）", "groups": ["USBFront"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "cut_frame": True},
    {"key": "Front_USB_Fasteners", "label": "前置 USB 耳板热熔螺母与紧固螺钉", "groups": ["Inserts"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "Power_Button_Switch", "label": "前置 Ø12 电源按键开关（穿前板圆孔）", "groups": ["PowerKey"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "Front_Panel_Leads", "label": "前置 USB / F_PANEL 插头与面板连接线", "groups": ["PanelLeads"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "GPU_Gigabyte_4060LP", "label": "技嘉 RTX 4060 LP 半高三风扇显卡（含金手指）", "groups": ["VideoCard"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "gpu_clean": True},
    {"key": "PCIe_Riser_Assembly", "label": "京兆 PCIe 4.0 双反向延长线（ITX 专用，108mm 孔距）", "custom_riser": True, "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0], "datum": [0.0, 0.0, 0.0]},
    {"key": "PSU_FLEX_500W", "label": "FLEX-ATX 500W 电源本体（后窗风扇/IEC 对位）", "groups": ["Flex"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
]

CABLE_COMPONENT_KEY = "PSU_Power_Cables"
CABLE_COMPONENT_LABEL = "电源直流供电线束（ATX24 / EPS8 / 显卡供电，无碰撞走线）"

# Optional visual comparison variants: linked in master by default hidden, never in extraction manifest
COMPARISON_COMPONENTS = [
    {"key": "Case_Panel_Left_AllHex", "label": "机箱左侧板（全蜂窝对比版 / 无120方孔）", "file": "Case_Panel_Left_AllHex.FCStd", "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.0, 0.0, 0.0, 1.0]},
    {"key": "Case_Panel_Right_AllHex", "label": "机箱右侧板（全蜂窝对比版）", "file": "Case_Panel_Right_AllHex.FCStd", "placement_t": [0.0, 0.0, 100.0], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
    {"key": "Case_Panel_Top_AllHex", "label": "机箱顶板（全蜂窝薄壁对比版 / 2.0mm）", "file": "Case_Panel_Top_AllHex.FCStd", "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.5, 0.5, 0.5, 0.5]},
    {"key": "Case_Panel_Top_FullHex", "label": "机箱顶板（无风扇位 / 整片蜂窝 2.0mm）", "file": "Case_Panel_Top_FullHex.FCStd", "placement_t": [0.0, 0.0, 0.0], "rotation_q": [0.5, 0.5, 0.5, 0.5]},
]
HIDDEN_LINK_KEYS = {CABLE_COMPONENT_KEY, "Case_Panel_Left_AllHex", "Case_Panel_Right_AllHex", "Case_Panel_Top_AllHex", "Case_Panel_Top_FullHex"}

# Whole-master rigid orientation for convenient viewing (user-chosen Option C):
# rotate every component placement rigidly by G: (x, y, z)_old -> (z_old, y_old, 200 - x_old).
# Standing orientation (viewed from front Y=0 looking +Y, +Z up): left side is X=0, right side is X=100.
# Panel keys/filenames are named for this standing orientation:
# Case_Panel_Left = X=0 side (121mm fan hole), Case_Panel_Right = X=100 side (hex grille),
# Case_Panel_Top = top Z=183.5..200 (dual 8015 fans), Case_Panel_Bottom = bottom Z=0..19.5 (grille).
# Front button/USB bezel (old Y=0) stays at Y=0 facing -Y front; case body spans X[0,100], Y[0,200], Z[0,200];
# IS-53-XT cooler exit (old Z=-18.4) points toward left side -X (to X=-18.4). Pure rigid transform -> relative fits unchanged.
MASTER_ORIENTATION_T = [0.0, 0.0, 200.0]
MASTER_ORIENTATION_Q = [0.0, 0.7071067811865476, 0.0, 0.7071067811865476]


# CPU cooler split into two linked components in master (superseding single CPU_Cooler_IS53XT link):
SPLIT_COOLER_COMPONENTS = [
    {"key": "CPU_Cooler_IS53XT_Heatsink", "label": "CPU散热器本体（IS-53-XT 鳍片/热管/底座）", "file": "CPU_Cooler_IS53XT_Heatsink.FCStd", "placement_t": [79.7, 107.7, 34.6], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
    {"key": "CPU_Cooler_IS53XT_Fan", "label": "CPU散热器风扇（IS-53-XT 92mm 风扇）", "file": "CPU_Cooler_IS53XT_Fan.FCStd", "placement_t": [79.7, 107.7, 34.6], "rotation_q": [1.0, 0.0, 0.0, 0.0]},
]


def placement_tuple_for_key(key):
    for s in NATIVE_COMPONENTS + COMPARISON_COMPONENTS + SPLIT_COOLER_COMPONENTS:
        if s["key"] == key:
            return s.get("placement_t", s.get("datum", [0.0, 0.0, 0.0])), s.get("rotation_q", [0.0, 0.0, 0.0, 1.0])
    if key == CABLE_COMPONENT_KEY:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
    return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
