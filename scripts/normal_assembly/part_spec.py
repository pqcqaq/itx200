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
    {"key": "Case_Frame", "label": "机箱一体框架 200×200×100", "groups": [], "singles": ["AssemblyFrame"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
    {"key": "Mainboard_X570", "label": "主板 X570 I AORUS PRO WIFI（含 AM4/内存槽/PCIe 槽）", "groups": ["Mainboard"], "datum": [20.5, 23.9, 43.4], "local_offset": [20.5, 23.9, 43.4], "placement_t": [20.5, 23.9, 43.4]},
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
    {"key": "RearIO_Shield_Ports", "label": "后置 I/O 接口组与一体挡板", "groups": ["RearIO"], "datum": [0.0, 0.0, 0.0], "local_offset": [0.0, 0.0, 0.0], "placement_t": [0.0, 0.0, 0.0]},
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


def placement_tuple_for_key(key):
    for s in NATIVE_COMPONENTS:
        if s["key"] == key:
            return s.get("placement_t", s["datum"]), s.get("rotation_q", [0.0, 0.0, 0.0, 1.0])
    if key == CABLE_COMPONENT_KEY:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
    return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 1.0]
