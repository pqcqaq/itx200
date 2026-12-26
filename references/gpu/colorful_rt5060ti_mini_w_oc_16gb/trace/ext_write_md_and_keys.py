import sys, os, json
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "references/gpu/colorful_rt5060ti_mini_w_oc_16gb"
TRACE = BASE + "/trace"
p = f"{TRACE}/exterior_profiles.json"
d = json.load(open(p, encoding="utf-8"))

f = d["front_cage"]
b = d["backplate"]
io = d["io_bracket"]

# Pure numeric convenience keys
o = f["outer_contour"]
f["outer"] = {k: o[k] for k in ["x_min", "x_max", "y_min", "y_max", "corner_radius"]}
gi = f["inner_stadium_groove"]
f["inner_groove_rect"] = {k: gi[k] for k in ["x_min", "x_max", "y_min", "y_max", "corner_radius"]}
f["inner_groove_fold_vertices_xy"] = gi["fold_vertices_mm"]
f["fan_center_xy"] = f["fan_and_rings"]["center_xy"]
f["left_window"] = {k: f["left_window_complete_rounded_rect"][k] for k in ["x_min", "x_max", "y_min", "y_max", "corner_radius"]}
f["right_window"] = {k: f["right_window_complete_rounded_rect"][k] for k in ["x_min", "x_max", "y_min", "y_max", "corner_radius"]}
for src_k, dst_k in [("emboss_left_Mini", "text_Mini"), ("emboss_right_iGame", "text_iGame")]:
    t = f[src_k]
    f[dst_k] = {
        "text": t["text"], "center_xy": t["center_xy"], "x_min": t["x_min"], "x_max": t["x_max"], "y_min": t["y_min"], "y_max": t["y_max"],
        "letter_height_x_mm": t["letter_height_x_mm"], "string_length_y_mm": t["string_length_y_mm"], "read_order": "bottom_to_top",
    }

ob = b["outer_contour"]
b["outer"] = {k: ob[k] for k in ["x_min", "x_max", "y_min", "y_max", "corner_radius"]}
pc = b["power_8pin_cutout"]
b["power_cutout"] = {
    "shape": "T_cutout_open_at_y_max", "x_min": pc["x_min"], "x_max": pc["x_max"], "y_cut_bottom": pc["y_cut_bottom"],
    "mouth_y_bottom_shoulder": pc["mouth_y_bottom_shoulder"], "neck_x_min": pc["neck_x_min"], "neck_x_max": pc["neck_x_max"], "y_open": ob["y_max"],
}
ig = b["inner_groove"]
b["inner_groove"]["vertices_xy"] = ig["sharp_vertices_xy"]
b["inner_groove"]["radii"] = ig["vertex_corner_radii"]
b["inner_groove"]["polyline_xy"] = ig["filleted_polygon_xy"]
em = b["embossed_field"]
for _s in b["vent_slots"]:
    if "center_xy" not in _s:
        _s["center_xy"] = list(_s["center"])
b["slot_angle_deg"] = em["slot_angle_deg"]
b["slot_pitch_normal_mm"] = em["slot_normal_pitch_mm"]
b["emboss"] = {
    "angle_deg": em["stripe_angle_deg"], "pitch_normal_mm": em["stripe_normal_pitch_mm"],
    "left_boundary_endpoints_xy": em["left_boundary_endpoints_xy"], "left_boundary_angle_deg": em["left_boundary_line"]["angle_deg"],
    "angle_between_left_boundary_and_stripes_deg": em["angle_between_left_boundary_and_stripes_deg"],
    "polygon_xy": em["polygon_vertices_xy"], "bounds_xyxy": [em["bounds_summary"]["x_min_overall"], em["bounds_summary"]["x_max_overall"], em["bounds_summary"]["y_min_overall"], em["bounds_summary"]["y_max_overall"]],
}
b["geforce_box"] = {k: b["GEFORCE"][k] for k in ["x_min", "x_max", "y_min", "y_max", "center_xy", "size_xy"]}
b["rtx_box"] = {k: b["RTX"][k] for k in ["x_min", "x_max", "y_min", "y_max", "center_xy", "size_xy"]}
b["sticker_box"] = {k: b["sticker"][k] for k in ["x_min", "x_max", "y_min", "y_max", "size_xy"]}

io["vents"] = [{k: w[k] for k in ["y_min", "y_max", "z_min", "z_max", "corner_r"]} for w in io["vent_windows"]["windows"]]
io["screws_yz"] = [[s["Y"], s["Z"]] for s in io["screws_and_holes"]["screws"]]
io["ports_yz"] = [
    {"kind": p["kind"], "y_center": p["bracket_cutout"]["y_center"], "y_width": p["bracket_cutout"]["y_width"], "z_center": p["bracket_cutout"]["z_center"], "z_height": p["bracket_cutout"]["z_height"]}
    for p in io["ports"]
]

json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
# strict utf-8 decode check
raw = open(p, "rb").read().decode("utf-8")
assert "背板" in raw and "压花" in raw
json.loads(raw)

# Write concise Chinese MD with exact numbers from JSON
lw, rw = f["left_window"], f["right_window"]
tl, tr = f["text_Mini"], f["text_iGame"]
em_clear_w = b["interference_clearance"]["emboss_poly_to_washer_center_min_dist_mm"]
em_clear_s = b["interference_clearance"]["emboss_poly_to_perimeter_screw_center_min_dist_mm"]
sc_old = [[13.47,17.33],[119.08,18.34],[171.85,20.72],[2.15,107.08],[129.90,111.20],[167.45,114.49]]
sc_new = b["perimeter_screws_xy"]
sc_rows = []
for i in range(6):
    ox, oy = sc_old[i]; nx, ny = sc_new[i]
    sc_rows.append(f"| S{i+1} | [{ox}, {oy}] | [{nx}, {ny}] | ΔX={nx-ox:+.2f}, ΔY={ny-oy:+.2f} |")

vent_rows = []
for w in io["vent_windows"]["windows"]:
    vent_rows.append(f"| {w['id']} | {w['y_min']:.2f} ~ {w['y_max']:.2f} | {w['z_min']:.2f} ~ {w['z_max']:.2f} | {w['y_width']:.2f} | {w['z_height']:.2f} | {w['corner_r']:.2f} |")

screw_io_rows = []
for s in io["screws_and_holes"]["screws"]:
    screw_io_rows.append(f"| {s['id']} | {s['Y']:.2f} | {s['Z']:.2f} | {s['role']} |")

slot_rows = []
for i, s in enumerate(b["vent_slots"], 1):
    slot_rows.append(f"| {i} | ({s['center_xy'][0]:.2f}, {s['center_xy'][1]:.2f}) | {s['length']:.2f} | {s['width']:.2f} |")

md = f"""# 七彩虹 iGame RTX 5060 Ti Mini W OC 16GB 外框 / 背板 / I/O 挡板像素几何测量

所有尺寸单位均为 **mm**。坐标严格对齐任务给定约定：`X=0` PCB 左缘（I/O 侧）、白框 `X∈[0,180]`；`Y=0` 金手指舌片最下缘、白框 `Y∈[11.4,123.0]`；`Z=0` 螺丝头最低面、背板金属外表面 `Z=0.8`（内表面 `2.1`）、正面白框前表面 `Z=39.8`。
纯离线测量（仅用本地图片、PIL、numpy；未联网、未用 FreeCAD MCP、未改动 `scripts/`、`cad/` 或 `params.py`）。所有数值与 `exterior_profiles.json` 一致。

## 叠加验证图（均已用 ReadMediaFile 逐张目视确认贴合）

| 文件 | 颜色说明 |
| --- | --- |
| `verify_front.png` | 红=外框外轮廓；绿=内圈跑道装饰凹槽圆角矩形；黄圈折点=凹槽局部折点；橙=左右窗“未与中央圆环相交前”的完整圆角矩形；黄/青/品红圆=轮毂/叶尖环/白圈内缘与外缘圆；品红框=`Mini`、`iGame` 文字包围盒 |
| `verify_backplate.png` | 红=背板外轮廓；绿=内圈跑道凹槽真实折线圆角多边形（含斜切折点）；青=外圈凹槽参考线；黄多边形+两青色端点=压花区多边形及左边界斜线两端点；橙=13 个通风槽（含末端小孔）；品红圈=6 颗周边螺丝；绿圈=4 个弹簧垫圈；红框=`GEFORCE`/不含 TM 的 `RTX`；蓝四边形=贴纸四角；橙折线=8pin T 形开槽 |
| `verify_io.png` | 青外框=挡板主平面外轮廓（含右端双钩耳与 V 口）；绿=7 个散热窗圆角矩形；蓝框=挡板金属开孔外沿 `bracket_cutout`；红框=连接器壳体名义尺寸；品红圈=6 颗挡板螺丝 |

> 环境说明：测量期间另一并行任务曾在共享目录 `trace/` 清理文件，本任务所有最终脚本已做成自包含脚本 `ext_finalize_all.py`（重跑即可复算 JSON 与三张验证图）。`trace/` 中其他任务的 emblem/glyph 文件未做任何改动。

---

## 1. 正面外框 `front_cage`（源图 `official/official_03.jpg`）

- **标定复核**：`m=4.3170 px/mm`、`x_pin1=396.01 px`、`y_gold_bottom=918.7 px`（`X=(x_px-201.1838)/4.317`、`Y=(918.7-y_px)/4.317`）。金手指 FFT 节距 `4.3182 px/mm`（差 0.03%），缺口右壁 `X` 实测 `57.63`（理论 `57.58`），映射准确。
- **外轮廓**：`(x_min, x_max, y_min, y_max, corner_radius) = (0.0, 180.0, 11.4, 123.0, 2.2)`。像素依据：顶外缘 `y_px≈388.3`（Y=122.93）、底外缘 `y_px≈869.5`（Y=11.39）、左外亮棱 `x_px≈197.5`（X≈-0.85）/右外缝 `x_px≈977.5`（X≈179.82）。外角亮边圆角实测约 **2.2 mm**，`params.py` 的 `bezel_corner_r=5.5` 偏大。不确定度 ±0.4 mm（外缘亮边透视/倒角导致约 0.2–0.9 mm 读数散布）。
- **内圈跑道装饰凹槽**：外接圆角矩形 `(2.37, 177.15, 14.80, 119.60, r=16.2)`（inset：左 2.37、右 2.85、底 3.40、顶 3.40 mm），四角**大圆角 `R≈16.2 mm`**（左上转角圆拟合 `(18.64,103.03), R=16.24`）。**有局部折线/台阶**：与中央大白圈外斜切法兰相交，折点约 `(69.3,119.6)`、`(109.8,119.6)`（顶）和 `(69.0,15.0)`、`(110.0,15.0)`（底），两折点之间内边界沿风扇外环斜面圆弧过渡。
- **风扇圆心**：`(89.52, 67.10)`（多圈拟合均值，初值 `89.5, 67.2` 基本准）。各圈半径（mm）：
  - 轮毂外亮圈 `R=13.22`（初值 13.8 略大）；
  - 叶尖转动环外缘 `R≈47.0`（特征拟合 `47.02`）；
  - 定子/环间强特征圆 `R=48.14`；
  - **大白圈内缘（黑缝外圆）`R=49.33`**（四个方向验证 `49.31–49.34` 极稳定；初值 `49.8`/`50.2` 偏大 0.5–0.9）；
  - **大白圈外半径 `R=55.10`**（高光外缘；外黑描线 `R≈56.1`，初值 `54.2` 偏小）。
- **左右窗完整圆角矩形（未与中央圆环相交前）**：
  - 左窗：`(x_min, x_max, y_min, y_max, r) = (11.10, 53.20, 23.20, 110.80, 4.6)`（宽 `42.10`，高 `87.60`）；
  - 右窗：`(125.90, 168.00, 23.20, 110.80, 4.6)`（与左窗关于 `X≈89.55` 对称）。
  - **内缘形态**：未遮挡的上下角部确有 **X≈53.2（左）/125.9（右）的竖直短直线段**（左窗实测 `X_mm=53.15–53.21` 平直出现在 `Y=24.4–25.6` 与 `108.6–109.8`），中段被大白圈（外半径约 `55.1–56.1`）切弧遮挡。**初值 `win_inner_rect_x_left=69.5/right=109.5` 严重错误**（69.5 已落入风扇孔内）；初值 `front_win_y_max=117.8` 也误取了内斜面线（真窗上沿 `Y≈110.8`，下沿 `Y≈23.2`，初值 `21.7` 偏低约 1.5）。
- **竖排艺术字（从下往上读）**：
  - 左 `Mini`（方形大写风字形 M-I-N-I）：中心 **`(6.68, 65.72)`**，`X∈[4.59,8.76]`、`Y∈[44.87,86.56]`；沿 X 字母高度（横条宽）**`≈4.17 mm`**（含描边包络约 4.2–4.8），沿 Y 整串长度 **`41.69 mm`**。初值中心 X=4.8 偏左约 **1.9 mm**（应约 `6.7`）。
  - 右 `iGame`：中心 **`(172.53, 64.56)`**，`X∈[169.98,175.08]`、`Y∈[42.55,86.56]`；沿 X 包络高 **`5.10 mm`**（主铬体约 4.6–4.8），沿 Y 整串长 **`44.01 mm`**。初值 `(174.3, 67.5)` 偏右约 **1.8 mm**、偏高约 **2.9 mm**，整串长 `50` 偏长约 **6 mm**。

---

## 2. 背板 `backplate`（源图 `expreview_hi1200/backplate_outer_full.jpg`）

### 单应修正（重要根因）
题给 4 个弹簧孔像素 `(578.5,286.6)` 等**偏离垫圈真实圆心约 `(+9, -10)` px**（放大图可见十字点落在右上亮边）。直接代入题给 4 对点的 `H` 会把原图中笔直竖直的外框右边（`x_px≈1069.6`）映射成 `X=177.96→172.97` 的斜线（外推失真约 5 mm）。主建模师的 6 螺丝值代入该 `H` 后与其给定值误差 <0.05 mm，说明那些数值是该失真 `H` 的自洽产物而非独立真值。

本次改用：
- 4 个垫圈外圈圆拟合真实中心（像素 `(569.25,294.43)`、`(796.08,308.17)`、`(567.39,532.51)`、`(794.80,541.92)`，均在背板表面平面，无视差混面）映射到理想 `48×48` 孔位 `(71.7,36.1)/(119.7,36.1)/(71.7,84.1)/(119.7,84.1)`；
- 联合 4 条外缘像素直线映射为轴对齐直线（LM 最小二乘，垫圈残差 <0.03 mm，外缘线 RMS `0.01–0.07 mm`）。
- **独立交叉验证**：金手指自由端线映射 `Y≈0.9`（扣像素阈值内缩约 0.8 后对应 `Y≈0.1`），左右舌肩 `X` 映射 `44.27 / 128.18`（理论 `44.48 / 128.78`，误差 `-0.21 / -0.60 mm`）。背板平面特征不确定度约 **±0.5 mm**（内部 ±0.2）。`H` 矩阵已存入 JSON `backplate.homography.H_px_to_XY`。

### 外形、开槽与内圈凹槽
- **外轮廓**：`(x_min, x_max, y_min, y_max, corner_radius) = (1.19, 179.93, 12.22, 122.53, 4.5)`（修正初值 `0.3 / 178.0 / 12.3 / 120.5`；新 `x_max` 几乎与外壳右缘 180 平齐，左缘距 PCB `X=0` 内缩约 1.2）。
- **顶部（高 Y 侧）8pin 开槽为 T 形、向 `Y_max≈122.53` 开口**：
  - 宽口 `x_min=145.40, x_max=166.91`，宽口肩部 `y≈115.60`；
  - 中央窄颈 `neck_x 152.80–160.05`，最深 `y_cut_bottom=109.50`，槽角圆角约 `1.2 mm`（开槽折点多边形见 `power_cutout` / JSON）。
  - 修正初值 `x 144.5–163.5, y_bottom 112.5`（若必须单矩形近似，建议 `x 145.4–166.9`、开口至 `y_max`、底取 `y≈115.6` 并补窄颈）。
- **边缘台阶缺口**：低 Y 外缘小矩形缺口 `X∈[166.81,167.82]`、深至 `Y≈14.62`（外缘 `Y≈12.6`），约 `1.0×1.85 mm`。
- **内圈跑道装饰凹槽（绿色多边形）——不是普通圆角矩形，确有斜切转折**：
  - 尖角顶点（未倒圆角交点）`[[10.51, 19.75], [160.27, 19.75], [69.52, 110.50], [10.51, 110.50]]`，对应圆角半径 **`[10.5, 2.5, 2.0, 10.55]` mm**（倒圆后的密集点列 `filleted_polygon_xy` 已直接画入验证图并确认完全贴合）。
  - 走线：左竖边 `X=10.51`、低 Y 横边 `Y=19.75`、高 Y 左横边 `Y=110.50`，到 **`(69.52, 110.50)` 斜切折点**后沿 **`X+Y≈180.02`（角度 `≈135°`）斜线**直达 `(160.27, 19.75)`，斜切转折发生在 **高 Y 侧/右侧**（左侧保持竖直圆角跑道边）。距金属板外边 inset：左 `9.32`、低 Y `7.53`、高 Y 左直段 `12.03 mm`。
  - 内圈外侧另有一圈外圈跑道线（叠加青色线）：实测左 `X≈5.30`、低 Y `Y≈14.52`、高 Y 左段 `Y≈115.73`（另有外细线 `120.45`）、右 `X≈175.03` 与 `177.77`，在 8pin 缺口附近截断。

### 斜纹压花场与通风槽
- **方向一致性**：长黑槽单槽 PCA 平均角 **`134.74°`**（mod 180°），灰斜纹 Radon 方差峰角 **`134.95°`**，相差仅 `0.21°`——二者方向一致，精确角度取 **约 `134.8°–135.0°`（mod 180°）**，初值 `135.7°` 偏大（约偏 0.7–1.0°）。
- **法向节距**：黑槽相邻中心法向投影节距中位 **`3.48 mm`**（`3.478`），灰斜纹基频谱峰 `0.2875 cyc/mm` 对应法向节距 **`3.48 mm`**（`3.479`，二次谐波 `0.573` 印证）——灰斜纹与黑槽共享同一法向节距 **约 `3.48 mm`**（修正初值 `groove_pitch_normal=3.33`）。
- **压花左边界斜线与纹理夹角**：左边界直斜线两端点 **`(71.0, 109.0)` 与 `(156.8, 22.6)`**，角度 **`134.8°`**，与纹理方向 `134.95°` 的**夹角仅 `0.15°`——即左边界斜线与斜纹/槽线基本平行**（左边界即直线 `X+Y≈180.0`，与内圈凹槽斜线段基本共线）。
- **压花区多边形裁剪轮廓（黄色凸包近似）**：顶点 `[[165.4,24.4],[168.6,31.4],[168.0,101.2],[164.2,105.0],[125.8,109.0],[71.0,109.0],[156.8,22.6],[162.8,22.2]]`；总体范围 **`X≈71.0–168.6`、`Y≈22.2–109.0`**（左斜界 `X+Y≈180`、右界约 `X≈168.6` 接黑槽区、顶界 `Y≈22.2`、底界 `Y≈109.0`）。注：凸包覆盖内部 iGame 三角徽标岛，建模时徽标周围按徽标轮廓留空即可。
- **通风黑槽数量与尺寸**：共 **13 个**（初值 12 个，漏了最末端小孔）：前 8 个为全长槽 `X` 中心均约 **`162.6`**、长 **`19.25–19.35 mm`**，随后 4 个向高 Y 渐短（长 `15.95 / 12.40 / 8.95 / 5.50 mm`，中心 X 依次右移到 `163.79 / 165.04 / 166.26 / 167.53`），最后 1 个微小端孔在 **`(168.80, 96.32)`**。黑芯全宽实测 `~1.3 mm`（`width` 字段，初值 `width=2.0` 略宽；若含冲压圆角边可按 `1.6–1.8 mm` 建槽，不确定度 ±0.3 mm）。完整 13 槽中心/长/宽列表在 JSON `backplate.vent_slots`。

### 6 颗周边螺丝复核（重点修正）
| 编号 | 初值 (X, Y) | 修正值 (X, Y) | 差值 |
| --- | --- | --- | --- |
{chr(10).join(sc_rows)}

- 初值 **6 颗全部有偏移**（均源于失真 `H`）：其中 `S1` 偏左最多（X 差 `-3.79 mm`），`S6` 初值 `[167.45,114.49]` 偏差最大（ΔX `-6.27`、ΔY `-2.01 mm`）。
- 交叉验证几何合理性：修正后 `S3` 与 `S6` 的 `X` 均为 **`173.71 / 173.72`**（原图两螺丝像素 `x_px` 同为 `1042.3 / 1041.8` 竖直对齐，初值却给成 171.85 与 167.45 相差 4.4 mm，明显是 `H` 剪切伪影）；`S1` 与 `S4` 在左缘内外错落（`X=17.26` 与 `4.88`）与原图完全一致。
- 干涉规避：压花多边形到 4 个弹簧垫圈中心的最小距离为 `{em_clear_w}` mm（均远大于垫圈半径 `5.1 mm`），到 6 颗周边螺丝中心的最小距离为 `{em_clear_s}` mm（均大于螺丝头半径约 `2.2 mm`）——**压花与黑槽均绕开螺丝和垫圈**。建模时以垫圈中心保留 `R≥5.1 mm`、周边螺丝中心保留 `R≥2.5 mm` 光面禁布区即可。

### 文字与贴纸
- `GEFORCE`：`x_min=16.51, x_max=64.81, y_min=32.18, y_max=40.42`，中心 **`(40.66, 36.30)`**，宽高 **`48.30 × 8.24`**（初值中心 `(37.75, 37.25)` 偏左约 `2.9 mm`、偏高约 `1.0 mm`）。
- `RTX`（不含 TM）：`x_min=17.03, x_max=36.78, y_min=43.43, y_max=51.24`，中心 **`(26.90, 47.33)`**，宽高 **`19.75 × 7.81`**（初值宽 `24.5` 误把右侧 `TM` 并入；`TM` 位置框已单列在 JSON `RTX.TM_box_xyxy`）。`RTX` 与 `GEFORCE` 左缘基本对齐（`17.03` vs `16.51`）。
- 贴纸四角 `(X,Y)`：**`(16.75,54.48)`、`(60.98,54.80)`、`(60.11,66.70)`、`(16.65,66.36)`**；外接框 **`X∈[16.65,60.98]`（宽 `44.33`）、`Y∈[54.48,66.70]`（高 `12.22`）**，四边与外框基本平行（约 0.4°），圆角约 `1.5 mm`。初值 `X 13.5–59.2, Y 56.3–68.3` 偏左约 `2.5–3 mm`、偏高约 `1.8 mm`（高 `12` 本身正确）。

---

## 3. I/O 金属挡板 `io_bracket`（源图 `expreview_hi1200/io_bracket_ports.jpg`，交叉核对 `ithome_black/it_022.jpg`）

### 平面与 Z 标定依据（不确定度说明）
- 主平面为 **YZ 平面**（法向沿 `X`，挡板平板面约在 `X≈-2.0~-2.9`）。横轴为 **`Y`**，纵轴为 **`Z`**。
- 标定：用 4 个接口外壳亮边上下沿共 8 个非共线点拟合单应。Y 用已知接口中心 `[89.67, 68.68, 47.56, 25.50]`（图中从左到右是 `DP3→DP2→DP1→HDMI`）；Z 比例用外壳 Z 高 `4.3 / 4.4 mm` 对应壳体亮边间距 `50.7 / 52.3 px`（`m_z≈11.8 px/mm`），Z 原点取壳体中心 `Z=9.2`（4 个壳体中心在图中严格共线，残差 <0.2 px = 0.02 mm）。
- **独立 Z 校验**：由此推出壳体下沿下方 PCB 前边在 **`Z≈6.0 mm`**，与已知 PCB 前表面 **`Z=5.9 mm`** 仅差 `0.1 mm`；挡板 `-Z` 侧底边金属外缘落在 **`Z≈4.75 mm`**（靠近 PCB 背面区间，合理）。提示给 HDMI `Z≈8.8` 与 DP `Z≈9.2` 差 0.4 mm，在壳体共线残差与视差内。**Z 向绝对原点不确定度取 `±1.2 mm`**（在要求 ±1~2 mm 内），Y 向及窗间相对位置不确定度 `±0.3 mm`。

### HDMI 验证
**低 `Y=25.5` 是 HDMI 在本图成立**：图中从左到右第 4 个孔（最右，`u_px≈814`）对应 `Y=25.50`，内口底边左右双斜角（`\\_/` 形）、顶边平直，是 HDMI；左起前三个孔仅单角斜切，分别是 `DP3 (89.67)`、`DP2 (68.68)`、`DP1 (47.56)`（从挡板外侧 `-X` 看与正面视图左右相反）。

### 挡板外轮廓与法兰（在 `(Y, Z)`）
- **主平板**：`Z∈[4.75, 30.80]`（Z 向宽 **`26.05 mm`**，双槽宽度！修正 `params.py` 的 `plate_z_min=1.2, plate_z_max=20.4` 单槽 19.2 mm）；高 Y 侧主平面到 **`Y≈104.7`**（`u_px≈195` 折弯线）后向外弯折；低 Y 侧延伸入底部双叉耳区。完整闭合外轮廓顶点表见 `outer_contour_and_flanges.outer_polygon_yz`（叠加青色线完全贴合）。
- **底部双钩耳与 V 口（低 Y 侧，图中右端）**：两矩形钩耳最低伸到 **`Y≈-15.8 mm`**（建议建模取 `hook_bottom_y≈-15.3 mm`，与 IT Home 总高 `138.2=123-(-15.2)` 的 `-15.2` 差 0.6 mm 在圆角/投影误差内）；两耳分别约占 `Z≈21.5–30.2` 与 `Z≈7.4–14.8`，从主体边缘 `Y≈-5` 向外突出约 `10.8 mm`，中间为斜边 V 形缺口（V 底约 `(Y≈-5.0, Z≈18.7)`），耳端圆角 `~1.5–2 mm`。精确折点见 `right_fork_vertices_yz`。
- **高 Y 侧弯折法兰/折耳（图中左端）**：主平面在 `Y≈104.7` 处向 `-X` 弯折出法兰，带 **1 个长圆孔**（像素 `(179,394)`，主平面投影近似 `(Y≈106.8, Z≈19.0)`，因法兰不在主平面内有 ±1.5–2 mm 投影误差）及上下弯折小钩爪。法兰向 `-X` 伸出对应整机含挡板长 `193.5 mm`（外伸 `X≈-13.5`），向上弯折耳片延伸至卡顶 `Y≈120–122`。建模按弯折钣金件处理。

### 散热窗/槽精确列表（共 1 排 7 窗，全在接口 `+Z` 风扇侧）
接口 `-Z` 靠背板/PCB 侧**没有**散热窗。所有窗顶边对齐 **`Z≈27.9–28.1 mm`**；`W1/W2/W3/E1` 底边对齐 **`Z≈12.3 mm`**（全高 `~15.6–15.8 mm`），`N1–N3` 窄短槽底边抬高到 **`Z≈17.3–18.2 mm`**（短高 `~10 mm`）。

| 编号 | y_min ~ y_max (mm) | z_min ~ z_max (mm) | Y 宽 | Z 高 | corner_r (mm) |
| --- | --- | --- | --- | --- | --- |
{chr(10).join(vent_rows)}

（沿 Y 从高到低排列即 `W1→N1→W2→N2→W3→N3→E1`：1 宽窗 19.8 + 2 中宽窗 13.1/13.5 + 1 端窗 6.5 + 3 窄短槽 3.6–4.4。`corner_r` 不确定度约 ±0.5 mm；`W1` 左下角在螺丝 S3 附近有局部避让弧线。）

### 挡板螺丝位置（主平板上共 6 颗）
| 编号 | Y (mm) | Z (mm) | 分类/说明 |
| --- | --- | --- | --- |
{chr(10).join(screw_io_rows)}

- 另有左端弯折法兰上的长圆孔（见上节，不计入这 6 颗平面螺丝）。接口固定/接地类：`S3–S6`（Y 与各接口中心对应，偏差 +0.15~+0.6 mm）；挡板固定类：`S1, S2`（以及 `S3` 等排钉共同起固定接地作用，物理上均为挡板-散热器锁附螺丝，建模可先统一按圆孔/螺丝头建模，头径约 `5.5–6 mm`）。

### 4 个接口开孔（挡板金属冲孔 `bracket_cutout`，蓝框已叠加验证）
| 接口 | Y 中心（已知标称） | 冲孔 Y 中心 / Y 宽 | Z 中心 / Z 高 |
| --- | --- | --- | --- |
"""
for p in io["ports"]:
    bc = p["bracket_cutout"]
    md += f"| {p['kind']} | {p['known_Y_center']:.2f} | {bc['y_center']:.2f} / {bc['y_width']:.2f}（Y∈[{bc['y_min']:.2f},{bc['y_max']:.2f}]） | {bc['z_center']:.2f} / {bc['z_height']:.2f}（Z∈[{bc['z_min']:.2f},{bc['z_max']:.2f}]） |\n"

md += """
- 注：`bracket_cutout` 是挡板金属板上的实际冲孔外沿（含壳体侧耳避让槽），DP 冲孔 Y 宽约 `15.8–17.1 mm`（受斜视角壳体遮挡读数偏内约 0.5 mm，真实冲孔约 `16.5–18 mm`）、HDMI 冲孔约 `15.3 mm`（壳体 14.0 mm）。连接器壳体尺寸（DP 主宽 `13.8`、耳宽 `15.9`、Z 高 `4.3`；HDMI 宽 `14.0`、Z 高 `4.4`）已另列 JSON `connector_shell_outer`，建模时建议按“挡板冲孔 ≥ 壳体名义外廓 + 0.5–1.0 mm 间隙”配合，避免干涉。
"""

open(f"{TRACE}/exterior_profiles.md", "w", encoding="utf-8").write(md)
print("Wrote exterior_profiles.md, chars =", len(md))
print("Files check:")
for fn in ["exterior_profiles.json", "exterior_profiles.md", "verify_front.png", "verify_backplate.png", "verify_io.png", "ext_finalize_all.py"]:
    p2 = f"{TRACE}/{fn}"
    print(" ", fn, os.path.exists(p2), os.path.getsize(p2) if os.path.exists(p2) else -1)
