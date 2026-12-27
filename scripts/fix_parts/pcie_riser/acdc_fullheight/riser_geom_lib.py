import math
import FreeCAD as App
import Part

V = App.Vector

DEFAULT_PARAMS = {
    "ear_x0": 33.0, "ear_x1": 40.5, "ear_z0": 55.2, "ear_z1": 56.5, "ear_yc": 118.0,
    "ear_spacing": 108.0, "ear_hole_r": 2.1, "ear_ring_ro": 3.4,
    "xm": 182.5, "z_start_m": 32.2, "ru": 3.5, "z_bend1_c": 27.0, "bot_len": 5.0,
    "z_h": 50.8, "xv": 28.3, "r4": 4.0, "z_end_f": 58.05,
    "wire_r": 0.34, "wire_pitch": 0.70, "web_half_h": 0.12,
    "n1": 22, "n2": 25, "n3": 25, "s1_y0": 81.6, "gap1": 1.8, "gap2": 1.8,
    "boot_m_z0": 28.4, "hood_x0": 25.2, "hood_x1": 31.6, "hood_z1": 58.5,
    "pcb_x0": 23.5, "pcb_x1": 33.2, "pcb_y0": 61.0, "pcb_y1": 175.0,
    "latch_x_max": 45.2, "n_horiz_sub": 6,
}

def strand_profile_wire(n, pitch, r_w, h_web, origin3, u_axis3, v_axis3):
    def P3(u, v):
        return origin3 + u_axis3 * u + v_axis3 * v
    a = math.sqrt(r_w * r_w - h_web * h_web)
    u_left = -0.38
    u_right = (n - 1) * pitch + 0.38
    edges = []
    cur = (u_left, h_web)
    for i in range(n):
        ci = i * pitch
        p_next = (ci - a, h_web)
        if math.hypot(p_next[0] - cur[0], p_next[1] - cur[1]) > 1e-6:
            edges.append(Part.makeLine(P3(*cur), P3(*p_next)))
        ps = P3(ci - a, h_web); pm = P3(ci, r_w); pe = P3(ci + a, h_web)
        edges.append(Part.Arc(ps, pm, pe).toShape())
        cur = (ci + a, h_web)
    if math.hypot(u_right - cur[0], 0) > 1e-6:
        edges.append(Part.makeLine(P3(*cur), P3(u_right, h_web)))
    edges.append(Part.makeLine(P3(u_right, h_web), P3(u_right, -h_web)))
    cur = (u_right, -h_web)
    for i in reversed(range(n)):
        ci = i * pitch
        p_next = (ci + a, -h_web)
        if math.hypot(p_next[0] - cur[0], p_next[1] - cur[1]) > 1e-6:
            edges.append(Part.makeLine(P3(*cur), P3(*p_next)))
        ps = P3(ci + a, -h_web); pm = P3(ci, -r_w); pe = P3(ci - a, -h_web)
        edges.append(Part.Arc(ps, pm, pe).toShape())
        cur = (ci - a, -h_web)
    if math.hypot(cur[0] - u_left, 0) > 1e-6:
        edges.append(Part.makeLine(P3(*cur), P3(u_left, -h_web)))
    edges.append(Part.makeLine(P3(u_left, -h_web), P3(u_left, h_web)))
    w = Part.Wire(edges)
    if not w.isClosed():
        raise RuntimeError("Strand profile wire not closed")
    return w
