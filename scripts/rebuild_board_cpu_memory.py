# -*- coding: utf-8 -*-
"""Rebuild board, CPU, DDR4 and 2280 M.2 modules as separate FreeCAD files."""
from pathlib import Path
import json
import math
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'cad/components/rebuilt'
OUT.mkdir(parents=True, exist_ok=True)
REPORT_DIR = ROOT / 'references/board/rebuilt'
REPORT_DIR.mkdir(parents=True, exist_ok=True)

COLORS = {
    'pcb': (0.05, 0.16, 0.08),
    'black': (0.08, 0.09, 0.11),
    'dark': (0.15, 0.16, 0.18),
    'silver': (0.55, 0.58, 0.62),
    'gold': (0.85, 0.58, 0.10),
    'green': (0.10, 0.28, 0.12),
    'white': (0.85, 0.85, 0.80),
}


def close_doc(name):
    try:
        doc = App.getDocument(name)
    except Exception:
        doc = None
    if doc:
        App.closeDocument(name)


def feature(doc, name, label, shape, color, parent=None, visible=True):
    obj = doc.addObject('Part::Feature', name)
    obj.Label = label
    obj.Shape = shape
    obj.ViewObject.ShapeColor = COLORS[color]
    obj.ViewObject.Visibility = visible
    if parent:
        parent.addObject(obj)
    return obj


def group(doc, name, label, parent=None):
    obj = doc.addObject('App::DocumentObjectGroup', name)
    obj.Label = label
    if parent:
        parent.addObject(obj)
    return obj


def metadata(doc, name, label, data):
    obj = doc.addObject('App::FeaturePython', name)
    obj.Label = label
    for key, value in data.items():
        obj.addProperty('App::PropertyString', key, 'Specification')
        setattr(obj, key, str(value))
    return obj


def save_doc(doc, filename):
    doc.recompute()
    invalid = []
    shapes = []
    for obj in doc.Objects:
        shape = getattr(obj, 'Shape', None)
        if shape is not None and not shape.isNull() and shape.Volume > 0:
            shapes.append(obj)
            if not shape.isValid():
                invalid.append(obj.Name)
    doc.saveAs(str(OUT / filename))
    boxes = [o.Shape.BoundBox for o in shapes]
    bounds = None
    if boxes:
        bounds = [min(b.XMin for b in boxes), min(b.YMin for b in boxes), min(b.ZMin for b in boxes),
                  max(b.XMax for b in boxes), max(b.YMax for b in boxes), max(b.ZMax for b in boxes)]
    return {'file': filename, 'shape_objects': len(shapes), 'invalid_shapes': invalid, 'bounds': bounds}


def build_board():
    name = 'ITX200_REBUILT_MAINBOARD'
    close_doc(name)
    doc = App.newDocument(name)
    root = group(doc, 'Mainboard', 'X570 I AORUS PRO WIFI | rebuilt board without standoffs')
    pcb = feature(doc, 'PCB', '170 x 170 x 1.6 mm sharp-corner PCB', Part.makeBox(170, 170, 1.6), 'pcb', root)
    # AM4 socket and retention hardware are part of the board assembly model.
    socket = group(doc, 'AM4Socket', 'AM4 socket and retention rails', root)
    feature(doc, 'SocketBody', 'AM4 socket body 44 x 42 mm', Part.makeBox(44, 42, 4.0, V(64, 52, 1.6)), 'black', socket)
    feature(doc, 'SocketLid', 'AM4 socket lid', Part.makeBox(42, 40, 0.8, V(65, 53, 5.6)), 'silver', socket)
    for x, y, w, d in [(59, 48, 54, 4), (59, 94, 54, 4)]:
        feature(doc, 'RetentionRail_%s_%s' % (x, y), 'AM4 retention rail', Part.makeBox(w, d, 3.0, V(x, y, 2.0)), 'black', socket)
    # A DDR4 DIMM has 144 contact positions on each face, 288 total per slot.
    # The centre key separates the two 144-position contact banks.
    dimm = group(doc, 'DDR4Slots', 'Two DDR4 DIMM slots, 288 contacts each', root)
    for slot, x in enumerate((145.0, 158.0), 1):
        slot_length = 133.35
        slot_y = 17.0
        rail = Part.makeBox(4.2, slot_length, 12.0, V(x, slot_y, 1.6))
        rail = rail.fuse(Part.makeBox(4.2, slot_length, 12.0, V(x + 5.0, slot_y, 1.6)))
        # Visible central key opening in the guide and contact bed.
        rail = rail.cut(Part.makeBox(12.0, 5.0, 8.0, V(x - 1.0, slot_y + 64.175, 4.0)))
        feature(doc, 'DDR4Slot%d' % slot, 'DDR4_A%d slot 288 contacts' % slot, rail, 'black', dimm)
        contacts = []
        pitch = 0.88
        first_y = slot_y + 1.0
        for i in range(144):
            if i < 72:
                y = first_y + i * pitch
            else:
                y = slot_y + 69.0 + (i - 72) * pitch
            contacts.append(Part.makeBox(0.42, 0.62, 1.0, V(x + 4.35, y, 5.0)))
            contacts.append(Part.makeBox(0.42, 0.62, 1.0, V(x + 4.35, y, 7.0)))
        feature(doc, 'DDR4Contacts%d' % slot, 'DDR4_A%d | 144 front + 144 rear contacts' % slot, Part.makeCompound(contacts), 'gold', dimm)
        for y in (slot_y, slot_y + slot_length - 5):
            feature(doc, 'DDR4Latch_%d_%d' % (slot, y), 'DDR4 latch', Part.makeBox(3.0, 5.0, 15.0, V(x + 0.6, y, 1.6)), 'black', dimm)
    # PCIe slot and board armor.
    pcie = group(doc, 'PCIe', 'PCIe 4.0 x16 reinforced slot', root)
    feature(doc, 'PCIeSlot', 'PCIe x16 slot', Part.makeBox(12, 103, 12, V(20, 28, 2)), 'black', pcie)
    feature(doc, 'PCIeMetalShield', 'PCIe metal reinforcement', Part.makeBox(1.0, 97, 10, V(19.5, 31, 3)), 'silver', pcie)
    armor = group(doc, 'BoardArmor', 'VRM, PCH and M.2 motherboard armor', root)
    feature(doc, 'VRMArmor', 'VRM heatsink armor', Part.makeBox(28, 72, 9, V(23, 94, 7)), 'black', armor)
    feature(doc, 'PCHArmor', 'PCH and M.2 shield', Part.makeBox(36, 52, 6, V(112, 67, 8)), 'black', armor)
    feature(doc, 'PCHFanHub', 'PCH chipset fan hub', Part.makeCylinder(9, 2.2, V(130, 87, 14)), 'black', armor)
    for angle in range(0, 360, 60):
        x = 130 + 8 * math.cos(math.radians(angle)); y = 87 + 8 * math.sin(math.radians(angle))
        feature(doc, 'PCHFanBlade_%d' % angle, 'PCH fan blade', Part.makeBox(7, 1.4, 0.6, V(x - 3.5, y - 0.7, 16)), 'silver', armor)
    # Rear and edge interface blocks are schematic solids with clear labels.
    io = group(doc, 'Interfaces', 'Power and storage interfaces', root)
    feature(doc, 'ATX24', 'ATX 24-pin header', Part.makeBox(10, 34, 11, V(158, 140, 2)), 'black', io)
    feature(doc, 'EPS8', 'CPU EPS 8-pin header', Part.makeBox(10, 18, 11, V(26, 151, 2)), 'black', io)
    for i in range(4):
        feature(doc, 'SATA_%d' % i, 'SATA3_%d connector' % i, Part.makeBox(8, 5, 7, V(154, 104 + i * 8, 2)), 'black', io)
    metadata(doc, 'BoardNotes', 'REBUILT BOARD NOTES', {
        'OfficialDimensions': '170 x 170 x 1.6 mm Mini-ITX envelope',
        'Memory': 'Two DDR4 DIMM slots, 288 contacts per slot',
        'Mounting': 'Standoffs and motherboard screws intentionally excluded',
        'Sources': 'references/board/board_key_dimensions.csv; references/board/board_interface_map.md',
    })
    return doc, save_doc(doc, 'ITX200_REBUILT_MAINBOARD.FCStd')


def build_cpu():
    name = 'ITX200_REBUILT_CPU'
    close_doc(name)
    doc = App.newDocument(name)
    root = group(doc, 'CPU', 'AMD Ryzen 7 5800X AM4 package | rebuilt')
    pcb = feature(doc, 'CPU_PCB', 'AM4 CPU PCB 40 x 40 mm sharp corners', Part.makeBox(40, 40, 1.1), 'green', root)
    ihs = feature(doc, 'IHS', 'Ryzen 7 5800X heat spreader', Part.makeBox(39.6, 39.6, 2.6, V(0.2, 0.2, 1.1)), 'silver', root)
    # 1331 contacts arranged in a 37 x 36 grid with one corner removed.
    pins = []
    for row in range(37):
        for col in range(36):
            if row == 0 and col == 0:
                continue
            x = 1.7 + col * 1.02
            y = 1.7 + row * 1.02
            pins.append(Part.makeCylinder(0.20, 0.45, V(x, y, -0.45)))
    feature(doc, 'AM4PGA1331', 'AM4 PGA contact array | 1331 pins', Part.makeCompound(pins), 'gold', root)
    triangle = Part.Face(Part.makePolygon([V(3, 35, 3.75), V(7, 35, 3.75), V(3, 31, 3.75), V(3, 35, 3.75)])).extrude(V(0, 0, 0.18))
    feature(doc, 'GoldenTriangle', 'AM4 pin 1 golden triangle', triangle, 'gold', root)
    # Compact 5x7 raised glyphs provide a legible engraved-style lid identifier.
    glyphs = {
        'R': ('11110','10001','10001','11110','10100','10010','10001'),
        'Y': ('10001','10001','01010','00100','00100','00100','00100'),
        'Z': ('11111','00010','00100','00100','01000','10000','11111'),
        'E': ('11111','10000','10000','11110','10000','10000','11111'),
        'N': ('10001','11001','11001','10101','10011','10011','10001'),
        '7': ('11111','00001','00010','00100','01000','01000','01000'),
        '5': ('11111','10000','10000','11110','00001','10001','01110'),
        '8': ('01110','10001','10001','01110','10001','10001','01110'),
        '0': ('01110','10001','10011','10101','11001','10001','01110'),
        'X': ('10001','10001','01010','00100','01010','10001','10001'),
    }
    marks = []
    pixel = 0.46
    for line, baseline in [('RYZEN 7', 23.8), ('5800X', 16.7)]:
        cursor = 8.0
        for char in line:
            if char == ' ':
                cursor += pixel * 3
                continue
            for row, bits in enumerate(glyphs[char]):
                for column, bit in enumerate(bits):
                    if bit == '1':
                        marks.append(Part.makeBox(pixel * 0.82, pixel * 0.82, 0.08,
                                                  V(cursor + column * pixel,
                                                    baseline - row * pixel, 3.72)))
            cursor += pixel * 6
    feature(doc, 'RyzenMark', 'RYZEN 7 5800X lid lettering | stroke reconstruction', Part.makeCompound(marks), 'white', root)
    metadata(doc, 'CPUNotes', 'REBUILT CPU NOTES', {
        'Package': 'AMD Ryzen 7 5800X AM4',
        'Contacts': '1331 modeled gold pins, 0.45 mm exposed length. Pin count is AM4; exposed length is photo-derived.',
        'Sources': 'https://www.amd.com/en/products/processors/desktops/ryzen/5000-series/amd-ryzen-7-5800x.html; https://www.fit-foxconn.com/w73/fit/image/Products/Spec/Spec/PZ1331A-51ZZ0-1H_20181218103237.pdf',
        'Evidence': 'references/board/board_sources.md and user CPU reference image',
        'Assumptions': 'Pin pitch and raised text strokes are reconstructed from AM4 package geometry and photo evidence',
    })
    return doc, save_doc(doc, 'ITX200_REBUILT_CPU_RYZEN7_5800X.FCStd')


def build_memory():
    name = 'ITX200_REBUILT_MEMORY'
    close_doc(name)
    doc = App.newDocument(name)
    root = group(doc, 'MemoryKit', 'Kingston FURY Beast DDR4-3200 | 2 x 8 GB')
    for module, x in enumerate((0, 13.2), 1):
        part = group(doc, 'DIMM%d' % module, 'DDR4 UDIMM %d' % module, root)
        # Kingston document 4809940B specifies 133.35 x 34 x 7.2 mm.
        feature(doc, 'DIMMPCB%d' % module, 'Kingston FURY Beast PCB | 8 GB', Part.makeBox(1.2, 133.35, 34.0, V(x + 3.0, 0, 0)), 'green', part)
        heat = Part.makeBox(3.0, 133.35, 34.0, V(x, 0, 0)).fuse(
            Part.makeBox(3.0, 133.35, 34.0, V(x + 4.2, 0, 0)))
        feature(doc, 'Heatspreader%d' % module, 'Kingston FURY Beast heatspreader | H34 x T7.2', heat, 'black', part)
        contacts = []
        pitch = 0.90
        for i in range(144):
            y = 2.0 + i * pitch
            contacts.append(Part.makeBox(0.08, 0.62, 3.35, V(x + 2.92, y, 0)))
            contacts.append(Part.makeBox(0.08, 0.62, 3.35, V(x + 4.20, y, 0)))
        feature(doc, 'DIMMContacts%d' % module, 'DDR4 edge contacts | 288', Part.makeCompound(contacts), 'gold', part)
        for y in (14, 42, 70, 98, 116):
            feature(doc, 'DRAM%d_%d' % (module, y), 'DRAM package', Part.makeBox(1.8, 12, 8, V(x + 0.7, y, 9)), 'dark', part)
    metadata(doc, 'MemoryNotes', 'REBUILT MEMORY NOTES', {
            'Type': 'Kingston FURY Beast DDR4-3200 CL16 desktop UDIMM',
        'Modules': '2 independent modules',
        'Contacts': '288 edge contacts per module',
            'SelectedKit': '2 x 8 GB, Kingston KF432C16BB/8 (single module reference)',
            'Dimensions': '133.35 x 34 x 7.2 mm per module, 288-pin DDR4 UDIMM',
            'SourceURL': 'https://www.kingston.com/datasheets/KF432C16BB_8.pdf',
            'SourceDrawing': 'Kingston document 4809940B, pages 1-2. Official module height 34 mm, thickness 7.2 mm, length 133.35 mm, 288-pin.',
            'Assumptions': 'Internal PCB thickness and DRAM package positions are visual reconstructions. Module envelope follows Kingston drawing.',
    })
    return doc, save_doc(doc, 'ITX200_REBUILT_DDR4_MEMORY.FCStd')


def build_m2():
    name = 'ITX200_REBUILT_M2'
    close_doc(name)
    doc = App.newDocument(name)
    root = group(doc, 'M2_2280', 'Samsung PM9A1 1TB M.2 2280 NVMe | rebuilt')
    # Samsung PM9A1 1 TB reference, MZVL21T0HCLR-00B00, single-sided 2280 module.
    feature(doc, 'M2PCB', 'Samsung PM9A1 PCB | MZVL21T0HCLR-00B00', Part.makeBox(22.15, 80.15, 1.2), 'green', root)
    m2_cover = feature(doc, 'M2Heatsink', 'PM9A1 label / controller cover', Part.makeBox(21.5, 68, 1.17, V(0.3, 6, 1.2)), 'black', root, visible=False)
    # Thin label face remains inside the sourced 2.38 mm total height.
    feature(doc, 'PM9A1Label', 'PM9A1 top label face | SKU reference', Part.makeBox(20.8, 64, 0.01, V(0.65, 8, 2.37)), 'white', root)
    feature(doc, 'M2Key', 'M.2 M-key connector edge', Part.makeBox(5, 3, 0.8, V(8.575, 0, 1.2)), 'gold', root)
    feature(doc, 'Controller', 'Samsung Elpis controller | reconstructed from PM9A1 component photo', Part.makeBox(8, 8, 0.8, V(7, 5, 1.2)), 'dark', root)
    feature(doc, 'DRAM', 'Samsung LPDDR4 DRAM | reconstructed from PM9A1 component photo', Part.makeBox(8, 8, 0.8, V(7, 17, 1.2)), 'dark', root)
    feature(doc, 'NAND_1', 'Samsung V-NAND package 1 | reconstructed', Part.makeBox(16, 8, 0.8, V(3, 33, 1.2)), 'dark', root)
    feature(doc, 'NAND_2', 'Samsung V-NAND package 2 | reconstructed', Part.makeBox(16, 8, 0.8, V(3, 48, 1.2)), 'dark', root)
    # Representative passives are separate so their placement can be refined.
    for i, (x, y) in enumerate(((3, 5), (17, 5), (3, 17), (17, 17), (3, 63), (17, 63))):
        feature(doc, 'Passive_%d' % i, 'PM9A1 passive component | reconstructed', Part.makeBox(2.5, 2.0, 0.4, V(x, y, 1.2)), 'silver', root)
    metadata(doc, 'M2Notes', 'REBUILT M.2 NOTES', {
        'Format': 'Samsung PM9A1 1TB M.2 2280, MZVL21T0HCLR-00B00',
        'Key': 'M-key NVMe edge connector',
        'Capacity': '1 TB, selected because public technical references list the complete 1 TB module details',
        'Dimensions': '80.15 x 22.15 x 2.38 mm, M.2 2280-S3-M, M-key, single-sided',
        'SourceURL': 'https://drivesolutions.com/mzvl21t0hclr-00b00-samsung-pm9a1-1tb-nvme-2280-ssd-127291.html',
        'SourceNote': 'PM9A1 product reference names the exact Samsung SKU and dimensions. Samsung family page: https://semiconductor.samsung.com/ssd/pc-ssd/pm9a1/',
        'Assumptions': 'PM9A1 label and controller/DRAM/two V-NAND/passive layout are reconstructed from user-supplied PM9A1 reference photos. The photos are visual references and do not prove the photographed board is the exact MZVL21T0HCLR-00B00 SKU.',
    })
    return doc, save_doc(doc, 'ITX200_REBUILT_M2_2280.FCStd')


board_doc, board_report = build_board()
cpu_doc, cpu_report = build_cpu()
memory_doc, memory_report = build_memory()
m2_doc, m2_report = build_m2()
board_report.update({
    'mounting_hardware_present': any('Standoff' in o.Name or 'Screw' in o.Name for o in board_doc.Objects),
    'dimm_contact_solids': [len(board_doc.getObject('DDR4Contacts1').Shape.Solids), len(board_doc.getObject('DDR4Contacts2').Shape.Solids)],
})
cpu_report.update({'package_mm': [40.0, 40.0], 'pga_pin_count': 1331, 'lid_text': 'RYZEN 7 5800X', 'golden_triangle': True})
memory_report.update({'sku': 'KF432C16BB/8', 'module_mm': [133.35, 34.0, 7.2], 'contacts_per_module': 288})
m2_report.update({'sku': 'MZVL21T0HCLR-00B00', 'capacity': '1 TB', 'module_mm': [80.15, 22.15, 2.38], 'connector': 'M-key', 'sidedness': 'single-sided reference'})
reports = [board_report, cpu_report, memory_report, m2_report]
(REPORT_DIR / 'rebuild_manifest.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(reports, ensure_ascii=False, indent=2))
