def marking(label,ht,at,ux,uy,bold=False):
    font='C:/Windows/Fonts/'+('arialbi.ttf' if bold else 'arialbd.ttf')
    chars=Part.makeWireString(label,font,ht,0)
    glyphs=[Part.makeFace(w,'Part::FaceMakerBullseye').extrude(V(0,0,.045)) for w in chars if w]
    obj=Part.makeCompound(glyphs)
    center=obj.BoundBox.Center
    obj.translate(V(-center.x,-center.y,0))
    obj.Placement=App.Placement(at,App.Rotation(ux,uy,ux.cross(uy),'ZXY')).multiply(obj.Placement)
    return obj

def rear_io(g):
    base=delta+9
    def slot(v,u,l,w,y,depth,r=.25):
        return rounded(box(base+v-l/2,y,48.5-u-w/2,l,depth,w),r,'y')
    def ring(v,u,y,rad,h):
        return cyl(base+v,y,48.5-u,rad,h,Y)
    plate=slot(78.25,21.1,156.5,42.2,.36,1.04,1.15)
    cutouts=[]
    blackwell=[]
    trim=[]
    ink=[]
    pins=[]
    def label(text,v,u,size=1.22,italic=False):
        ink.append(marking(text,size,V(base+v,.307,48.5-u),-Z,-X,italic))
    label('AORUS',13,20.8,4.1,True)
    for v,u,text in [(24.9,6.7,'HDMI'),(24.4,17.8,'DP'),(47.7,6.3,'HDMI'),
                      (47.7,23.9,'USB3.0'),(69.75,7.2,'BIOS'),(71.9,7.2,'USB3.0'),(71.9,15.1,'USB3.0'),
                      (97.2,15.3,'Q-FLASH'),(99.35,14.3,'PLUS'),(104.5,6.2,'TYPE-C'),(102.7,6.2,'USB3.1'),
                      (104.5,15.1,'USB3.1'),(126.8,25,'WiFi'),(142.4,9.2,'MIC'),
                      (142.4,20.1,'LINE OUT'),(142.4,30.6,'LINE IN')]:
        label(text,v,u)
    # Network pictogram on the factory shield.
    for v,u in [(103.6,26.1),(106.5,24.1),(106.5,28.1)]:
        ink.append(slot(v,u,1.45,2.25,.307,.045,.1).cut(slot(v,u,1.1,1.9,.1,.3,.08)))
    ink.extend([box(base+105,.307,20.3,.22,.045,4.2),
                box(base+104.325,.307,22.3,.675,.045,.2),
                box(base+105.22,.307,20.3,.555,.045,.2),
                box(base+105.22,.307,24.3,.555,.045,.2)])
    # Rows of actual apertures, with separate guide tongues and metal cages.
    for v,u,kind in [(58.2,19.7,'Blue'),(58.2,28.1,'Blue'),(81,7.0,'BIOS'),(81,15.3,'Blue'),(115,14.9,'Gen2')]:
        cutouts.append(slot(v,u,14.1,6.65,0,2))
        shell=slot(v,u,13.6,6.15,.18,15.92)
        shell=shell.cut(slot(v,u,12.6,5.25,-1,12))
        blackwell.append(slot(v,u,12.58,5.22,10.75,.25))
        trim.append(shell)
        col={'Blue':(32,109,221),'BIOS':ivory,'Gen2':(200,43,51)}[kind]
        item(g,'Rear'+kind,'USB-A  ·  '+kind,slot(v,u+1.03,11.45,2.26,1.2,9.55),col)
        pins.extend(box(base+v-4.2+i*2.54,2,48.5-u+.1,.7,4.2,.13) for i in range(4))
        pins.extend(box(base+v-4.26+i*2,6.6,48.5-u+.1,.52,2.9,.13) for i in range(5))
    for v,u,name,length,width in [(36.1,6.9,'HDMI',15.5,5.9),(58.2,6.6,'HDMI',15.5,5.9),(36.1,17.7,'DP',17.3,6.3)]:
        a,b=length/2,width/2
        def port(off,y,h):
            c,d=a-off,b-off
            p=[(-c,-d),(c,-d),(c,d-1.6),(c-1.6,d)]
            p+=([(-c+1.6,d),(-c,d-1.6)] if name=='HDMI' else [(-c,d)])
            return prism([(base+v-i,y,48.5-u+j) for i,j in p],Y*h)
        cutouts.append(port(-.23,0,2))
        trim.append(port(0,.14,14.96).cut(port(.48,-.1,10.1)))
        blackwell.append(port(.49,9.8,.2))
        item(g,'DisplayTongue',name+' · 接口舌片',slot(v,u,length-4.4,1.32,1.75,8.05),graphite)
    cutouts.append(slot(115.2,6.4,11.7,6.1,0,2,.6))
    trim.append(slot(115.2,6.4,11.3,5.7,.23,14.87,.55).cut(slot(115.2,6.4,8.95,3.45,-.1,8.4,1.68)))
    blackwell.append(slot(115.2,6.4,8.92,3.42,8.1,.2,1.67))
    item(g,'USBCInsert','USB-C · 接口舌片',slot(115.2,6.4,6.9,.72,1.7,6.4,.3),graphite)
    cutouts.append(slot(115.3,26.1,14.9,12.2,0,2))
    jack=slot(115.3,26.1,14.5,11.8,.16,20.94)
    socket=slot(115.3,25.15,12.5,8.6,-1,14)
    step=slot(115.3,30,6,2.75,-1,14)
    trim.append(jack.cut(socket.fuse(step)))
    blackwell.append(slot(115.3,25.15,12.27,8.5,12.3,.7))
    pins.extend(box(base+111+i*1.02,5.6,26.8,.4,6.7,.25) for i in range(8))
    for u in (9.1,19.7,29.9):
        cutouts.append(ring(148,u,-.1,3.59,2))
        blackwell.append(ring(148,u,-.62,3.38,15.72).cut(ring(148,u,-1,1.86,13.4)))
        trim.append(ring(148,u,-.71,2.38,.09).cut(ring(148,u,-1,2.27,1)))
    for u in (20.3,30.1):
        cutouts.append(ring(133.1,u,-.1,4.35,2))
        x,z=base+133.1,48.5-u
        stem=ring(133.1,u,-7.3,2.92,16).cut(ring(133.1,u,-8,2.21,7))
        collar=hexbody(x,-1.7,z,7.35,2.9).cut(ring(133.1,u,-2,2.92,4))
        pins.extend([stem,collar,ring(133.1,u,-6.97,.45,5.97)])
        item(g,'Ceramic','天线绝缘体',ring(133.1,u,-6.88,2.2,5.88).cut(ring(133.1,u,-7,.47,7)),ivory)
    for v,u,r in [(92.3,3.2,1.52),(98,7,2.2)]:
        cutouts.append(ring(v,u,-.1,r+.25,2))
        blackwell.append(ring(v,u,.02,r,6))
    # Three diagonal bands, clipped to the shield and window boundaries.
    paths=[]
    for v,h in [(54.1,3.0),(58.5,2.55),(62.4,2.05),(65.8,1.1),(69.5,.45),(72.6,.24)]:
        reach=42 if v<60 else 31 if v<66 else 15 if v<70 else 6
        x=.815*reach
        paths.append(prism([(base+i,.31,48.5-j) for i,j in [(v,42.1),(v+h,42.1),(v+h+x,42.1-reach),(v+x,42.1-reach)]],Y*.05))
    dies=Part.makeCompound(cutouts)
    item(g,'Shield','AORUS  ·  一体 I/O 挡板',plate.cut(dies),(35,38,49),True)
    item(g,'RearStripes','斜纹',Part.makeCompound(paths).cut(dies),(159,162,170))
    item(g,'Legends','后面板丝印',ink,(194,198,202))
    board_space=box(base,6.1,43.4,157,30,10)
    item(g,'Cages','不锈钢端口外壳',Part.makeCompound(trim).cut(board_space),(142,149,151),True)
    item(g,'SocketFaces','音频座 / Q-Flash Plus / 插芯',Part.makeCompound(blackwell).cut(board_space),(13,15,20))
    item(g,'WiFi','双天线接口及连接器触点',pins,(219,169,76),True)


def pcie_connector(g):
    x=delta+172.5
    card=box(x-.8,51.2,31.4,1.6,84.6,6.5)
    card=card.cut(box(x-1,61.95,31.7,2,1.6,6.5))
    item(g,'RiserCard','PCIe x16  ·  缺口转接插头',card,(37,58,62))
    fingers=[]
    for x0 in (x-.86,x+.8):
        for start,count in [(51.35,11),(63.85,71)]:
            fingers.extend(box(x0,start+i,31.8,.06,.56,5.8) for i in range(count))
    item(g,'RiserPads','PCIe x16  ·  双面金手指',fingers,brass)


def board():
    g=group('Mainboard','03   X570 I AORUS PRO WIFI  ·  裸板与接线座')
    backgrp=group('BoardBack','03a  主板背板与 AM4 底架')
    vg=group('VRMArmor','03b  供电散热器与后 I/O 装甲')
    bg=group('PCHBaseSink','03c  X570 固定散热底座')
    pg=group('PCHArmor','03d  M.2 散热器与上盖')
    fg=group('PCHRotor','03e  PCH 风扇与 SYS_FAN2 线束')
    s=delta+10.5
    # Local u is right and v is down in the official board photograph.
    def part(u,v,h,w,l,t):
        return box(s+v,6.1+u,43.4-h-t,l,w,t)
    def pad(u,v,h,r,t):
        return cyl(s+v,6.1+u,43.4-h-t,r,t)
    def printmark(txt,u,v,h,size,italic=False):
        return marking(txt,size,V(s+v,6.1+u,43.355-h),Y,-X,italic)
    def outline(points,h,t):
        return prism([(s+v,6.1+u,43.4-h-t) for u,v in points],Z*t)
    mounting=[cyl(x,y,40,1.8,7) for x,y in mbholes]
    cpu=[(u,v) for u in (59.2,113.2) for v in (14.2,104.2)]
    raw=part(0,0,-1.6,170,170,1.6)
    item(g,'PCB','170 × 170 × 1.6  ·  四孔 PCB',raw.cut(Part.makeCompound(mounting+[pad(u,v,-2.4,2.07,4) for u,v in cpu])),(34,37,42),True)
    rings=[]
    posts=[]
    bolts=[]
    for x,y in mbholes:
        rings.append(cyl(x,y,43.3,3.55,.1).cut(cyl(x,y,43,1.8,1)))
        posts.append(hexbody(0,0,0,5.35,5))
        post=posts[-1]
        post.rotate(V(),X,90)
        post.translate(V(x,y,45))
        posts[-1]=post.cut(cyl(x,y,44,1.55,8))
        head=cyl(x,y,41.8,2.8,1.5)
        head=head.makeFillet(.68,[e for e in head.Edges if e.CenterOfMass.z<41.85])
        screw=head.cut(box(x-2,y-.35,41.5,4,.7,1.3).fuse(box(x-.35,y-2,41.5,.7,4,1.3)))
        bolts.append(screw.fuse(cyl(x,y,43.3,1.45,6.65)))
    item(g,'Standoffs','六角铜柱与焊盘',posts+rings,brass,True)
    item(g,'MountScrews','主板螺钉',bolts,metal,True)
    rear_io(group('RearIO','03f  原位后置端口与一体 I/O 挡板'))
    # AM4 socket, exposed PGA grid, latch and retention brackets.
    socket=rounded(part(65.1,37.2,0,42.2,44,4.3),.6)
    socket=socket.cut(part(79.8,52.8,3,12.8,12.8,3))
    item(g,'AM4','Socket AM4  ·  86.2 / 59.2',socket,(27,28,32),True)
    # A single perforated face avoids 1331 sequential Boolean operations.
    grid=[]
    for i in range(-19,20):
        for j in range(-19,20):
            if max(abs(i),abs(j))<=6 or abs(i)+abs(j)>36 or (i,j)==(-18,-18):
                continue
            if (j==-10 and i in (-4,-3,4,5)) or (j==10 and i in (-4,-3,3,4)):
                continue
            grid.append(Part.Wire(Part.makeCircle(.322,V(s+59.2+j,92.3+i,38.2),-Z)))
    def square_wire(w,l):
        return Part.makePolygon([V(s+59.2+j,92.3+i,38.2) for j,i in
            [(-l,-w),(l,-w),(l,w),(-l,w),(-l,-w)]])
    surface=Part.Face([square_wire(21,21.8),square_wire(6.4,6.4).reversed()]+grid)
    item(g,'PGA','AM4  ·  1,331 个触孔，1.00 mm 间距',surface.extrude(Z*.9),(117,119,124))
    item(g,'CenterCaps','AM4 中央电容阵列',[part(80.4+i*1.71,53.8+j*3.78,3,1.29,2.96,1.12) for i in range(7) for j in range(3)],metal)
    item(g,'SocketKey','AM4 PIN 1',outline([(65.3,37.5),(66.9,37.5),(65.3,39.1)],5.2,.055),ivory)
    jaw=part(107.3,37.2,0,8.4,44,5.55)
    for v in (42.6,56.8,71.0):
        jaw=jaw.cut(part(113.2,v,2,1.5,4.5,4))
    item(g,'Jaw','AM4 侧推座',jaw,(107,110,115),True)
    item(g,'JawText','插座标志',marking('SOCKET   AM4',1.75,V(s+59.2,116.7,37.805),X,Y),(81,83,89))
    latch=cyl(s+82.5,6.1+59,39,.76,54,Y)
    pin=cyl(s+80,6.1+112.24,39,.76,2.5,X)
    item(g,'Latch','压杆及锁扣',latch.fuse(pin).cut(jaw),metal,True)
    brackets=[]
    studs=[]
    for v in (14.2,104.2):
        beam=rounded(part(54,v-4.5,0,64.4,9,6),4.3)
        beam=beam.cut(part(65,v-3,3,42.4,6,6))
        for u in [59.2,113.2]:
            beam=beam.cut(pad(u,v,-.5,2.2,8))
            bolt=pad(u,v,6,3.27,1.85)
            bolt=bolt.makeFillet(.88,[e for e in bolt.Edges if e.CenterOfMass.z<35.6])
            drive=part(u-2.2,v-.4,6.85,4.4,.8,1.4).fuse(part(u-.4,v-2.2,6.85,.8,4.4,1.4))
            studs.append(bolt.cut(drive).fuse(pad(u,v,-4.4,1.75,10.4)))
        brackets.extend([beam,part(81.2,v-2.95,3,10,5.9,6.8),part(82,v-4,9.8,8.4,8,1.4)])
    item(g,'Retention','AM4 扣具  ·  54 × 90',brackets,black,True)
    item(g,'AM4Bolts','扣具螺钉',studs,metal,True)
    back=rounded(part(52,7,-2.92,68,103,1.32),4)
    back=back.cut(rounded(part(73.2,46.2,-5,26,26,4),1.4))
    back=back.cut(Part.makeCompound([pad(u,v,-5,2.15,4) for u,v in cpu]))
    for u in (63.6,108.8):
        rib=rounded(part(u-7,22,-5.32,14,75,2.4),6.95)
        rib=rib.makeFillet(1.95,[e for e in rib.Edges if e.CenterOfMass.z>48.6])
        back=back.fuse(rib.cut(rounded(part(u-1.65,29,-5.6,3.3,61,1.5),1.6)))
    item(backgrp,'BackPlate','AM4  ·  双压筋钢背板',back,(32,33,40),True)
    item(backgrp,'ThreadedBush','扣具螺纹套',[pad(u,v,-4.7,2.85,1.78).cut(pad(u,v,-5,1.8,3)) for u,v in cpu],nickel,True)
    item(g,'SocketRear','AM4 背面贴片电容',[part(76+i*2.4,52.3+j*3.4,-2.45,1.85,2.6,.85)
        for i in range(9) for j in range(5) if i not in (2,6) or j%2],(137,126,105))
    # Populate the bare board before creating the removable thermal stack.
    chips=[]
    for i in range(8):
        chips.append(part(30,27.1+i*8.55,0,6.2,6.3,1.6))
    chips.extend([part(50.4,119.2,0,12.7,12.7,1.25),part(71.8,123,0,5.2,5.2,1.3),
                  part(31.6,157.4,0,6.5,6.5,1.1),part(18.5,13.3,0,5.4,6.8,1.5),
                  part(78.3,3.2,0,6,5.6,1),part(147,146.5,0,5,5,1.5)])
    item(g,'Controllers','八相功率级 / ITE Super I/O / BIOS / ALC1220',chips,(27,28,33),True)
    item(g,'X570BGA','AMD X570  ·  BGA 基板及裸片',[part(93,126,0,22,22,1.25),part(98,131,1.25,12,12,.88)],(62,73,77),True)
    item(g,'Silicon','X570 芯片顶面',part(98.4,131.4,2.13,11.2,11.2,.045),(73,94,110))
    item(g,'Chokes','八相电感',[rounded(part(38.95,25.8+i*8.5,0,9.2,7.95,6.3),.45) for i in range(8)],(87,89,91),True)
    caps=[(i,152.2) for i in (136.9,143.8)]
    polymers=[32.8+i*7.25 for i in range(5)]
    item(g,'PolymerCaps','330 μF 供电贴片电容',[rounded(part(49.2,v-3.1,0,4.5,6.2,3.5),.25) for v in polymers],graphite,True)
    item(g,'Polarity','极性标记',[part(49.6,v-3,3.5,3.7,.68,.04) for v in polymers],metal)
    item(g,'Caps','固态电容',[pad(u,v,0,2.77,6.5) for u,v in caps],(46,46,49),True)
    item(g,'CapEnds','电容顶盖',[pad(u,v,6.5,2.56,.18) for u,v in caps],nickel)
    audiocaps=[(18.2,159.4),(18.2,165.9),(24.7,165.9)]
    item(g,'AudioCaps','音频电容',[pad(u,v,0,2.9,8) for u,v in audiocaps],(189,120,46),True)
    item(g,'AudioCapTops','音频电容顶盖',[pad(u,v,8,2.5,.15) for u,v in audiocaps],metal)
    item(g,'AuxPower','辅助供电电感',[part(123,1.3,0,11.8,9.3,5.6),part(43,1.3,0,11,7.2,5),part(95,109.6,0,6.3,5.5,4.6),part(105,109.6,0,6.3,5.5,4.6)],graphite,True)
    ceramics=[]
    ends=[]
    for u,v,n,m in [(70,21,10,3),(70,88.4,10,3),(29,98,4,5),(118,111.2,5,2),
                    (47,111.8,5,2),(65,4,4,2),(115,4,3,2),(156,15,1,23),
                    (39,94.5,5,5),(25,111,8,8),(50.2,69.6,4,5),(65,117,8,2),
                    (64.5,125.2,2,4),(48,142.1,8,5),(69,132,3,9),(31.5,134.6,6,1),
                    (55.6,30.9,1,15),(154.7,67.2,1,6),(120,97.5,3,3)]:
        for i in range(n):
            for j in range(m):
                uu,vv=u+2.5*i,v+2.05*j
                ceramics.append(part(uu,vv,0,1.6,.85,.65))
                ends.extend([part(uu,vv,.65,.38,.85,.1),part(uu+1.22,vv,.65,.38,.85,.1)])
    item(g,'Passives','分区阻容阵列示意',ceramics,(105,96,84))
    item(g,'Terminations','贴片焊端',ends,nickel)
    # A and B M.2 sockets share the mounting axis on the opposite faces.
    m2base=part(121,127.1,0,6.5,24.2,5.4).cut(part(120,128.1,3,5.5,22.2,1.3))
    m2rear=part(121,127.1,-5,6.5,24.2,3.4).cut(part(120,128.1,-4.45,5.5,22.2,1.1))
    item(g,'M2','M2A_SOCKET / M2B_SOCKET  ·  2260 / 2280',[m2base,m2rear],black,True)
    studs=[]
    for u in (45.3,65.3):
        for h,t in [(0,3),(-4.7,3.1)]:
            studs.append(pad(u,139.2,h,2.35,t).cut(pad(u,139.2,h-.1,1.05,t+.2)))
    item(g,'M2Mount','60 / 80 mm 固定孔',studs,metal,True)
    item(g,'M2Pads','双面 M.2 镀金触点',[part(121.1,128.9+j*.55,h,2.3,.29,.19)
        for h in (3,-3.54) for j in range(38) if j not in (6,7,8)],brass)
    item(g,'WiFiCard','M2_WIFI  ·  立式无线模块',[part(8.2,130,0,22,4,5.3),part(8.5,131,5.3,21.5,1.35,24.5)],(68,71,77),True)
    item(g,'WifiCan','无线模块屏蔽罩',part(9.5,132.35,8,19,1.3,18),nickel,True)
    item(g,'Batt','BAT  ·  电池与插座',[part(16.2,85.3,0,5,4.2,4.4),cyl(s+104.4,22.25,26.4,10.3,3.2,Y)],(49,52,55),True)
    # PCB backside metal cover has separate CPU and storage openings.
    edge=[(.8,29),(13,16.8),(35,16.8),(47,.8),(126,.8),(139,13.8),(161,13.8),
          (169.2,22),(169.2,147.6),(147.5,169.4),(34.8,169.4),(.8,149.5)]
    cpu_window=[(35.8,14),(45.6,4.1),(124.8,4.1),(134.2,14),(134.2,107.3),
                (124.8,116.7),(45.6,116.7),(35.8,107.3)]
    drive_window=[(31,127),(128.6,127),(133.6,132),(133.6,153),(36.2,153),(31,147.8)]
    carrier=outline(edge,-3.72,1.73)
    for loop in (cpu_window,drive_window):
        carrier=carrier.cut(outline(loop,-4.4,3))
    holes=[(5.8,36.5),(5.8,117.2),(32.6,23.3),(84.9,156.5)]
    carrier=carrier.cut(Part.makeCompound([pad(u,v,-4.1,2.9,3) for u,v in holes]))
    item(backgrp,'BackArmor','主板背面金属护板  ·  CPU 与 M.2 避让',carrier,(57,60,72),True)
    item(backgrp,'RearFasteners','背板紧固件',[pad(u,v,-4.5,2.7,2.9).cut(
        part(u-1.8,v-.26,-5,3.6,.52,1.1).fuse(part(u-.26,v-1.8,-5,.52,3.6,1.1))) for u,v in holes],black,True)
    diagonals=[]
    for u,v,length in [(3,70,57),(127.5,108,40)]:
        for k in range(8):
            x=u+2.15*k
            w=.55 if k in (0,1,6,7) else 1.44
            diagonals.append(outline([(x,v),(x+w,v),(x+w+length,v+length),(x+length,v+length)],-3.79,.07))
    mask=outline(edge,-3.86,.2).cut(outline(cpu_window,-4.3,1)).cut(outline(drive_window,-4.3,1))
    item(backgrp,'BackPrint','背板丝印',[Part.makeCompound(diagonals).common(mask),
         marking('AORUS',4.1,V(s+68,6.1+22.2,47.165),(-Y-X),Y-X,True)],metal)
    item(g,'RearVRM','背面供电器件',[part(42,24+i*8.5,-3.05,5.9,7.1,1.45) for i in range(10)],dark,True)
    # Tall VRM body, brushed top, angled edge inserts and recessed stripe pattern.
    sink=rounded(part(22,22,1.6,16.5,80,29.7),1.15)
    sink=sink.cut(part(21,84.3,0,3,6,6))
    sink=sink.cut(Part.makeCompound([part(23+i*1.9,21,22,.9,80.5,10) for i in range(8)]))
    item(vg,'VRM','MOSFET 散热块',sink,graphite,True)
    housing=part(-4.7,13,29.85,7.7,139,4.95)
    outer=part(-4.7,14,34.8,7.7,138,2.9)
    item(vg,'IOCap','I/O 黑色上框及侧壁',[housing,outer],(36,37,43),True)
    ledge=outline([(3,7),(18,11.2),(31,16.8),(32.8,117),(12,150),(3,150)],34.8,2.9)
    bank=outline([(31.5,16.9),(37.2,18.6),(37.2,102),(31.5,106)],31.3,6.4)
    ledge=ledge.fuse(bank).removeSplitter()
    cuts=[]
    for j in range(4):
        v=28+6*j
        cuts.append(outline([(2,v),(2,v+2.65),(32,v+39.1),(32,v+36.45)],36.2,2.2))
    ledge=ledge.cut(Part.makeCompound(cuts))
    item(vg,'TopBar','左侧斜纹供电装甲',ledge,(121,122,129),True)
    item(vg,'VrmGrooves','装甲斜槽内衬',[outline([(3,v),(3,v+2.55),(31,v+36.57),(31,v+34.02)],36.2,.08)
        for v in (29.3,35.3,41.3,47.3)],dark)
    item(vg,'VrmAccent','黑色斜切端盖',outline([(3,65),(20,115),(30,107.5),(31,119),(12,150),(3,150)],37.7,.55),graphite,True)
    item(vg,'AorusLogo','装甲字标',marking('AORUS',3.8,V(s+25.8,6.1+23.5,5.655),-X,-Y,True),metal)
    # Slotted X570 heatsink with a ventilated top plate and a separate fan.
    base=part(78.7,117.2,2.175,40,38,.61)
    for v in (117.2,150.3):
        rail=part(78.7,v,2.785,40,4.9,2.815)
        for u in (94,98,102,106):
            rail=rail.cut(part(u,v-.1,3.25,1.6,5.1,3))
        base=base.fuse(rail)
    base=base.fuse(part(118.7,117.2,2.175,12.8,4.9,3.425))
    for j in range(8):
        base=base.cut(part(78.5,123.3+j*3.37,2.49,40.5,.44,.6))
    item(bg,'PCHBase','X570 固定散热底座  ·  M.2 下方',base,(45,48,59),True)
    item(pg,'LidPlate','M.2 导热盖板',rounded(part(49.5,117.2,5.6,82.1,38,2),1.6),(104,107,111),True)
    fins=[part(50,118+i*1.82,7.6,80.75,.74,5.4) for i in range(20)]
    item(pg,'PCHFins','横向散热鳍片',fins,nickel)
    shell=outline([(49.6,117.4),(130.8,117.4),(131.6,118.2),(131.6,154.7),(59.8,154.7),(49.6,144.7)],13,7.9)
    bore=pad(104.5,133.3,12.7,14.85,11)
    skin=outline([(49.6,117.4),(71.8,117.4),(104.1,154.7),(59.8,154.7),(49.6,144.7)],20.9,.65)
    screws=[pad(u,152,12.6,2,10) for u in (89.8,119.1)]
    void=bore.fuse(Part.makeCompound(screws))
    item(pg,'Armor','X570 / M.2 装甲',shell.cut(void),(43,45,50),True)
    item(pg,'Brushed','银色斜切顶板',skin.cut(void),metal,True)
    accent=outline([(49.6,137.4),(85,154.7),(59.8,154.7),(49.6,144.7)],21.55,.4)
    item(pg,'EdgeTrim','下沿立体切角',accent,(104,110,124),True)
    bird=outline([(49.8,128.8),(62.9,123.7),(64.7,124.1),(68.1,122.9),(68.9,123.4),
                  (68.3,125.6),(67.7,124.5),(53.5,138.5),(49.8,137.2)],21.55,.2)
    eye=outline([(61.6,125.7),(64.5,124.4),(63.1,126.1)],21.5,.3)
    claw=outline([(58.1,139.9),(63.6,137),(62,136.4),(65.5,135.7),(66.6,137.5),(61.5,141.3)],21.55,.2)
    item(pg,'Badge','AORUS 银色鹰徽',[bird.cut(eye),claw],(227,228,228))
    stripes=[]
    for j in range(23):
        u=73.8+2.55*j
        stripes.append(outline([(u,117.4),(u+.85,117.4),(u+33.15,154.7),(u+32.3,154.7)],20.9,.15))
    item(pg,'PCHStripes','斜纹面板',Part.makeCompound(stripes).common(part(73,117.4,20.85,58.6,37.3,.3)).cut(void),(87,89,93))
    item(pg,'PCHFasteners','散热器固定螺钉',[pad(u,152,19.7,1.8,1.63).cut(part(u-.35,150.7,20.72,.7,2.6,.8)) for u in (89.8,119.1)],metal,True)
    impeller=rotor(s+133.3,110.6,24.2,14.3,3.5,9)
    hub=pad(104.5,133.3,14.9,8.45,5.1)
    item(fg,'PCHFan','芯片组风扇',hub.fuse(impeller.Solids[1:]),(22,24,28))
    item(fg,'PCHCap','轮毂',pad(104.5,133.3,20,8.35,.4),graphite)
    item(fg,'PCHRing','轮毂边圈',pad(104.5,133.3,20.4,8.15,.06).cut(pad(104.5,133.3,20.3,7.94,.26)),nickel)
    # DIMM centre lines perpendicular to PCIe.
    rails=[]
    ins=[]
    locks=[]
    fingers=[]
    for u in [141,149.6]:
        r=part(u-3.4,5,0,6.8,139,12)
        r=r.cut(part(u-1.3,7,1,2.6,135,13))
        rails.append(r)
        ins.extend([part(u-2.8,7,12,1.48,135,.55),part(u+1.32,7,12,1.48,135,.55)])
        locks.extend([part(u-2.6,1.1,7,5.2,3.9,8.5),part(u-1.26,73,1,2.52,2,11)])
        for j in range(71):
            v=8+j*1.87
            if abs(v-74)>2:
                fingers.extend([part(u+k,v,9,.31,.46,1.8) for k in (-1.26,.95)])
    item(g,'DDR4','双通道 DDR4 插槽',rails,(46,48,52),True)
    item(g,'DIMMArmor','内存槽金属护边',ins,(201,204,205),True)
    item(g,'DIMMLocks','卡扣与防呆键',locks,black,True)
    pcie=part(43,157.7,0,92,8.6,11.3).cut(part(45,160.6,1,88,2.8,12))
    item(g,'PCIE','PCIe 4.0 ×16',[pcie,part(56,160.6,1,1.3,2.8,10.3),part(135,157,4,11,10,8)],black,True)
    item(g,'Steel','PCIe 钢制护套',[part(43,157.7,11.3,92,2.5,.65),part(43,163.8,11.3,92,2.5,.65)],metal,True)
    for v in (160.6,162.86):
        for start,count in [(45.25,11),(57.75,71)]:
            fingers.extend(part(start+i,v,8,.56,.54,2) for i in range(count))
    item(g,'SlotContacts','插槽触点示意',fingers,(207,157,72))
    # Mini-Fit Jr. key geometry and side latches follow the pin tables on page 13.
    pins=[]
    for u,v,eps in [(4.4,.7,True),(159.9,13.45,False)]:
        count=4 if eps else 12
        w,l=(17.9,9.5) if eps else (9.5,51.5)
        jack=part(u,v,0,w,l,12.6)
        cavities=[]
        for j in range(count):
            for k in range(2):
                a=u+.86+4.2*(j if eps else k)
                b=v+.86+4.2*(k if eps else j)
                if eps and (j in (0,3))==(k==0):
                    cavity=outline([(a,b),(a+3.58,b),(a+3.58,b+2.63),
                                    (a+2.63,b+3.58),(a+.95,b+3.58),(a,b+2.63)],3,10)
                elif not eps and j in ((1,2,5,6,9,10) if k==0 else (0,3,4,7,8,11)):
                    cavity=outline([(a+.95,b),(a+3.58,b),(a+3.58,b+3.58),
                                    (a+.95,b+3.58),(a,b+2.63),(a,b+.95)],3,10)
                else:
                    cavity=part(a,b,3,3.58,3.58,10)
                cavities.append(cavity)
                pins.append(part(a+1.36,b+1.36,3,.86,.86,7.6))
        housing=jack.cut(Part.makeCompound(cavities))
        if eps:
            item(g,'EPS','ATX_12V  ·  CPU 8 针',[housing,part(u+6.7,v-.7,6.5,4.5,.7,2.3)],dark,True)
        else:
            ears=[part(u+4.85,b,0,4,1.8,4) for b in (v-1.8,v+l)]
            item(g,'ATX','ATX  ·  主电源 24 针',[housing,part(u+w,v+23.7,6.5,1,4,2.3)]+ears,black,True)
    item(g,'PowerPins','ATX  ·  4.20 mm 间距电源插针',pins,metal)
    # The two columns of vertically mounted SATA sockets have opposite L keys.
    contacts=[]
    for n,u,v in [(0,155.6,82.2),(1,155.6,98.7),(2,163.25,82.2),(3,163.25,98.7)]:
        housing=part(u,v,0,6.05,15.85,8.6)
        well=part(u+.8,v+1.35,2,4.45,13.15,8)
        tongue=part(u+1.75,v+2.05,2,1.15,11.75,6).fuse(part(u+2.9,v+12.6,2,1.3,1.2,6))
        pins=[part(u+2.9,v+2.7+j*1.27,2,.18,.52,5.5) for j in range(7)]
        if n>=2:
            for solid in [tongue]+pins:
                solid.rotate(V(s+v+7.925,6.1+u+3.025,0),Z,180)
        item(g,'SATA'+str(n),'SATA3_'+str(n)+'  ·  6 Gb/s',[housing.cut(well),tongue],dark,True)
        contacts.extend(pins)
    item(g,'SATAPins','SATA  ·  七触点 × 四',contacts,brass)
    # Single shared 19-pin socket. Pin 20 is absent at upper left in the manual.
    shroud=part(161.7,117.3,0,7.8,22.6,9.4)
    shroud=shroud.cut(part(162.5,118.2,2,6.2,20.8,8)).cut(part(161.5,126.6,3,1.2,4,7))
    item(g,'FUSB','F_USB30  ·  19 针 USB 3.2 Gen 1',shroud,black,True)
    item(g,'FUSBContacts','F_USB30  ·  2 mm 间距，缺 20 脚',
         [part(164.35+i*2,119.35+j*2,2,.5,.5,6.5) for i in range(2) for j in range(10) if i+j],brass)
    # The manual shows each header viewed from the component side.
    posts=[]
    def header(name,label,u,v,rows,cols,omitted=(),color=black,pitch=2.54):
        bases=[]
        for i in range(cols):
            for j in range(rows):
                x=u+pitch*(i-(cols-1)/2)
                y=v+pitch*(j-(rows-1)/2)
                bases.append(rounded(part(x-pitch/2,y-pitch/2,0,pitch,pitch,2.2),.38))
                if (i,j) not in omitted:
                    posts.append(part(x-.31,y-.31,2.2,.62,.62,5.3))
        item(g,name,label,bases,color,True)
    header('PowerSwitch','F_PANEL  ·  PW− / PW+  电源开关',158.38,73.28,2,1,color=(198,52,49))
    header('PowerLED','F_PANEL  ·  PLED− / PLED+',158.38,78.36,2,1,color=(237,181,49))
    header('Reset','F_PANEL  ·  RES+ / RES−',160.92,73.28,2,1,color=(40,147,105))
    header('HDDLED','F_PANEL  ·  HD− / HD+',160.92,78.36,2,1,color=(58,135,187))
    header('PanelNC','F_PANEL  ·  NC，缺 10 脚',159.65,69.47,1,2,((0,0),),(167,149,171))
    header('Speaker','SPEAKER  ·  扬声器',166.3,75.5,4,1)
    header('USB2','F_USB1  ·  USB 2.0，缺 9 脚',164.55,149.9,5,2,((0,4),),ivory)
    header('FAudio','F_AUDIO  ·  HD Audio，缺 8 脚',25.5,148.2,5,2,((0,1),),ivory)
    header('TPM','TPM  ·  12 位，缺 4 脚',34.8,148.1,6,2,((0,4),),pitch=2)
    header('DLED','D_LED  ·  5 V，缺 3 脚',133.6,137.1,4,1,((0,1),))
    header('RGBC','LED_C  ·  12 V RGB',156.15,130.4,4,1)
    header('CMOS','CLR_CMOS  ·  清除 CMOS',39,138.5,1,2)
    for name,u,v in [('CPU_FAN',26,6),('SYS_FAN1',156.1,149.4)]:
        item(g,name,name+'  ·  PWM 4 针',[part(u-3.1,v-5.15,0,5.6,10.3,2.2),
             part(u-3.1,v-4,2.2,.88,6.3,6.2)],ivory if name=='CPU_FAN' else black,True)
        posts.extend(part(u-.31,v-4.12+2.54*j,2.2,.62,.62,5.3) for j in range(4))
    micro=part(39.1,144.1,0,5,9.6,5.8).cut(part(39.7,144.7,1.2,3.8,8.4,5))
    item(g,'SYS_FAN2','SYS_FAN2  ·  PCH 风扇插座',micro,black,True)
    posts.extend(part(41.4,146.45+j*1.5,1.2,.38,.38,4.1) for j in range(4))
    item(g,'HeaderPins','I/O 与风扇排针',posts,brass)
    plug=part(40,145.1,2.1,3.2,7.6,6.6)
    leads=[]
    for i in range(4):
        v=146.64+i*1.5
        plug=plug.cut(part(41.2,v-.36,1.9,.78,.72,4))
        path=Part.BezierCurve()
        path.setPoles([V(s+v,47.7,34.7),V(s+v,47.7,28),V(s+v-8,50.7,27),V(s+v-8,55.7,27)])
        edge=path.toShape()
        leads.append(Part.Wire(edge).makePipeShell([Part.Wire(Part.makeCircle(.44,edge.valueAt(0),Z))],True,False))
    item(fg,'PCHWiring','SYS_FAN2  ·  四芯线与微型插头',[plug]+leads,dark,True)
    def vertical(txt,u,v,size):
        return marking(txt,size,V(s+v,6.1+u,43.355),-X,-Y)
    labels=[vertical('GIGABYTE',127.7,59.5,4.0),vertical('X570 I AORUS PRO WIFI',132.7,49.3,2.72),
            vertical('DDR4    Socket AM4',61,64.3,2.14),vertical('F_PANEL',164,73.3,1.18),
            vertical('SPEAKER',168.95,75.3,1.05),vertical('SATA3',154.35,111.3,1.14),
            vertical('D_LED',135.85,137,1.08),vertical('LED_C',158.45,130.4,1.14),
            vertical('F_USB30',160.3,127.6,1.24),vertical('F_USB1',168.5,150,1.19),
            vertical('DDR4_A1',135.7,19.5,1.28),vertical('DDR4_B1',135.7,8.6,1.28),
            printmark('PCIEX16',64,168.1,0,1.68),printmark('REV: 1.0',35.4,168.2,0,1.38),
            printmark('SYS_FAN1',156,168.3,0,1.02),printmark('CPU_FAN',26.1,12.35,0,1.04)]
    item(g,'BoardInk','主板丝印与插座编号',labels,(195,197,200))
    item(g,'BoardLabel','标识贴纸',part(128,79.6,0,4.5,20.5,.11),(222,225,228),True)
    item(g,'TagPrint','标识条纹',[part(128.6,80.4+.51*i,.11,3.3,(.11,.22,.34)[i%3],.03)
        for i in range(37) if i not in (3,7,8,23,28)],graphite)
    codes=[printmark('R15',43.55,28.5+i*8.5,6.3,1.88) for i in range(8)]
    codes.extend(printmark('L1908',43.55,31.35+i*8.5,6.3,1.28) for i in range(8))
    item(g,'ChokeInk','供电电感印字',codes,(48,50,56))
    cap_ink=[printmark('330',u,v,6.68,1.18) for u,v in caps]
    cap_ink.extend(printmark('330',51.45,v+.17,3.5,1.24) for v in polymers)
    cap_ink.append(printmark('ITE',56.75,125.55,1.25,2.0))
    item(g,'ComponentInk','元件标值',cap_ink,(190,193,195))
    return g
