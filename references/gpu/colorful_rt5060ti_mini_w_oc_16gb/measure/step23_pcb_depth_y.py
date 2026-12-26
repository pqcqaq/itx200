import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import numpy as np
from imgutil import load

# Reuse step22 computations up to PTL etc by exec of clean parts
code = open("step22_orthocenter_calib.py", encoding="utf-8").read()
# strip down to after front_pt2 definitions and PTL etc by running whole and capturing locals
ns = {}
exec(code, ns)
PTL = ns['PTL']; ex = ns['ex']; ey_up = ns['ey_up']; ez = ns['ez']; Ki = ns['Ki']; mf = ns['mf']; bf = ns['bf']
mlip = ns['mlip']; blip = ns['blip']
mt, bt = ns['mt'], ns['bt']
Lu = np.linalg.norm(ns['PTR']-ns['PTL']) # use top L
Hu_lip = np.linalg.norm(PTL - ns['PBL'])

# scale from L_front = 180 mm (top edge length Lu)
S_L180 = 180.0 / Lu
# also scale if H_shroud_top_to_lip = 123 mm
S_H123 = 123.0 / Hu_lip

def point_at_zoff(p, d_behind_mm, S):
    # point on ray to pixel p at plane offset d_behind behind front plane along -ez (ez points toward viewer):
    # P = alpha * base? Plane: ez . P = ez.PTL - d_behind/S (in n.P? PTL is in units where n·P=d0; use physical units via scale S: multiply all unit lengths by S)
    r = Ki @ np.r_[p, 1.0]
    # plane normal ez (unit 3D vector in camera coords): dot(ez, P) = dot(ez, PTL) - (d_behind_mm / S)
    lam = (np.dot(ez, PTL) - d_behind_mm/S) / np.dot(ez, r)
    P = lam * r
    # return position relative PTL in mm
    d = (P - PTL)*S
    return np.array([np.dot(d, ex), np.dot(d, ey_up), np.dot(d, ez)])

for label, S in [("scale from front L=180mm", S_L180), ("scale from front H(top-lip)=123mm", S_H123)]:
    print(f"\n=== {label} (S={S:.2f}) : shroud front top->bright lip height = {Hu_lip*S:.2f} mm, front top length = {Lu*S:.2f} mm ===")
    for d_behind in [0, 10, 20, 25, 28, 30, 32, 34, 36, 38]:
        # sample 3 points on finger bottom line x=360,480,600
        ys = [point_at_zoff(np.array([x, mf*x+bf]), d_behind, S) for x in (360,480,600)]
        # also bottom bright lip point at same X? BR lip at plane Z_front has Y = -Hu_lip*S
        print(f"d_behind={d_behind:2d}mm: finger bottom Y rel front top = {[round(y[1],2) for y in ys]} mm (top-to-finger = {-np.mean([y[1] for y in ys]):.2f} mm; Z check={[round(y[2],1) for y in ys]})")
