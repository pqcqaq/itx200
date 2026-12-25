"""ITX200 front fittings, in the unmirrored frame coordinates (millimetres)."""

UZ = 21.0
SETBACK = 0.4
LAND = 10.2 + SETBACK


def turned(x, y, z, profile):
    """Revolve a radial/axial section about the front-panel normal."""
    points = [V(x+r, y+dy, z) for r, dy in profile]
    wire = Part.makePolygon(points + [points[0]])
    return Part.Face(wire).revolve(V(x, y, z), Y, 360)


def front_panel(frame, wall):
    global keyX, ports, inside
    keyX = W - 44
    ports = (W - 26, W - 13)
    inside = D - wall
    params = doc.Dimensions
    for name, value, hint in [
            ('KeyHole', 12.2, '按钮 Ø12，直径留量 0.2'),
            ('InsertDia', 4.0, 'M3 热熔盲孔，按铜螺母实物调整'),
            ('PortWidth', 14.0, 'USB-A 前窗宽度'),
            ('PortHeight', 6.5, 'USB-A 前窗高度')]:
        params.addProperty('App::PropertyLength', name, '05  Front', hint)
        setattr(params, name, value)
    b = D - LAND
    bosses, pilots, windows = [], [], []
    for x in ports:
        blank = block('Port', 'USB-A 前窗毛坯', x-3.25, inside-1, UZ-7,
                      'PortHeight', wall+2, 'PortWidth')
        blank.setExpression('Placement.Base.x', f'{x} mm - Dimensions.PortHeight / 2')
        blank.setExpression('Placement.Base.z', f'{UZ} mm - Dimensions.PortWidth / 2')
        window = doc.addObject('Part::Fillet', 'PortRadius')
        window.Label = '插口圆角 R0.7'
        window.Base = blank
        window.Edges = [(i, .7, .7) for i in (2, 4, 6, 8)]
        window.Visibility = False
        windows.append(window)
        for sign in (-1, 1):
            z = UZ + sign * 11
            # The original boss was a turned cylinder.  A rounded rectangular
            # bridge is easier to print, resists rotation and leaves a flat
            # bearing surface for the USB ear and heat-set insert.
            boss = box(x-4.65, b-.35, z-4.25, 9.3, LAND-wall+.95, 8.5)
            boss = rounded(boss, .72, 'y')
            # Add a shallow side key so the support cannot twist in its seat.
            key_side = x-5.05 if sign < 0 else x+4.65
            key = box(key_side, b+.55, z-2.0, .4, LAND-wall-1.2, 4.0)
            boss = boss.fuse(key)
            bosses.append(boss)
            pilots.append(drill('InsertBore', '热熔孔 · 深 6.7', x, b-1, z, 'InsertDia', 7.7, Y))
    frame = join('FrontStandoffs', '双 USB · 圆角矩形防转加强座', [
        frame, feature('Pillars', '四座 · 9.3 × 8.5 · 防转平面 · 孔距 22 / 排距 13', Part.makeCompound(bosses))])
    frame = subtract('BlindHoles', 'M3 热熔盲孔 · 内侧装入', frame, pilots)
    frame = subtract('PortCut', '双 USB-A · 窗口内沉 0.4', frame, windows)
    seat = drill('Seat', '按钮沉台', keyX, D-.6, UZ, 7.1, 1.6, Y)
    frame = subtract('KeySeat', '法兰沉座 Ø14.2 × 0.6', frame, [seat])
    bore = drill('Key', '平头开关', keyX, inside-1, UZ, 'KeyHole', wall+2, Y)
    return subtract('KeyBore', '按钮安装孔', frame, [bore])


def hexbody(x, y, z, af, h):
    r = af/math.sqrt(3)
    return prism([(x+r*cos(pi/6+k*pi/3), y, z+r*sin(pi/6+k*pi/3)) for k in range(6)], Y*h)


def button():
    g = group('PowerKey', '08   Ø12 平头自复位 · 无灯')
    x, z = keyX, UZ
    y = D-.6
    face = y+1.6
    bezel = turned(x, y, z, [(4.78, 0), (6.78, 0), (6.9, .12), (6.9, .32),
                              (5.78, 1.32), (5.61, 1.39), (4.91, 1.39), (4.78, 1.26)])
    item(g, 'ButtonRing', 'Ø13.8 车削面圈', bezel, metal, True)
    seal = turned(x, y, z, [(4.55, 0), (4.78, 0), (4.78, 1.15), (4.55, 1.15)])
    item(g, 'ButtonSeal', '按帽防尘环', seal, dark)
    cap = turned(x, y, z, [(0, 0), (4.55, 0), (4.55, 1.39), (4.34, 1.6), (0, 1.6)])
    item(g, 'ButtonCap', 'Ø9.1 按帽 · 总长 20.6', cap, (205, 211, 216), True)
    # Cosmetic thread section. The supplier gives only the major diameter and length.
    profile = [(0, 0), (5.95, 0), (5.95, -.3)]
    for i in range(10):
        profile.extend([(5.65, -.6-i), (5.65, -.81-i), (5.95, -1.1-i), (5.95, -1.3-i)])
    profile.extend([(5.85, -10.5), (5.85, -12.55), (5.5, -13.5), (0, -13.5)])
    item(g, 'KeyBarrel', '开关螺纹段 10.3 · 牙形示意', turned(x, y, z, profile), nickel)
    nut = hexbody(x, inside-2.3, z, 14, 2.3)
    nut = nut.makeChamfer(.22, [e for e in nut.Edges if abs(e.tangentAt(0).y) < .01])
    item(g, 'KeyNut', '六角薄螺母 · 对边估计 14', nut.cut(cyl(x, inside-3, z, 6, 4, Y)), metal, True)
    base = turned(x, face-16.6, z, [(0, 0), (4.94, 0), (5.16, .22), (5.16, 1.5), (0, 1.5)])
    base = base.cut(box(x-2, face-17, z-.65, 4, .7, 1.3))
    item(g, 'Insulator', '绝缘底座', base, ivory)
    tabs = []
    for zz in (z-3.6, z+3.6):
        tag = rounded(box(x-.27, face-20.6, zz-1, .54, 4, 2), .73, 'x',
                      where=lambda p: p.y < face-20)
        tabs.append(tag.cut(cyl(x-1, face-19.3, zz, .53, 2, X)))
    item(g, 'Tabs', '4 mm 焊片 · 穿线孔', tabs, metal, True)
    return g


def usb_fastener(x, b, z):
    # The nominal installed envelope is shown after heat setting.
    sleeve = turned(x, b, z, [(1.5, 0), (1.86, 0), (1.86, .6), (1.69, .82),
                               (1.69, 4.92), (1.86, 5.13), (1.86, 5.46), (1.62, 5.7), (1.5, 5.7)])
    for offset, phase in ((.65, 0), (3.05, .5)):
        ridges = []
        for i in range(48):
            r = 1.99 if i % 2 else 1.82
            theta = pi * (i+phase) / 24
            ridges.append((x+r*cos(theta), b+offset, z+r*sin(theta)))
        knurl = prism(ridges, 2*Y).cut(cyl(x, b-.1, z, 1.69, 6, Y))
        sleeve = sleeve.fuse(knurl)
    screw = turned(x, b-5.5, z, [(0, -1.9), (1.72, -1.9), (2.17, -1.77),
                                  (2.43, -1.45), (2.5, -1.15), (2.5, 0), (1.47, 0),
                                  (1.47, 9.73), (1.2, 10), (0, 10)])
    cross = box(x-.35, b-8, z-1.68, .7, 1.63, 3.36).fuse(box(x-1.68, b-8, z-.35, 3.36, 1.63, .7))
    return sleeve.removeSplitter(), screw.cut(cross).removeSplitter()


def front_usb():
    g = group('USBFront', '09   前置 USB 3.0 · 双独立耳板')
    hardware = group('Inserts', '10   M3 热熔铜螺母与十字小盘头螺钉')
    blue = (38, 99, 191)
    z = UZ
    b = D-LAND
    nuts, bolts = [], []
    for x, name in zip(ports, ('上', '下')):
        flange = rounded(box(x-5.25, b-5.5, z-14.3, 10.5, 5.5, 28.6), 1.75, 'y')
        for zz in (z-11, z+11):
            flange = flange.cut(cyl(x, b-6, zz, 1.75, 7, Y))
            flange = flange.cut(cyl(x, b-2, zz, 3.0, 2.1, Y))
            sleeve, screw = usb_fastener(x, b, zz)
            nuts.append(sleeve)
            bolts.append(screw)
        body = rounded(box(x-5.25, b-16.5, z-8.285, 10.5, 11, 16.57), 1.5, 'y')
        body = body.makeFillet(1.45, [e for e in body.Edges if abs(e.CenterOfMass.y-(b-16.5)) < .01])
        title = rounded(box(x-5.55, b-14.1, z-3.8, .5, 11.7, 7.6), .98, 'x')
        boot = turned(x, b-21, z, [(0, 0), (4.04, 0), (4.25, .21), (4.25, 4.5), (0, 4.5)])
        boot = boot.cut(cyl(x-5, b-19, z, .6, 1.7, X))
        molded = flange.fuse(body).fuse(boot).removeSplitter().cut(title)
        item(g, 'USBBody', name+' · 包胶法兰 28.6 × 10.5 · 孔距 22', molded, blue, True)
        stamp = marking('USB3.0', 1.85, V(x-5.05, b-8.25, z), -Y, Z)
        stamp = stamp.mirror(V(x, b-8.25, z), Y)
        item(g, 'USBStamp', name+' · 注塑字样', stamp, (66, 131, 213))
        shell = rounded(box(x-2.85, b, z-6.6, 5.7, 10.2, 13.2), .45, 'y')
        shell = shell.cut(rounded(box(x-2.48, b+.4, z-6.23, 4.96, 11, 12.46), .25, 'y'))
        springs = []
        for zz in (z-3.5, z+3.5):
            slot = rounded(box(x-3, b+2.15, zz-1.32, 6.2, 6.9, 2.64), .35, 'x')
            shell = shell.cut(slot)
            for sign in (-1, 1):
                points = [(x+sign*r, b+dy, zz-.83) for r, dy in
                          [(2.51, 2.15), (2.78, 2.15), (2.78, 4), (2.35, 7.35),
                           (2.54, 8.62), (2.31, 8.62), (2.11, 7.35), (2.51, 4)]]
                springs.append(prism(points, Z*1.66))
        shell = shell.cut(rounded(box(x-.71, b+3.4, z-7, 1.42, 5.85, 14), .5))
        item(g, 'USBShield', name+' · 13.2 × 5.7 金属屏蔽壳', shell, (205, 213, 222), True)
        item(g, 'USBSprings', name+' · 弹性卡片', springs, metal)
        tongue = box(x-1.48, b+.4, z-5.62, 1.55, 9.1, 11.24)
        tongue = tongue.makeChamfer(.19, [e for e in tongue.Edges if abs(e.CenterOfMass.y-(b+9.5)) < .01])
        item(g, 'USBTongue', name+' · 蓝色舌片', tongue, (38, 120, 210))
        contacts = [box(x+.07, b+5.5, z-3.94+i*2.4, .12, 3.65, .68) for i in range(4)]
        contacts.extend(box(x+.07, b+1.8, z-4.26+2*i, .12, 2.9, .52) for i in range(5))
        item(g, 'USBContacts', name+' · 九触点', contacts, brass)
    item(hardware, 'Sleeves', 'M3 × 5.7 · 双滚花 · 热熔后外形示意', nuts, brass)
    item(hardware, 'Screws', 'M3 × 10 · 头径 Ø5', bolts, metal, True)
    return [g, hardware, front_leads()]


def front_cable(radius, points):
    curve = Part.BezierCurve()
    curve.setPoles([V(*p) for p in points])
    edge = curve.toShape()
    section = Part.Wire(Part.makeCircle(radius, edge.valueAt(0), edge.tangentAt(0)))
    return Part.Wire(edge).makePipeShell([section], True, False)


def front_leads():
    g = group('PanelLeads', '12   前置线束 · 插头与走线示意')
    blue = (49, 109, 202)
    plug = rounded(box(138.95, 168.95, 33.6, 20.3, 5.5, 7.35), .35)
    holes = [box(139.64+j*2, 170.24+i*2, 34.5, .92, .92, 7)
             for i in range(2) for j in range(10) if i+j]
    plug = plug.cut(Part.makeCompound(holes))
    plug = plug.fuse(box(147.46, 167.97, 33.6, 3.28, .98, 6.1))
    item(g, 'FUSBPlug', 'F_USB30 · 19 孔防呆插头', plug, (112, 160, 213))
    overmold = rounded(box(137.7, 167.65, 23, 22.8, 8.1, 10.6), 1.02)
    overmold = overmold.makeFillet(.55, [e for e in overmold.Edges if abs(e.CenterOfMass.z-23)<.01])
    overmold = overmold.cut(rounded(box(141.4, 175.53, 25.4, 15.4, .7, 5.9), .55, 'y'))
    item(g, 'USBOvermold', '19 针插头注塑护套 · 外形推定', overmold, blue, True)
    # Control points keep both bends outboard of the two DIMMs.
    routes = [
        [(174, 168.4, 21), (174, 156.09, 21), (171.33, 153.46, 7.67),
         (167.02, 157.26, 7.03), (165.35, 158.53, 1.79), (162.19, 163.75, -.84),
         (153.66, 169.63, 2.69), (143.9, 171.7, 12.37), (143.9, 171.7, 23)],
        [(187, 168.4, 21), (187, 156, 21), (181.63, 156.84, 12.29),
         (185.9, 156.27, 13.76), (182.08, 156.26, 11.93), (172.1, 152.63, 9.37),
         (193.29, 156.88, -2.76), (154.3, 171.7, -4.11), (154.3, 171.7, 23)]]
    for route, name in zip(routes, ('上', '下')):
        item(g, 'USBLead', name+' · Ø5 排线弯曲包络', front_cable(2.5, route), (48, 119, 213))
    pwr = rounded(box(91.34, 163.31, 27.7, 4.88, 2.34, 13.35), .2)
    for x in (92.51, 95.05):
        pwr = pwr.cut(box(x-.55, 163.93, 35.35, 1.1, 1.1, 6))
        pwr = pwr.cut(box(x-.55, 165.45, 30.6, 1.1, .42, 3.15))
    item(g, 'PowerPlug', 'F_PANEL · PW− / PW+', pwr, black, True)
    contacts = [box(x-.47, 165.45, 30.7, .94, .08, 2.95) for x in (92.51, 95.05)]
    item(g, 'PowerCrimps', '前置开关压接端子', contacts, nickel)
    for x, z, h, color in [(92.51, 17.4, 12, (34, 60, 122)), (95.05, 24.6, 18, (185, 48, 44))]:
        wire = front_cable(.68, [(150, 181.7, z), (135, 181.7, z), (114, 177, h),
                                 (x, 176, h), (x, 164.48, h), (x, 164.48, 27.7)])
        item(g, 'PowerLead', 'PW 开关线', wire, color)
        sleeve = cyl(150, 181.7, z, 1.03, 5.73, X)
        item(g, 'HeatShrink', '焊端热缩套', sleeve, dark)
        pin = cyl(155.73, 181.7, z, .49, .94, X)
        item(g, 'KeyWirePin', '焊线穿孔', pin, metal)
    return g
