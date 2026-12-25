# -*- coding: utf-8 -*-
"""Standalone IS-53-XT BLACK visual CAD reconstruction, in millimetres.

Run inside FreeCAD with exec(compile(open(path, encoding='utf-8').read(), path,
'exec'), {'__file__': path}).  The original ITX200 assembly is never accessed.
Dimensions absent from the manufacturer's public specification are reconstruction
values.  See ModelNotes in the resulting document for the distinction.
"""
from pathlib import Path
import math
import json
import FreeCAD as App
import Part
from FreeCAD import Vector as V

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'cad/components/ID_COOLING_IS_53_XT_BLACK.FCStd'
REPORT = ROOT / 'references/cooler/is-53-xt-black/geometry_validation.json'
NAME = 'ID_COOLING_IS_53_XT_BLACK'

BLACK = (0.12, 0.13, 0.15)
FIN = (0.20, 0.21, 0.23)
FRAME = (0.18, 0.19, 0.21)
RUBBER = (0.10, 0.105, 0.11)
NICKEL = (0.68, 0.70, 0.72)
COPPER = (0.65, 0.34, 0.19)


def rounded_box(x, y, z, width, depth, height, radius):
    shape = Part.makeBox(width - 2 * radius, depth, height, V(x + radius, y, z))
    shape = shape.fuse(Part.makeBox(width, depth - 2 * radius, height, V(x, y + radius, z)))
    for px, py in ((x + radius, y + radius), (x + width - radius, y + radius),
                   (x + radius, y + depth - radius), (x + width - radius, y + depth - radius)):
        shape = shape.fuse(Part.makeCylinder(radius, height, V(px, py, z)))
    return shape.removeSplitter()


def prism(points, direction):
    wire = Part.makePolygon([V(*p) for p in points] + [V(*points[0])])
    return Part.Face(wire).extrude(V(*direction))


def phillips_screw(x, y, z, length, head_radius=2.6, head_height=1.2, underside=False):
    """Pan head and visible cross drive, oriented toward +/-Z."""
    shaft = Part.makeCylinder(1.45, length, V(x, y, z))
    hz = z if underside else z + length - head_height
    head = Part.makeCylinder(head_radius, head_height, V(x, y, hz))
    cut_z = hz - 0.1 if underside else hz + head_height - 0.5
    cross = Part.makeBox(3.2, 0.65, 0.7, V(x - 1.6, y - 0.325, cut_z)).fuse(
        Part.makeBox(0.65, 3.2, 0.7, V(x - 0.325, y - 1.6, cut_z)))
    # Cut the recess after fusing the shaft, so the shaft cannot fill the drive.
    return head.fuse(shaft).cut(cross).removeSplitter()


def build():
    if NAME in App.listDocuments():
        raise RuntimeError('Close the existing standalone cooler document before rebuilding it')
    doc = App.newDocument(NAME)
    cooler = doc.addObject('App::Part', 'CoolerAssembly')
    cooler.Label = 'IS-53-XT BLACK | standalone cooler | 94 x 94 x 53 mm'
    groups = {}
    for name, label in (
        ('Fan', '01 | Noctua NF-A9x14 PWM | 92 x 92 x 14 fan'),
        ('FinStack', '02 | individually editable stamped fins and wrap'),
        ('Heatpipes', '03 | four continuous diameter 6 mm heatpipes'),
        ('CopperBase', '04 | copper base with silver contact surface'),
        ('Hardware', '05 | captive side brackets and spring screws'),
    ):
        groups[name] = doc.addObject('App::Part', name)
        groups[name].Label = label
        cooler.addObject(groups[name])
    for name, label in (
        ('Mount_AMD', 'OPTIONAL | AMD AM4 / AM5 rails, standoffs and thumb nuts'),
        ('Mount_Intel', 'OPTIONAL | Intel multi-socket rails and backplate'),
        ('ReferenceEnvelope', 'REFERENCE | nominal cooler envelope, hidden'),
    ):
        groups[name] = doc.addObject('App::Part', name)
        groups[name].Label = label

    def feature(name, label, shape, group, color=BLACK, basis='Photo-derived reconstruction'):
        obj = doc.addObject('Part::Feature', name)
        obj.Label = label
        obj.Shape = Part.makeCompound(shape) if isinstance(shape, list) else shape
        groups[group].addObject(obj)
        obj.addProperty('App::PropertyString', 'DimensionBasis', 'Model notes')
        obj.DimensionBasis = basis
        obj.ViewObject.ShapeColor = color
        obj.ViewObject.LineColor = (0.055, 0.055, 0.06)
        obj.ViewObject.DisplayMode = 'Flat Lines'
        obj.ViewObject.LineWidth = 0.6
        return obj

    # Genuine vertical fin sheets, each in an XZ plane.  At the side faces they
    # read as dense vertical lines, and through the fan they read as horizontal lines.
    count, pitch, thickness = 55, 1.64, 0.28
    for i in range(count):
        y = -44.42 + i * pitch
        profile = [(-46, y, 35.6), (46, y, 35.6), (46, y, 12),
                   (33, y, 12), (32, y, 6.4), (19, y, 6.4), (18, y, 11),
                   (-18, y, 11), (-19, y, 6.4), (-32, y, 6.4), (-33, y, 12), (-46, y, 12)]
        sheet = prism(profile, (0, thickness, 0))
        holes = [Part.makeCylinder(3.1, thickness + 0.2, V(x, y - 0.1, 25.6), V(0, 1, 0))
                 for x in (-13.5, -4.5, 4.5, 13.5)]
        sheet = sheet.cut(Part.makeCompound(holes))
        # The central tunnel at both side edges leaves access to the spring screws.
        if abs(y) < 5.3:
            sheet = sheet.cut(Part.makeCompound([
                Part.makeBox(14, thickness + 0.2, 21, V(-46.1, y - 0.1, 5.9)),
                Part.makeBox(14, thickness + 0.2, 21, V(32.1, y - 0.1, 5.9))]))
        # Tiny folded top and bottom lips make each fin visibly stamped.
        lips = [Part.makeBox(92, 0.55, 0.25, V(-46, y, 35.35))]
        sheet = sheet.fuse(Part.makeCompound(lips)).removeSplitter()
        obj = feature('Fin%02d' % (i + 1), 'Stamped aluminium fin %02d / 55' % (i + 1),
                      sheet, 'FinStack', FIN)
        obj.addProperty('App::PropertyLength', 'SheetThickness', 'Reconstruction')
        obj.SheetThickness = thickness
        obj.addProperty('App::PropertyLength', 'FinPitch', 'Reconstruction')
        obj.FinPitch = pitch

    # Two broad wrap panels.  Their bottom edge steps up near the corners and
    # their top has folded inboard tabs carrying the fan screws.
    for sign, suffix in ((-1, 'Left'), (1, 'Right')):
        x = -47 if sign < 0 else 46.3
        side = prism([(x, -47, 35.7), (x, 47, 35.7), (x, 47, 12),
                      (x, 35, 12), (x, 34, 6.1), (x, -34, 6.1),
                      (x, -35, 12), (x, -47, 12)], (0.7, 0, 0))
        # Slit/emboss along upper side wall, visible below the fan frame.
        slit = Part.makeBox(1, 58, 0.6, V(x - 0.1, -29, 32.7))
        side = side.cut(slit)
        for y in (-41.5, 41.5):
            tab_x = -46.3 if sign < 0 else 37
            tab = Part.makeBox(9.3, 9, 0.55, V(tab_x, y - 4.5, 35.45))
            tab = tab.cut(Part.makeCylinder(2.0, 1, V(sign * 41.5, y, 35.2)))
            side = side.fuse(tab)
        side.rotate(V(0,0,0),V(0,0,1),90)
        feature('Wrap' + suffix, 'Black folded sheet wrap | ' + suffix.lower(), side, 'FinStack')

    # Interlocking alignment strips on the two open fin edges, split for the
    # spring tunnel.  Small repeated slots show the sheet-metal construction.
    for sign in (-1, 1):
        x = sign * 46.15 - 0.15
        strip = Part.makeBox(0.30, 89.6, 3.0, V(x, -44.8, 21))
        strip = strip.cut(Part.makeBox(0.7, 11, 4, V(x - 0.1, -5.5, 20.5)))
        slots = [Part.makeBox(0.7, 0.55, 1.6, V(x - 0.1, -44 + i * pitch, 21.65))
                 for i in range(count) if abs(-44 + i * pitch) > 6]
        strip = strip.cut(Part.makeCompound(slots))
        feature('FinLockStrip' + str(sign).replace('-', 'M'), 'Stamped fin alignment strip', strip, 'FinStack', (0.29, 0.30, 0.32))

    # Four U heatpipes.  The circular swept profile runs smoothly around a true
    # semicircular bend.  Alternating return directions match the bottom photo.
    for i, x in enumerate((-13.5, -4.5, 4.5, 13.5)):
        sign = -1 if i % 2 else 1
        a, b = V(x, -sign * 34, 5.6), V(x, sign * 30, 5.6)
        c, d = V(x, sign * 30, 25.6), V(x, -sign * 37, 25.6)
        middle = V(x, sign * 40, 15.6)
        path = Part.Wire([Part.makeLine(a, b), Part.Arc(b, middle, c).toShape(), Part.makeLine(c, d)])
        profile = Part.Wire([Part.makeCircle(3.0, a, V(0, sign, 0))])
        pipe = path.makePipeShell([profile], True, False)
        feature('Heatpipe%02d' % (i + 1), 'Continuous U heatpipe %d | diameter 6 mm' % (i + 1), pipe,
                'Heatpipes', BLACK, 'Official 4 x diameter 6 mm; bend R10 and routing photo-derived')
        # Sealed flattened tips at the two visible ends.
        tips = [Part.makeSphere(2.92, a), Part.makeSphere(2.92, d)]
        feature('HeatpipeSeals%02d' % (i + 1), 'Heatpipe %d | sealed tips' % (i + 1), tips, 'Heatpipes')

    base = rounded_box(-25, -18, 0, 50, 36, 2.9, 1.5)
    contact = rounded_box(-24.9, -17.9, 0, 49.8, 35.8, 0.20, 1.4)
    # Four countersunk contact-plate seats expose individual cross-drive screws.
    seats = [Part.makeCylinder(2.6, 1.1, V(x, y, -0.1)) for x in (-21, 21) for y in (-14, 14)]
    base = base.cut(Part.makeCompound(seats))
    contact = contact.cut(Part.makeCompound(seats))
    feature('CopperColdPlate', 'Machined copper base | 50 x 36 x 2.9 mm', base, 'CopperBase', COPPER,
            'Official copper material; size 50 x 36 mm reconstructed from photos')
    feature('ContactFinish', 'Silver contact face | Z = 0 datum', contact, 'CopperBase', NICKEL,
            'Silver appearance observed in user images; coating composition and thickness unknown')
    for i, (x, y) in enumerate(((-21,-14),(-21,14),(21,-14),(21,14))):
        feature('BaseScrew%d' % (i+1), 'Contact plate Phillips screw %d' % (i+1),
                phillips_screw(x, y, 0.10, 2.0, 2.45, 0.7, True), 'CopperBase', NICKEL)
    # Black machined upper saddle captures the four bottom pipe runs.
    saddle = rounded_box(-24, -17.5, 2.9, 48, 35, 5.1, 1.1)
    grooves = [Part.makeCylinder(3.05, 36, V(x, -18, 5.6), V(0,1,0)) for x in (-13.5,-4.5,4.5,13.5)]
    saddle = saddle.cut(Part.makeCompound(grooves))
    feature('UpperBaseSaddle', 'Pipe capture saddle | four machined grooves', saddle, 'CopperBase')

    # Captive dog-leg pressure brackets and actual helical compression springs.
    for sign, suffix in ((-1, 'Left'), (1, 'Right')):
        x = sign * 35.5
        bracket = prism([(sign*24,-5.5,3), (sign*29,-5.5,3), (sign*30,-5.5,10),
                         (sign*41,-5.5,10), (sign*41,-5.5,12),
                         (sign*28,-5.5,12), (sign*27,-5.5,5), (sign*24,-5.5,5)], (0,11,0))
        bracket = bracket.cut(Part.makeCylinder(1.85, 5, V(x,0,9)))
        feature('PressureBracket' + suffix, 'Dog-leg spring bracket | ' + suffix.lower(), bracket, 'Hardware')
        feature('CaptiveScrew' + suffix, 'Captive side Phillips screw | ' + suffix.lower(),
                phillips_screw(x,0,6.0,18.3,3.2,1.8), 'Hardware', BLACK)
        helix = Part.makeHelix(1.75, 9.8, 2.4)
        profile = Part.Wire([Part.makeCircle(0.43, V(2.4,0,0), V(0,1,0))])
        spring = Part.Wire(helix.Edges).makePipeShell([profile], True, False)
        spring.translate(V(x,0,12.1))
        feature('CompressionSpring' + suffix, 'Helical compression spring | ' + suffix.lower(), spring, 'Hardware', NICKEL)
        washer = Part.makeCylinder(3.4,0.55,V(x,0,12)).cut(Part.makeCylinder(1.8,0.8,V(x,0,11.9)))
        feature('SpringWasher' + suffix, 'Spring seat washer', washer, 'Hardware', NICKEL)

    # NF-A9x14 envelope is kept inside the official 94 x 94 x 53 mm cooler package.
    frame_z, frame_h, pitch, hole_r = 38.0, 14.0, 41.25, 2.15
    frame_color, rotor_color, pad_color = (0.76,0.69,0.53), (0.31,0.17,0.105), (0.28,0.15,0.095)
    frame = rounded_box(-46,-46,frame_z,92,92,frame_h,2.0)
    bore = Part.makeCylinder(44.25,frame_h+0.4,V(0,0,frame_z-0.2))
    frame = frame.cut(bore)
    holes = [Part.makeCylinder(hole_r,frame_h+0.4,V(x,y,frame_z-0.2)) for x in (-pitch,pitch) for y in (-pitch,pitch)]
    frame = frame.cut(Part.makeCompound(holes))
    feature('FanMainFrame', 'Noctua beige frame | 92 x 92 x 14 mm', frame, 'Fan', frame_color,
            'Official NF-A9x14 envelope and 82.5 x 82.5 mm pitch; model clearance holes Ø4.3 mm')
    for z, suffix in ((frame_z+0.7,'Bottom'),(frame_z+frame_h-0.5,'Top')):
        flange = rounded_box(-46,-46,z,92,92,0.5,2.0).cut(Part.makeCylinder(44.5,1,V(0,0,z-0.1)))
        flange = flange.cut(Part.makeCompound(holes))
        feature('FanFlange'+suffix, 'Fan frame stepped flange | '+suffix.lower(), flange, 'Fan', (0.70,0.62,0.46))

    # Four anti-vibration pads follow the long triangular corner outline.
    for i, (sx, sy) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))):
        pts = [(sx*a,sy*b,frame_z+frame_h) for a,b in ((45,44),(44,45),(27,45),(26.7,43.7),
               (42.7,27.4),(44.8,27.6))]
        pad = prism(pts,(0,0,1.0))
        pad = pad.cut(Part.makeCylinder(3.3,1.2,V(sx*pitch,sy*pitch,frame_z+frame_h-0.1)))
        feature('CornerPad%d' % (i+1), 'Brown anti-vibration corner pad %d' % (i+1), pad,'Fan',pad_color)
        feature('FanScrew%d' % (i+1), 'Recessed fan Phillips screw %d' % (i+1),
                phillips_screw(sx*pitch,sy*pitch,frame_z,frame_h-0.1,2.8,1.1),'Fan',NICKEL)

    # Lower stator support arms and motor body are visible beneath the rotor.
    for i in range(4):
        a = math.radians(i*90+28)
        pts = []
        for r, da in ((11,-0.10),(42,-0.02),(43,0.05),(11,0.15)):
            pts.append((r*math.cos(a+da),r*math.sin(a+da),37.1))
        feature('StatorArm%d' % (i+1), 'Fan stator support arm %d' % (i+1),prism(pts,(0,0,1.4)),'Fan',frame_color)
    feature('FanMotor','Fan motor can',Part.makeCylinder(12.5,6,V(0,0,40.0)),'Fan',frame_color)
    hub = Part.makeCylinder(15.0,9.5,V(0,0,43.0))
    feature('RotorHub','Brown rotor hub | diameter 30 mm',hub,'Fan',rotor_color)

    # Four smooth loft sections create each broad swept, pitched blade.
    for i in range(7):
        angle = math.radians(i*360/7)
        sections = []
        for radius, lead, trail, zlead, ztrail in (
            (13.3,-35,0,42.8,49.4),(23,-34,9,41.9,50.0),
            (33,-22,18,41.4,50.1),(39.0,-7,23,42.6,49.6)):
            points = []
            for theta, z in ((lead,zlead),(trail,ztrail),(trail,ztrail+0.55),(lead,zlead+0.55)):
                tangent = radius * math.tan(math.radians(theta))
                points.append((radius*math.cos(angle)-tangent*math.sin(angle),
                               radius*math.sin(angle)+tangent*math.cos(angle),z))
            sections.append(Part.Wire(Part.makePolygon([V(*p) for p in points]+[V(*points[0])]).Edges))
        blade = Part.makeLoft(sections,True,False)
        feature('SweptBlade%d' % (i+1),'Brown swept fan blade %d / 7' % (i+1),blade,'Fan',rotor_color)

    cap = Part.makeCylinder(14.6,0.6,V(0,0,51.0))
    rim = Part.makeCylinder(14.7,0.18,V(0,0,51.55)).cut(Part.makeCylinder(14.2,0.4,V(0,0,51.45)))
    feature('HubCap','Brown fan hub cap',cap,'Fan',rotor_color)
    feature('HubRim','Thin beige hub perimeter',rim,'Fan',frame_color)
    pentagon_outer, pentagon_inner = [], []
    for j in range(5):
        a = math.radians(90+j*72)
        pentagon_outer.append((8.1*math.cos(a),8.1*math.sin(a),51.52))
        pentagon_inner.append((7.45*math.cos(a),7.45*math.sin(a),51.50))
    emblem = prism(pentagon_outer,(0,0,0.1)).cut(prism(pentagon_inner,(0,0,0.4)))
    feature('HubPentagonEmblem','Five-sided hub emblem outline',emblem,'Fan',frame_color)

    # Optional accessories are stored in organised groups and hidden on opening.
    # Their XY position is an exploded review layout, not a mounted assembly pose.
    for platform, rail_length, y_offset in (('Mount_AMD',64,72),('Mount_Intel',94,-72)):
        for index in range(2):
            y = y_offset + index*16
            half = rail_length/2
            rail = prism([(-half,y,0),(-half,y+7,0),(-half+5,y+12,0),
                 (half-5,y+12,0),(half,y+7,0),(half,y,0),(half-6,y,0),
                 (half-11,y+4,0),(-half+11,y+4,0),(-half+6,y,0)],(0,0,2))
            centers = [(-half+5,y+4),(half-5,y+4)]
            for x, yy in centers:
                rail = rail.cut(Part.makeCylinder(2,3,V(x,yy,-0.5)))
            for x in (-half/2, half/2):
                inset = rounded_box(x-6,y+5,1.5,12,4.5,0.8,1.5)
                rail = rail.cut(inset)
            rail = rail.cut(Part.makeCylinder(1.6,3,V(0,y+7,-0.5)))
            feature(platform+'Rail%d' % (index+1), platform.replace('Mount_','')+' shaped adapter rail %d' % (index+1),
                    rail,platform,BLACK,'Photographed accessory outline; all physical sizes and installation offsets assumed')
        for index in range(4):
            x,y = -25+index*16, y_offset+38
            spacer = Part.makeCylinder(3,9,V(x,y,0)).fuse(Part.makeCylinder(1.4,15,V(x,y,-3)))
            feature(platform+'Standoff%d' % (index+1),'Double-ended platform standoff',spacer,platform)
            nut = Part.makeCylinder(3.6,4,V(x,y+10,0)).cut(Part.makeCylinder(1.5,5,V(x,y+10,-0.5)))
            ribs = [Part.makeCylinder(0.18,3.6,V(x+3.5*math.cos(j*math.pi/12),y+10+3.5*math.sin(j*math.pi/12),0.2))
                    for j in range(24)]
            feature(platform+'ThumbNut%d' % (index+1),'Knurled thumb nut', [nut]+ribs, platform,NICKEL)

    # Intel X-shaped multi-socket backplate with central pad and relieved arms.
    back = rounded_box(61,-31,0,44,62,2,4)
    for sx in (-1,1):
        for sy in (-1,1):
            arm = prism([(83+sx*12,sy*17,0),(83+sx*40,sy*31,0),
                         (83+sx*45,sy*37,0),(83+sx*38,sy*44,0),
                         (83+sx*17,sy*30,0)],(0,0,2))
            back=back.fuse(arm)
    for sx in (-1,1):
        for sy in (-1,1):
            back=back.cut(Part.makeCylinder(2.2,3,V(83+sx*37.5,sy*37.5,-0.5)))
    feature('IntelXBackplate','Intel X backplate | visual accessory reconstruction',back,'Mount_Intel',FRAME)
    feature('BackplateInsulationPad','Backplate central insulating pad',rounded_box(70,-19,2,26,38,0.8,2),
            'Mount_Intel',RUBBER)

    envelope = feature('Nominal94x94x53','94 x 94 x 53 nominal reference envelope',
                       Part.makeBox(94,94,53,V(-47,-47,0)),'ReferenceEnvelope',(0.3,0.65,0.9),'Official outer dimensions')
    envelope.ViewObject.Transparency=88
    notes=doc.addObject('App::FeaturePython','ModelNotes')
    notes.Label='READ ME | measured specification and reconstruction assumptions'
    data={
        'OfficialSpecification':'94 x 94 x 53 mm cooler; Noctua NF-A9x14 PWM fan 92 x 92 x 14 mm, 82.5 x 82.5 mm mounting pitch; 4 x diameter 6 mm heatpipes; copper base; black coated aluminium fins; 120 W; 380 g',
        'Compatibility':'AMD AM4/AM5; Intel LGA1851/1700/1200/115X',
        'CoordinateSystem':'XY centred on fan; contact plane Z=0; fan Z=39 to 53 mm; accessories excluded',
        'PhotoDerived':'55 vertical stamped fins, 0.28 mm thickness, 1.64 mm pitch; stepped fin lower outline; Noctua NF-A9x14 fan 82.5 mm screw pitch; seven curved blades; 50 x 36 mm contact plate; R10 pipe bends',
        'AssumedDetails':'Blade pitch/profile, hub diameter 30 mm, wrap gauge 0.7 mm, mounting screws and spring wire, fin pipe bores, accessory rail dimensions and backplate offsets',
        'Purpose':'Editable visual and envelope review model, not a manufacturing drawing or thermal simulation; review before replacing existing cooler',
        'AccessoryPlacement':'AMD and Intel groups are exploded layouts, hidden by default; no AMD backplate is invented because the photo shows use of original platform hardware',
        'Sources':'User images reference_01 through reference_10; https://idcooling.com/product/detail?id=553; https://idcooling.com.cn/product/detail?id=355&name=IS-53-XT%20BLACK',
    }
    for key,value in data.items():
        notes.addProperty('App::PropertyString',key,'Evidence and assumptions')
        setattr(notes,key,value)
    doc.recompute()
    objects=[o for o in doc.Objects if o.TypeId=='Part::Feature' and hasattr(o,'Shape')]
    invalid=[o.Name for o in objects if o.Shape.isNull() or not o.Shape.isValid() or o.Shape.Volume<=0]
    assembly_shape=Part.makeCompound([o.Shape for o in cooler.OutListRecursive if o.TypeId=='Part::Feature'])
    bounds=assembly_shape.BoundBox
    limits=[bounds.XMin,bounds.YMin,bounds.ZMin,bounds.XMax,bounds.YMax,bounds.ZMax]
    envelope_pass=all(abs(a-b)<0.001 for a,b in zip(limits,[-47,-47,0,47,47,53]))
    blade_frame_overlap=sum(doc.getObject('SweptBlade%d' % i).Shape.common(doc.FanMainFrame.Shape).Volume
                            for i in range(1,8))
    blade_neighbour_overlap=sum(doc.getObject('SweptBlade%d' % i).Shape.common(
        doc.getObject('SweptBlade%d' % (i%7+1)).Shape).Volume for i in range(1,8))
    fan_bounds=doc.FanMainFrame.Shape.BoundBox
    fan_hole_centers=[(-pitch,-pitch),(pitch,-pitch),(-pitch,pitch),(pitch,pitch)]
    report={'document':NAME,'shape_objects':len(objects),'invalid_shapes':invalid,
            'nominal_bounds_mm':[-47,-47,0,47,47,53], 'assembly_bounds_mm':limits,
            'assembly_size_mm':[bounds.XLength,bounds.YLength,bounds.ZLength],
            'envelope_pass':envelope_pass,'fins':count,'fan_blades':7,'heatpipes':4,
            'fan_model':'Noctua NF-A9x14 PWM','fan_frame_bounds_mm':[fan_bounds.XMin,fan_bounds.YMin,fan_bounds.ZMin,fan_bounds.XMax,fan_bounds.YMax,fan_bounds.ZMax],
            'fan_frame_size_mm':[fan_bounds.XLength,fan_bounds.YLength,fan_bounds.ZLength],
            'fan_mounting_hole_pitch_mm':[2*pitch,2*pitch],'fan_mounting_hole_centers_mm':fan_hole_centers,
            'fan_mounting_hole_clearance_diameter_mm':2*hole_r,'fan_anti_vibration_pad_bounds_z_mm':[frame_z+frame_h,frame_z+frame_h+1.0],
            'fan_total_envelope_height_mm':15.0,'fan_top_clearance_to_cooler_envelope_mm':53.0-(frame_z+frame_h+1.0),
            'assembly_solids':len(assembly_shape.Solids),'accessories_excluded':True,
            'fan_blade_frame_overlap_mm3':blade_frame_overlap,
            'fan_neighbour_blade_overlap_mm3':blade_neighbour_overlap}
    notes.addProperty('App::PropertyString','GeometryValidation','Checks')
    notes.GeometryValidation=json.dumps(report)
    if invalid or not envelope_pass or blade_frame_overlap>0.001 or blade_neighbour_overlap>0.001:
        raise RuntimeError('Geometry validation failed: '+json.dumps(report))
    for group in ('Mount_AMD','Mount_Intel','ReferenceEnvelope'):
        groups[group].ViewObject.Visibility=False
    notes.ViewObject.Visibility=False
    doc.recompute()
    if App.GuiUp:
        import FreeCADGui as Gui
        Gui.activeDocument().activeView().viewAxonometric()
        Gui.activeDocument().activeView().fitAll()
    OUTPUT.parent.mkdir(parents=True,exist_ok=True)
    REPORT.parent.mkdir(parents=True,exist_ok=True)
    doc.saveAs(str(OUTPUT))
    if App.GuiUp:
        import FreeCADGui as Gui
        view=Gui.activeDocument().activeView()
        preview_dir=ROOT/'previews/fans/noctua/cooler'
        preview_dir.mkdir(parents=True,exist_ok=True)
        for view_name, method in (('isometric','viewAxonometric'),('front','viewFront'),('rear','viewRear'),('side','viewRight'),('top','viewTop')):
            getattr(view,method)(); view.fitAll(); view.redraw()
            view.saveImage(str(preview_dir/('%s.png'%view_name)),1400,1000,'Current')
        saved_visibility={obj.Name:obj.ViewObject.Visibility for obj in doc.Objects if hasattr(obj,'ViewObject')}
        for obj in doc.Objects:
            if obj.TypeId=='Part::Feature' and obj not in groups['Fan'].Group:
                obj.ViewObject.Visibility=False
        groups['Fan'].ViewObject.Visibility=True
        view.viewAxonometric(); view.fitAll(); view.redraw()
        view.saveImage(str(preview_dir/'fan_mount_closeup.png'),1400,1000,'Current')
        for obj in doc.Objects:
            if obj.Name in saved_visibility:
                obj.ViewObject.Visibility=saved_visibility[obj.Name]
        doc.recompute()
        doc.save()
    REPORT.write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2))
    print('Saved '+str(OUTPUT))
    return doc


if __name__=='__main__':
    build()
