# 带保险丝的 IEC C14 品字插座（DB-14-F1 类，10A 250VAC）高保真建模资料说明

## 1. 交付成品与结论

- **FreeCAD 原生组件**：`cad/components/IEC_C14_Fused_DB14F1.FCStd`
  - 根对象：`ComponentRoot`（`App::Part`），`ComponentKey = "IEC_C14_Fused_DB14F1"`，支持 `App::Link` 直接链接。
  - 文件 SHA-256：`7b114ca1075ccf93b94aa208f35325d75e632e120b201a9960eaa9cc95695c9d`
- **一键生成/渲染脚本**：`scripts/build_iec_c14_fused.py`
- **多角度预览与对比叠图目录**：`previews/iec_c14_fused/`
- **验证结论**：全部检查通过（`all_ok = True`）。

### 先回答“这玩意儿之前有建模过吗”

**以前确实建过一款相近题材的带保险盒 C14 模型，但它并不是按你这张图做的，而且把接口类型都建错了，绝对达不到“完全一致”。因此本次没有恢复或复用旧文件，而是按你给的尺寸图、实物图重新精确建模。**

旧模型证据与去向（本次均未改动、未恢复）：

- 旧组件文件：`cad/components/rebuilt/IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd`
  - 在 commit `d584aab`（2026-12-26，`chore: archive rebuilt ITX200 CAD components`）入库；
  - 在 commit `65f9fbf`（2026-12-27，`整理 CAD 目录并标准化 I/O 挡板与机箱后板配合`）被从工作区删除；
  - git 历史对象仍可用 `git show 65f9fbf^:cad/components/rebuilt/IEC_C14_DUAL_NO_WIRE_ASTRA.FCStd` 读取。
- 旧构建脚本：`scripts/iec_c14_dual_astra.py`（仍在工作区，未改动）。
- 旧参考目录：`references/psu/iec_c14_combined/`（`reference-01.jpg`、`reference-02.jpg`、`reference-03.jpg`、`SOURCES_AND_DIMENSIONS.md`）。
- 旧预览目录：`previews/psu/oem_fan_c14_v3/`。
- 项目中另外两处不同 C14 工作（与本任务不同，勿混淆）：`scripts/fix_parts/psu_c14/c14_model.py`（FLEX 电源尾部无保险盒裸 C14，按 IEC 标准尺寸建）、`references/iec_c14/`（IEC 60320-1 标准 PDF 与 C14 标准页截图）。

### 旧模型与新模型的具体差距（依据旧脚本 `scripts/iec_c14_dual_astra.py` 实测参数）

| 项目 | 旧模型（`iec_c14_dual_astra.py`） | 本新模型（精确建模） |
|---|---|---|
| 正面接口类型 | 建的是 **母插弹簧方孔**（`well` 方孔加细弹簧导轨色条，标签原文 `Three female spring contact sets`），不是公插销 | **IEC C14 三根公插片**：截面 `2.0 × 4.0 mm`（镀镍黄铜），末端 `1.5 mm` 倒角至 `1.0 × 2.3 mm` 尖平面 |
| 插销位置与长度 | L/N 中心 `Z=13.4`、PE `Z=19.6`（垂直间距目估 `6.2`，脚本注明 `scaled from reference`），且做成凹孔内弹簧条 | L/N（N/L）`Z=19.85`、PE `Z=23.85`（PE 高出 `4.00`），自腔底 `Y=11.5` 起短销长 **`12.0`**（标 `12^{+1}_{-0.5}`）、PE 长 **`15.0`**（标 `15^{+0.5}_0`） |
| 腔体截面与位置 | `keyed` 底边在 `Z=7.1`、高 `17.7` 的普通六边形，偏下约 `7 mm` | **盾形腔**：宽 `24.00`、高 `16.00`（`Z 14.0..30.0`）、顶角 45° 斜边（顶平 `X=±7`）、底角 `R2.0`；腔底 `Y=11.50`（腔深 `16.5`，在标称 `17^{+0}_{-1}` 公差内，且与剖面 A–A 绘制位置完全一致） |
| 腔体内部与插销导向 | 光腔切深 `10.0`，3 个简化方孔 `4.7×7.2` | 三组腔底 **`5.0×6.0 R0.5` 浅根部方环**（高仅 `2.5 mm`，位于 `Y=9.0..11.5` 贴腔底处，内孔 `2.4×4.4 R0.3` 不碰插销；插销外露段完全裸露不被包覆）、腔顶 **两条 U 形凸筋**（`X=±6.0`、宽 `2.0`、底圆弧 `R1.0` 至 `Z=27.0`）、腔底下方 **`4.0 mm` 宽矩形凸舌** |
| 机壳截面 | 把面板开孔尺寸 `27.00 × 31.50` 当成机壳矩形截面 | 机壳真实截面为 **`27.00 × 31.00` 八角形**（上下斜角，上下平边 `Z=1.0 / 32.0`）；`27.50 × 31.50 R2.00` 是 **`PANEL CUT-OUT` 面板开孔尺寸** |
| 法兰、前框与深度链 | 法兰厚 `2.6`、前框凸出 `1.2`（最前 `Y=-1.2`），`20.5` 壳深从法兰背 `Y=0` 后 `2.6` 起算，导致机壳后到 `Y=23.1`、后插片尖到 `Y=33.1`，保险盖前到 `-1.8`，总深达约 `34.9 mm` | 法兰板厚 **`3.00`**（`Y -3.0..0`）带正面周边倒角斜面；双层圆角前框台阶 `28.5×31 R2.5` + `27.5×30 R2.0`，最前面 **`Y=-5.00`**；`20.5` 尺寸界线从前框面 `Y=-5` 量到机壳后平面 **`Y=+15.5`**；后插片尖在 **`Y=+25.50`**（再伸标注 `10.0`），裸机总包络深度精确为 **`30.50 mm`** |
| 法兰外形与安装孔 | 尖角六边形、仅 `Ø3.5` 光孔（刻意排除沉孔变体） | 包络严格 **`44.20 × 33.00`**、角部圆角（侧尖 `R1.8`、上下角 `R2.0`）、正面平行内六角倒角棱线；`2-Ø3.50` 孔距 `36.00`、孔高 `Z=16.5`，正面 **`Ø6.00 × 1.25` 沉头窝**（对应正视同心外圆与实物沉孔） |
| 保险盖与内部件 | `24.0×6.1` 盒子加 3 根小色条（`Simplified fuse drawer marks`），无文字、无熔管、无保险夹 | 独立抽屉组 **`Grp_Fuse_Drawer`**：`24.50 × 8.60` 前盖、两个圆角方框凹槽 + 中间横框凹槽 + 细外框线，正向凹刻 **`USE ONLY WITH 250V FUSE`**（字高 `1.39 mm`、总宽 `20.6 mm`）；内为敞口托盘，装 **`5×20 mm` 玻璃保险管**（全长 `20.0`、镀镍铜帽 `Ø5.0`）与 **2 枚磷铜保险夹**；整组沿 `-Y` 平移即可拉出，零重叠 |
| 后插片三维位置与孔形 | 后插片放在 `(±7, 13.4)` 和 `(0, 19.6)`（直接沿用错误前孔高度），圆孔 `Ø2.5` | 经用户 BL+SV、官方仰视图+剖面 A–A、高清尾照 PnP 四方交叉锁定：**`(X=0, Z=26.90)`、`(X=+7.00, Z=16.80)`、`(X=+8.50, Z=4.28)`**；宽 **`4.80`**、厚 **`0.80`**，末端 `1.1 mm` 倒角至 `3.0` 宽尖平面；**相切直线 + 大圆弧精确水滴孔**（孔宽 `~2.64 mm`，沿 `Y` 范围 `21.06..24.22 mm`） |
| 尾部隔筋、铜排、铆钉、圆孔、压字 | 无（只有 3 个小方块底座） | 后盖 **4 个独立凹槽与隔筋墙**（截面来自官方 `rear_int` 矢量）、异形 **`连接片 DB-14-FP`**（台阶 + 两端倒角铜排）、5 颗带十字槽铆钉（**单实体逐面配色**：镀锡铆帽 + 槽内黄铜金十字，无重叠嵌件）、后表面 **`Ø5.0` 圆孔**、凹刻 **`L` / `W` / `N`** 标识 |
| 外接线束 | `RearWiresOmitted = True`，完全不建线 | 独立可选组 **`Grp_Wire_Harness_Optional`**（母插簧端子 + 半透明护套 + 红/蓝/黑引线，与 `user_photo_xh.png` 右侧带线款对应）；**默认隐藏**，使默认包络与裸插座尺寸图严格一致 |

---

## 2. 坐标系约定（单位：mm）

- **`X`**：用户正视图 FV 的左右方向（向右为正，对称中心 `X=0`）。
- **`Z`**：用户正视图 FV 的高度方向（向上为正，**法兰底面 `Z=0`**，法兰顶面 `Z=33.00`）。
- **`Y`**：深度方向，**`+Y` 指向尾部插片伸出方向（朝机箱内部/导线端）**，**法兰背面 `Y=0`**。
- 由尺寸链推得的精确基准平面：
  - 前框最前面 / 保险盖正面：`Y = -5.00`（对应侧视 `3` 法兰厚 + `2` 前唇台阶，总前凸 `5.0`）；
  - 法兰板：`Y ∈ [-3.00, 0.00]`；
  - 机壳后平面（后凹槽槽底面）：`Y = +15.50`（前框最前面 `-5.00` 到 `+15.50` 恰好是标注总深 **`20.5`**；官方矢量仰视图绘制值为 `20.506`，用户侧视 `20.5` 尺寸界线也从最前面 `x=684` 量到机壳后 `x=936`）；
  - 尾部隔筋/外框顶面：`Y = +17.00`；
  - 后插片尖端平面：`Y = +25.50`（距机壳后平面 `15.50` 恰好 **`10.0`**）。
- **默认（抽屉闭合、线束组隐藏）组件解析包围盒**（`optimalBoundingBox(useTriangulation=False)`）：
  - `X ∈ [-22.10, +22.10]` → **`XLength = 44.20 mm`**
  - `Z ∈ [0.00, 33.00]` → **`ZLength = 33.00 mm`**
  - `Y ∈ [-5.00, +25.50]` → **`YLength = 30.50 mm`**（= `20.5 + 10.0`）

> 注：FreeCAD 默认 `optimalBoundingBox()` 使用三角网格估算，在放样倒角曲面上有约 `0.24 mm` 的数值外扩；脚本与验证统一使用解析模式 `optimalBoundingBox(False, False)`，精确值为 `0.00` 误差。

---

## 3. 面板开孔尺寸（给机箱后板开孔/装配使用，非常重要）

用户图纸右下角视图与官方 PDF 的 `PANEL CUT-OUT` 明确给出的是**机箱面板开孔**，不是机壳本体尺寸：

- 开孔形状：圆角矩形 **`27.50 mm`（宽，沿 `X`）× `31.50 mm`（高，沿 `Z`）**，四角 **`R2.00`**。
- 安装孔：**`2-Ø3.50 mm`** 通孔，孔距 **`36.00 mm`**（即孔心在开孔中心左右各 `±18.00 mm`）。
- 孔心高度：位于开孔矩形的**水平中心线上**（用户 CO 图实测矩形上下 `774.5 / 1059.5`、孔中线 `917.0`，正好居中）。
- 与本插座的配合关系（本组件坐标系下）：
  - 开孔中心对准 `(X=0, Z=16.5)` 时，开孔 `Z` 范围是 **`0.75 .. 32.25`**，机壳本体 `Z` 范围是 **`1.00 .. 32.00`** → **上下各留 `0.25 mm` 装配间隙**；
  - 宽度方向开孔 `X` 范围是 **`±13.75`**，机壳本体 **`±13.50`** → **左右各留 `0.25 mm` 装配间隙**；
  - 法兰（`44.20 × 33.00`）贴紧机箱后板外侧面盖住开孔（上下各压边 `0.75 mm`），两颗 `M3` 螺钉穿过法兰 `Ø3.5` 孔（沉孔在外侧）拧入机壳后板螺纹孔/铆螺母（后板螺纹孔中心距 `36.00 mm`，孔高与插座中心 `Z=16.5` 同高）。
  - 若机壳误做成旧模型的 `31.50` 高，放进 `31.50` 高开孔将变成零间隙干涉——这也是旧模型不适合直接装进机箱的原因之一。

---

## 4. 尺寸来源与取值原则（标注数字优先于绘制像素比例）

你要求“必须完全一致”，因此建模遵循：**图纸上印刷标注的公称尺寸一律严格按标称值建模；图上未直接给数字的位置，用官方纯矢量工程图坐标、用户图纸亚像素标定、高清实物照片多视图联合测量确定，并用多种独立来源交叉验证。**

测量中确认：你提供的四视图（以及 HCTL 原图）个别未按标称比例绘制的局部存在 2~5% 绘制偏差（例如用户侧视图 `20.5` 尺寸界线间距 `252 px`、按 `31.00` 高度比例 `12.016 px/mm` 换算对应约 `21.0` 而非 `20.5`；侧视插片直线尖画在约 `8.9 mm` 深处，而 `10.0` 标注界线在 `10.0` 位置；正视 `33.00` 高度按 `9.3333 px/mm` 精确，但侧视法兰竖线画高约 `31.5`）。本模型一律按**尺寸界线所指的基准面 + 印刷公称数字**取值。

| 参数 | 模型采用值（mm） | 来源与精度说明 |
|---|---|---|
| 法兰宽 × 高 | `44.20 × 33.00` | 图上直接标注；圆角后实际外包络精确 `44.20 × 33.00`（解析包围盒验证） |
| 法兰厚 / 前凸台阶 | `3.00` / `2.00`（最前 `Y=-5.00`） | 标注 `3`（官方 `3`、左下侧视 `5` 与 `3` 界线）；前唇 `2.0` 由用户侧视 `684→707.5`（`23.5 px / 12.016` ≈ `1.95`）与 `5 - 3 = 2.0` 双重确认 |
| 前框两层圆角矩形 | 外 `28.50 × 31.00 R2.5`（`Z 1..32`），内 `27.50 × 30.00 R2.0`（`Z 1.5..31.5`） | 外框宽标注 `28.5`（HCTL `28.5±0.2`）；直线段切点实测 `Z 3.5..29.5`，精确对应 `R2.5`（底 `1+2.5=3.5`）与 `R2.0`（底 `1.5+2=3.5`） |
| 机壳本体截面 | `27.00 × 31.00` 八角形（`X ±13.5`，`Z 1..32`，顶平 `±6.7`，底平 `±11.0`，侧竖直段 `Z 3.5..25.2`） | 宽标注 `27.00`（`27±0.2`），高由 `31.00` 标注及侧视本体上下界线确定；八角斜角顶点取自官方矢量直线交点 |
| 本体深度 `20.5` | 前框面 `Y=-5.0` 到机壳后平面 `Y=+15.5` | 标注 `20.5`（用户侧视 `20.5` 界线在 `684` 与 `936`；官方矢量仰视图实测 `20.506`） |
| 后插片伸出 `10.0` | 机壳后平面 `Y=15.5` 到插片尖 `Y=25.5` | 用户侧视标注 `10.0`（插片总尖包络含末端 `1.1 mm` 倒角） |
| 安装孔与沉孔 | `2-Ø3.50`，孔心 `(±18.00, 16.50)`，沉头 `Ø6.00` 深 `1.25`（45°） | 标注 `36.00`、`Ø3.5`；孔高 `Z=16.5`（正中 `33/2`）；沉孔外圆实测 `Ø6.00`（半径 `28.0 px / 9.3333`） |
| 前腔盾形 | 宽 `24.00`（标注 `24.00`）、高 `16.00`（标注 `16.00`，`Z 14..30`）、顶斜边 `(±12,25)→(±7,30)`、底角 `R2.0` | 标注 `24.00`、`16.00`；底平线像素实测 `X=±10.0`（对应 `R2.0`）；斜边实测斜率 `-1` |
| 腔深与腔底 | `Y_floor = 11.50`，自前框面腔深 `16.50`（标注 `17^{+0}_{-1}`） | 官方剖面 A–A 尺寸界线绘制位置精确为 `16.50 mm`（位于公差带 `[16.0, 17.0]` 中值），取绘制精确值使内部插销根位置与剖面重合 |
| 前插销截面与倒角 | `2.00 × 4.00`，末端 `1.50 mm` 倒角至 `1.00 × 2.30` | 官方正视/剖面矢量实测（销宽 `5.22 pt / 2.6333 = 1.98`、高 `10.56 pt = 4.01`、倒角长 `1.50`、尖平面高 `2.28≈2.3`、宽 `1.0`） |
| 前插销中心与长度 | L 短销 `(-7.0, 19.85)`、N 短销 `(+7.0, 19.85)`（长 `12.0`）；PE 长销 `(0, 23.85)`（长 `15.0`） | 标注 `14.00±0.2`（L/N 间距）、`12`、`15`；垂直间距 `4.00`（官方 `4±0.1`）；中心高由矢量标定 `19.85 / 23.85` 与用户 FV 像素双重核对 |
| 腔底浅方环 / U 筋 / 凸舌 | 浅方环外 `5.0×6.0 R0.5`、内孔 `2.4×4.4 R0.3`，高 `2.5`（`Y=9.0..11.5` 仅贴腔底根部）；U 筋中心 `X=±6.0`、宽 `2.0`、底至 `Z=27.0`；凸舌 `X ±2.0`、`Z 12.9..15.6` | 正视 `5×6` 外框直线端点精确位于 `±(xc±2.5)`；剖面 A–A 在 `Y=-5..11.5` 内无深套筒剖面线、高清实物照插销杆身大面积裸露，故方环只保留根部浅凸环（插销 L/N 在环前裸露 `9.5 mm`、PE 裸露 `12.5 mm`，占销长 `~80%` 以上） |
| 保险盖正面 | `24.50 × 8.60`（`X ±12.25`，`Z 3.08..11.68`），前表面 `Y=-5.00` | 用户 FV 像素标定（左右框线 `199.5 / 428.5`、上下 `416.0 / 496.25`） |
| 保险盖方框与横框 | 左方框 `[-8.45,-4.55]×[6.25,10.95]`，右对称，中横框 `[-4.55,4.55]×[7.20,10.00]`，凹槽宽 `0.22`、深 `0.14` | 用户 FV 实测线段换算毫米 |
| 保险盖刻字 | `USE ONLY WITH 250V FUSE`，大写字高 `1.39`，中心 `(X=0, Z=4.66)`，总宽 `20.6`，凹深 `0.14` | 用户 FV 字高实测 `13 px / 9.3333 = 1.39`、行范围 `475..488`、总宽实测约 `20.6`；用 `transformGeometry` 仅沿 X 精确缩放总宽，保证不超出保险盖内框 |
| 后插片 `(X, Z)` | `(0, 26.90)`、`(+7.00, 16.80)`、`(+8.50, 4.28)` | 四源交叉唯一确定：① 用户 SV 高度像素实测 `26.90/16.80/4.29`；② 用户 BL 与官方 BL 共同给出 `X` 宽边 `-2.4..2.4`、`4.6..9.4`（被遮）、`6.1..10.9`，且 `X=8.5` 遮挡 `X=7.0`（要求 `Z(8.5) < Z(7.0)`）；③ 官方剖面 A–A（`X=0` 切面）顶部被剖后插片高度实测 `Z 26.48..27.30`（中心 `26.89`）；④ 高清尾照 `img_10` 相机 PnP（限制相机必须在插座后方 `C_y>60` 的物理约束下，`36` 种排列中该组合 RMS 最小，其余错配误差大一个数量级；完整三维插片轮廓投影叠到尾照上全部贴合，见对比图） |
| 后插片截面与水滴孔 | 宽 `4.80`（标注 `4.80±0.1`）、厚 `0.80`（标注 `0.80`），末端 `1.1 mm` 宽由 `4.8` 收至 `3.0`；水滴孔半径 `R=1.32`、圆心 `Y=22.38`、切线尖至 `Y=24.22`（圆头底端 `Y=21.06`） | 宽/厚为图上标注；水滴孔位置按用户 BL 图 `X=0` 插片孔轮廓逐行像素实测（孔外轮廓顶 `y=1098.5`、底 `y=1135`、最宽行 `y=1113` 间距约 `31 px`）换算，误差 `<0.05 mm` |
| 铜排与铆钉/圆孔 | 铜排按 `rear_int` 实测多边形（`X=-Xv`），厚 `0.80`；圆孔 `Ø5.0` 于 `(0, 7.20)`（盲孔底 `Y=13.0`）；5 组铆钉位置见第 5 节表 | 官方 `rear_int` 纯矢量坐标（比例 `s=2.633333 pt/mm` 经 `36.0` 孔距标定），并经尾照投影验证全部命中 |

### 图上未直接标注的内部/非外观细节的取舍（如实说明）

- **尾部隔筋槽壁高度**：后凹槽槽底严格在机壳后平面 `Y=15.50`（`20.5` 尺寸界线所指平面）；侧视图显示后部凹槽壁和内部端子块凸出高度在 `Y≈16.5~18.4` 之间分段分布。本模型统一取外隔筋/外框顶面 `Y=17.0`、铆钉头顶面 `Y=16.90`，外观层次与 `img_10` 一致；个别内部小块在侧视图中的细碎台阶（约 `1 mm` 高差）未逐一做成独立凹凸。
- **凹槽与金属件的装配间隙**：尾部四个凹槽（三个端子腔 + 铜排槽）轮廓取自官方 `rear_int` 矢量图（`X=-Xv`），为避免塑料与金属实体产生体积干涉，凹槽在金属外包络外留了 `0.3~0.4 mm` 塑料槽壁退距，并在后插片穿出隔筋处开了 `5.2×1.2 mm` 的矩形让位孔（宽 `4.8`、厚 `0.8` 插片与塑料壁间留约 `0.2 mm` 间隙），保证两两干涉体积严格为 `0`。
- **尾部压印小字**：尾部外框压字建了清晰可见的 `L`、`W`、`N`（位置与官方 `rear_int` 及高清尾照对应）；尾部内部平面上的细小压印文字（如 `10A 250V~`、`DB-14-F`、`250V~ 6.3A 2.5W` 等）因尺寸微小且处于非外观主视面，未做立体刻字，不影响装配包络与主特征。
- **后插片根部连接方式**：照片与剖面显示前插销与后插片之间通过端子脚垫+铆点过渡（L 形弯折端子）。本模型将每根后插片与其脚垫做成单一 L 形 `Solid`（`DB-14-D`），外部可见插片位置 `(X, Z)` 严格按四源交叉测量值建模；壳体内部不可见的内部连接段按不干涉、不外露原则收在凹槽脚垫内。

---

## 5. 组件结构分组与零件清单

所有几何零件均为 **独立有效的 `Part::Feature` 实体（`Solid`）**，不依赖相互重叠的色块来伪装细节；分组统一使用嵌套 `App::Part`（与 `MORNSUN_LOF350_20Bxx` 一致），`ComponentRoot.Shape` 汇总所有**默认可见**叶子实体、不重复计数，也不包含默认隐藏组。

| 内部名称 | 标签 | 所属分组 | 默认可见 | 实体数 | 面数 |
|---|---|---|---|---|---|
| `Base_Housing_PBT` | DF-14-F1 基座（PBT 黑色，含法兰沉孔/腔体/根部浅方环/尾部隔筋） | `Grp_Housing_Base` | 是 | 1 | 227 |
| `Pin_PE_Long_15mm` | DB-14-FC 长插销 PE（黄铜镀镍，15 mm） | `Grp_Front_Pins_Ni` | 是 | 1 | 10 |
| `Pin_L_Short_12mm` | DB-14-FD 短插销 L（黄铜镀镍，12 mm） | `Grp_Front_Pins_Ni` | 是 | 1 | 10 |
| `Pin_N_Short_12mm` | DB-14-FD 短插销 N（黄铜镀镍，12 mm） | `Grp_Front_Pins_Ni` | 是 | 1 | 10 |
| `Fuse_Drawer_Body_PA66` | DB-14-FG 保险盖/抽屉体（PA66 黑色，含刻字与方框凹槽） | `Grp_Fuse_Drawer` | 是 | 1 | 403 |
| `Fuse_Glass_5x20` | 5×20 玻璃保险管管身（250V 6.3A） | `Grp_Fuse_Drawer` | 是 | 1 | 3 |
| `Fuse_EndCap_Left` | 保险管镀镍铜帽（左） | `Grp_Fuse_Drawer` | 是 | 1 | 4 |
| `Fuse_EndCap_Right` | 保险管镀镍铜帽（右） | `Grp_Fuse_Drawer` | 是 | 1 | 4 |
| `Fuse_Clip_Left` | DB-14-FJ 保险夹（磷铜镀锡，左） | `Grp_Fuse_Drawer` | 是 | 1 | 6 |
| `Fuse_Clip_Right` | DB-14-FJ 保险夹（磷铜镀锡，右） | `Grp_Fuse_Drawer` | 是 | 1 | 6 |
| `Rear_Terminal_A_X0_Z26_9` | DB-14-D 端子 A（PE 侧，X=0, Z=26.90） | `Grp_Rear_Terminals_Tin` | 是 | 1 | 17 |
| `Rear_Terminal_B_X7_Z16_8` | DB-14-D 端子 B（N 侧，X=+7.00, Z=16.80） | `Grp_Rear_Terminals_Tin` | 是 | 1 | 17 |
| `Rear_Terminal_C_X8_5_Z4_28` | DB-14-D 端子 C（保险丝侧，X=+8.50, Z=4.28） | `Grp_Rear_Terminals_Tin` | 是 | 1 | 17 |
| `Link_Strap_DB14_FP` | DB-14-FP 连接片（黄铜镀锡铜排） | `Grp_Link_Strap_Tin` | 是 | 1 | 10 |
| `Rivet_C4_PE` | 铆钉 C4（PE 端子铆点） | `Grp_Rivets` | 是 | 1 | 15 |
| `Rivet_C2_N` | 铆钉 C2（N 侧端子铆点） | `Grp_Rivets` | 是 | 1 | 15 |
| `Rivet_C0_Fuse` | DB-14-FT1 保险管铆钉（左/+X 侧） | `Grp_Rivets` | 是 | 1 | 15 |
| `Rivet_C3_StrapTop` | 连接片上端铆钉 | `Grp_Rivets` | 是 | 1 | 15 |
| `Rivet_C1_StrapBot` | DB-14-FT1 保险管铆钉（连接片下端） | `Grp_Rivets` | 是 | 1 | 15 |
| `Receptacle_Terminal_A_PE` | 母插簧压接端子 A_PE | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 21 |
| `Terminal_Protect_Sleeve_A_PE` | 插簧绝缘护套 A_PE | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 18 |
| `Power_Lead_Wire_A_PE` | 电源引线 A_PE | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 3 |
| `Receptacle_Terminal_B_N` | 母插簧压接端子 B_N | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 21 |
| `Terminal_Protect_Sleeve_B_N` | 插簧绝缘护套 B_N | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 18 |
| `Power_Lead_Wire_B_N` | 电源引线 B_N | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 3 |
| `Receptacle_Terminal_C_F` | 母插簧压接端子 C_F | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 21 |
| `Terminal_Protect_Sleeve_C_F` | 插簧绝缘护套 C_F | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 18 |
| `Power_Lead_Wire_C_F` | 电源引线 C_F | `Grp_Wire_Harness_Optional` | 否（可选组默认隐藏） | 1 | 3 |

### 分组操作说明

1. **链接进机箱总装（`App::Link`）**：
   ```python
   import FreeCAD as App
   doc = App.getDocument("AC_DC_Full_Hight_GPU")  # 以你已打开的总装文档名为准
   comp_doc = App.openDocument(r"<仓库绝对路径>/cad/components/IEC_C14_Fused_DB14F1.FCStd")
   link = doc.addObject("App::Link", "Inlet_IEC_C14_Fused")
   link.setLink(comp_doc.getObject("ComponentRoot"))
   doc.recompute()
   ```
   链接保留逐面 `DiffuseColor` 配色与可见性设置（默认不带线束）。调整位置只改链接的 `LinkPlacement`。
2. **拉出 / 推回保险抽屉**：
   - 抽屉盖、抽屉体、玻璃保险管、两端铜帽、2 枚保险夹全部放在 `Grp_Fuse_Drawer` 组内。
   - 拉出：将 `Grp_Fuse_Drawer` 的 `Placement.Base.y` 减去拉出行程（例如减 `16.0 mm` 为维修拉出态，减 `17.5 mm` 可完全脱出前端口）。推回：将 `Placement.Base` 恢复为 `(0, 0, 0)`。
3. **显示可选带线线束（对应商品图右侧带线款）**：
   - 将 `Grp_Wire_Harness_Optional` 的 `Visibility`（及 `ViewObject.Visibility`）设为 `True`，同时把其组内 9 个子零件的 `Visibility` / `ViewObject.Visibility` 也设为 `True` 即可（渲染预览脚本 `render_previews` 里有现成开关写法，可仿照调用）。
   - 默认保存状态该组与组内全部子件均为隐藏，隐藏时不参与默认包络和 `ComponentRoot.Shape` 实体计数。

---

## 6. 配色方案（按实物照片与官方 BOM 材料/表面处理）

| 零件类别 | BOM 材料与表面处理 | 模型配色（RGB 0~1）与显示设置 |
|---|---|---|
| 基座外壳 `DF-14-F1` | PBT 黑色（BOM 表写 PBT；同页 Rating 文字另写 `Body Material: PC 94V-2~0`，实物均为黑色阻燃塑壳） | 主体黑色 `(0.145,0.15,0.165)`；对单实体内部做**逐面深浅分区**模拟照片光影：根部浅方环前端面略亮 `(0.215,0.22,0.24)`、型腔内壁/腔底吸光暗部 `(0.062~0.095)`、法兰倒角斜面高光 `(0.20,0.205,0.22)`、前框台阶亮边 `(0.175,0.18,0.198)`；`Flat Lines` 细灰线，方便在 CAD 里看清黑色深腔内部结构 |
| 保险盖/抽屉 `DB-14-FG` | 环阻 PA66 黑色 | 黑色 `(0.12~0.135)`；方框横框凹槽面略亮灰 `(0.27)`、刻字凹槽面 `(0.33)`，单实体无重叠嵌件，刻字正向清晰可读 |
| 前长/短插销 `DB-14-FC` / `DB-14-FD` | 黄铜 镀镍 | 亮镍银 `(0.86, 0.88, 0.91)` |
| 后部端子 `DB-14-D` ×3 | 黄铜 镀锡 | 锡银 `(0.86, 0.88, 0.91)` |
| 连接片 `DB-14-FP` ×1 | 黄铜 镀锡 | 亮锡银 `(0.88, 0.90, 0.92)` |
| 保险夹 `DB-14-FJ` ×2 | 磷铜 镀锡 | 磷青铜锡色 `(0.80, 0.82, 0.85)` |
| 保险管铆钉 `DB-14-FT1` 等铆点 | 黄铜 镀锡（实物十字压点处露出黄铜金色） | 单实体十字凹槽，铆帽面镀锡银 `(0.86,0.88,0.91)`，十字槽内面逐面黄铜金 `(0.86,0.64,0.20)` |
| 玻璃保险管（按丝印 `250V~ 6.3A 2.5W` 为 `5×20` 规格） | 玻璃管体 + 镀镍铜帽 | 管身浅青玻璃色 `(0.72,0.84,0.88)` 半透明（`Transparency=25`），铜帽亮银 `(0.87,0.89,0.92)` |
| 可选外接线束 | 母插簧镀锡 + 护套 + PVC 线（红/蓝/黑） | 端子锡银、护套半透明白灰（`Transparency=30`）、电线红 `(0.82,0.09,0.09)` / 蓝 `(0.08,0.26,0.84)` / 黑 `(0.10,0.10,0.12)` |

> 落盘格式说明：FreeCAD 26.3 原生把逐面颜色存为 `ShapeAppearance` 材质列表（`ViewObject.DiffuseColor` 读写映射一致）。落盘重开审计已验证全部 28 个特征的 `DiffuseColor` 长度与 `ShapeAppearance` 材质数均严格等于各自面数。

> 配色模拟真实黑色注塑件在侧光/环境光下的明暗关系（纯头灯 `Shaded` 下所有 `-Y` 朝向黑面亮度相同，会让深腔与隔板糊成一块黑板），所有明暗面仍属同一黑色塑壳色相，未添加任何多余实体面片。

---

## 7. 官方规格与 BOM（来自 HCTL `DB-14-F1` 矢量 PDF）

来源：立创商城商品 `C2885796`（HCTL / 华灿天禄 `DB-14-F1`，商品页 `https://item.szlcsc.com/3096698.html`）。

### 电气与机械额定参数（PDF `Rating` 栏原文整理）

- 额定电流电压：`10A 125V AC UL, cUL`；`10A 250V AC VDE 3C KC`（图上亦压印 `10A 250V~`）。
- 保险丝规格：`Fuse: 250V AC 6.3A 2.5W`（实物背面压印 `250V~6.34A 2.5W` 变体字样，保险管按标准 `5×20 mm` 建模）。
- 插拔力：`Insert And Extract Force: 1.36kgf ~ 6.8kgf`。
- 端子强度：`Terminal Strength: ≥60N`。
- 机械寿命：`Operating Life: ≥6000 cycles`。
- 耐压：`Between all terminals: 2500VAC (50-60Hz) 1min`；`Terminals to Base: 3750VAC (50-60Hz) 1min`。
- 漏电流：`Leakage Current: 1mA`（原文标注值）；绝缘电阻：`Insulation Resistance: ≥100MΩ 500V DC`。
- 公差表：`X.X ±0.30`，`X.XX ±0.20`，`X.XXX ±0.10`，角度 `±3.0°`；投影法：第三角投影符号。

### BOM 对照（PDF 右下 BOM 8 项）

| 序号 | 图号 | 名称 | 材料 | 表面处理 | 数量 | 本模型对应对象 |
|---|---|---|---|---|---|---|
| 1 | DF-14-F1 | 基座 | PBT | 黑色 | 1 | `Base_Housing_PBT`（含前框、腔体、根部浅方环、尾部隔筋一体成型几何） |
| 2 | DB-14-FG | 保险盖 | PA66 | 黑色 | 1 | `Fuse_Drawer_Body_PA66`（连同抽屉体一起建模，可整体拉出） |
| 3 | DB-14-FC | 长插销 | 黄铜 | 镀镍 | 1 | `Pin_PE_Long_15mm` |
| 4 | DB-14-FD | 短插销 | 黄铜 | 镀镍 | 2 | `Pin_L_Short_12mm`、`Pin_N_Short_12mm` |
| 5 | DB-14-FJ | 保险夹 | 磷铜 | 镀锡 | 2 | `Fuse_Clip_Left`、`Fuse_Clip_Right` |
| 6 | DB-14-D | 端子 | 黄铜 | 镀锡 | 3 | `Rear_Terminal_A_X0_Z26_9`、`Rear_Terminal_B_X7_Z16_8`、`Rear_Terminal_C_X8_5_Z4_28` |
| 7 | DB-14-FT1 | 保险管铆钉 | 黄铜 | 镀锡 | 2 | 5 个可见十字铆点中对应保险管回路的铆钉已含在 `Rivet_*` 中；官方 `rear_int` 共画出 5 组 `⊞` 十字压点（含端子脚与连接片两端铆接点），本模型 5 处全部按原图位置建出 |
| 8 | DB-14-FP | 连接片 | 黄铜 | 镀锡 | 1 | `Link_Strap_DB14_FP` |

---

## 8. 参考资料与来源文件归档

目录 `references/iec_c14_fused/`：

- 用户提供的两张原始资料（**原字节复制，未做任何修改，SHA-256 与收到时完全一致**）：
  - `user_drawing.png`（`1200×1338`，四视图尺寸图；SHA-256 `04e27f37b2d4cc430430840aae703460be84a50ad0ea6098769c219e8cb4aeb7`）
  - `user_photo_xh.png`（`1200×1200`，讯华微电子“全铜品字插座带保险丝”商品图；SHA-256 `0913063f5423c97a3bf8792c690faa6a212460488345adb0eb36897a0abae59c`）
- 官方矢量工程图与规格书（`official/`）：
  - `HCTL_DB-14-F1_datasheet.pdf`：深圳市华灿天禄电子有限公司（HCTL / LECI）`DB-14`（电源插座）`DB-14-F1` 工程图，版本 A，第三角投影，带工程专用章；**纯矢量线条与矢量字形（无文字对象），内部结构尺寸可从矢量坐标精确量取**。
    - 来源 URL：`https://atta.szlcsc.com/upload/public/pdf/source/20260708/EF34FB8DC181AF3CBDFCA0728DB3C4F8.pdf`
    - SHA-256：`bffc36ebd8ad55f9335502a8fd46efb633988d6b9b4d2a1387de79bb929f129b`
  - `HCTL_DB-14-F1_datasheet_500dpi.png`：PDF 首页 500 dpi 渲染图（便于快速查阅）。
- 高清实物照片（`photos/`）与 `sources.json`（记录 URL、尺寸、SHA-256）：
  - `LCSC_DB14F1_front_drawer_out.jpg`（`2028×2028`）：正面高清照，抽屉取出放于一旁；用于核对腔底浅方环与裸露插销、保险夹位置、法兰沉孔与倒角、保险盖刻字与方框图案。
  - `LCSC_DB14F1_rear_terminals.jpg`（`2094×2094`）：尾部高清照；用于核对三根后插片空间位置与水滴孔、端子脚垫、连接片铜排、十字铆点、圆孔与 `L`/`W`/`N` 压字。
  - 旧参考照片仍在原位置（未重复复制）：`references/psu/iec_c14_combined/reference-01.jpg`（可看到另一同族插座裸端子后部腔体与隔筋形态）。
- 精确测量中间数据（`measurement/`）与验证文件：
  - `measurement/rotated_segments_pt.json`：`101742` 条原始矢量线段端点（旋转后 PDF 点坐标，由 `page.get_drawings()` 各图元直接乘 `page.rotation_matrix` 得到，贝塞尔细分 16 段；`s = 2.633333 pt/mm` 经 `36.0` 孔距标定验证各向同性）。早期临时合并线段 JSON 因跨图元合并有误差已剔除。
  - `validation.json`：GUI 构建时全量校验（逐特征 `isValid()`、逐特征 OCCT `Shape.check(True)` BOP 自检、28 个特征两两体积干涉、尺寸探针、解析包围盒、颜色面数、关闭重开检查）。
- `disk_reopen_audit.json`：隔离 GUI 实例从磁盘**只读重新打开**最终 `.FCStd` 的独立审计（验证落盘的 `DiffuseColor` / `ShapeAppearance` 逐面材质数等于面数、`DisplayMode`、颜色值、铆钉双色、护套与玻璃透明度、线束隐藏状态、抽屉原位、20 个补充几何探针，并验证审计前后文件 SHA-256 不变）。
  - `headless_and_link_validation.json`：独立无头 `freecadcmd` 进程只读打开验证 + `App::Link` 链接/重开测试（测试前后组件文件 SHA-256 不变）。
  - `component_manifest.json`：所有特征、分组、包围盒、体积、颜色与可见性清单。
  - `sources.json`：所有外部下载 URL、归档路径、文件尺寸、SHA-256 总表。

---

## 9. 验证结果汇总（脚本自动实测，非人工填写）

### GUI 构建与重开验证（`validation.json`）

- 自动检查总结果 `all_ok`：**True**
- 各项布尔检查：
  - `all_leaves_valid_solids` = `True`
  - `all_leaves_bop_check_pass` = `True`
  - `root_shape_valid` = `True`
  - `invalid_leaves` = `[]`
  - `zero_pairwise_interference` = `True`
  - `root_shape_solids_equals_visible_leaves_solids` = `True`
  - `overall_width_44_20` = `True`
  - `overall_height_33_00` = `True`
  - `front_face_at_minus5` = `True`
  - `blade_tips_at_plus25_5` = `True`
  - `drawer_closed_at_identity` = `True`
  - `wire_harness_hidden_by_default` = `True`
  - `front_pin_positions_lengths_exact` = `True`
  - `pins_shafts_exposed_not_wrapped` = `True`
  - `rear_blades_width_z_y_exact` = `True`
  - `rear_teardrop_hole_position_exact` = `True`

- `Part::Feature` 零件特征总数：**28**（每个特征均为有效 Solid，无效特征列表 `[]`）。
- 默认可见实体数：**19**（与 `ComponentRoot.Shape` 实体数 `19` 完全一致；隐藏线束组实体不计入默认装配体）。
- OCCT BOP 严格几何自检 `Shape.check(True)`：对全部 `28` 个零件形状逐一执行，`bop_errors` 为空（`all_leaves_bop_check_pass = True`）。
- 两两体积干涉检查（全部 28 个叶子特征两两做布尔 `common`，含隐藏线束组内部件，体积阈值 `0.01 mm³`）：**干涉对数 = 0**。
- `ComponentRoot.Shape` 解析包围盒：`[-22.1, -5.0, -0.0, 22.1, 25.5, 33.0]`（`XMin, YMin, ZMin, XMax, YMax, ZMax`），尺寸 **`[44.2, 30.5, 33.0]` mm**。
- 关键探针检查：`{"L_ear_through_hole_open": true, "L_ear_csk_open_at_face": true, "L_ear_solid_below_csk": true, "R_ear_through_hole_open": true, "R_ear_csk_open_at_face": true, "R_ear_solid_below_csk": true, "pin_bboxes_xyz": {"Pin_PE_Long_15mm": [-1.0, 1.0, -3.5, 11.5, 21.85, 25.85], "Pin_L_Short_12mm": [-8.0, -6.0, -0.5, 11.5, 17.85, 21.85], "Pin_N_Short_12mm": [6.0, 8.0, -0.5, 11.5, 17.85, 21.85]}, "rear_blades": {"Rear_Terminal_A_X0_Z26_9": {"y_max": 25.5, "blade_center_xz_matched": [0.0, 26.9]}, "Rear_Terminal_B_X7_Z16_8": {"y_max": 25.5, "blade_center_xz_matched": [7.0, 16.8]}, "Rear_Terminal_C_X8_5_Z4_28": {"y_max": 25.5, "blade_center_xz_matched": [8.5, 4.28]}}}`
- 铆钉逐面配色检查：`{"Rivet_C4_PE": {"diffuse_count": 15, "face_count": 15, "has_gold_cross": true}, "Rivet_C2_N": {"diffuse_count": 15, "face_count": 15, "has_gold_cross": true}, "Rivet_C0_Fuse": {"diffuse_count": 15, "face_count": 15, "has_gold_cross": true}, "Rivet_C3_StrapTop": {"diffuse_count": 15, "face_count": 15, "has_gold_cross": true}, "Rivet_C1_StrapBot": {"diffuse_count": 15, "face_count": 15, "has_gold_cross": true}}`
- 关闭后重新打开检查（`reopen_check`）：`{"reopen_ok": true, "part_feature_count": 28, "invalid_after_reopen": [], "root_solids_after_reopen": 19, "root_size_after_reopen_mm": [44.2, 30.5, 33.0], "drawer_placement_after_reopen": [0.0, 0.0, 0.0], "wires_visible_after_reopen": false, "rivet_diffuse_color_faces_match": true}`

### 最终落盘文件只读重开审计（`disk_reopen_audit.json`）

- 审计方式：在独立隔离的 FreeCAD GUI 进程中直接 `openDocument` 最终保存的 `.FCStd`（不是构建时的内存文档），读取磁盘加载的 `ViewObject` 材质/透明度/可见性并做补充几何探针，关闭时不保存文件。
- `all_ok`：**True**，各项检查：`{"all_28_features_valid_with_matching_diffuse_colors": true, "all_display_mode_flat_lines": true, "pins_nickel_color_on_disk": true, "strap_tin_color_on_disk": true, "all_5_rivets_gold_and_tin_colors_on_disk": true, "wire_harness_fully_hidden_on_disk": true, "wire_sleeves_transparency_30_persisted": true, "glass_transparency_25_persisted": true, "drawer_closed_identity_on_disk": true, "base_multitone_diffuse_persisted": true, "all_20_supplementary_geometry_probes": true, "component_sha_unchanged_by_readonly_audit": true}`。
- 审计文件 SHA-256：`7b114ca1075ccf93b94aa208f35325d75e632e120b201a9960eaa9cc95695c9d`（与本 README 第 1 节组件 SHA-256 一致）。

### 独立无头进程只读与 `App::Link` 验证（`headless_and_link_validation.json`）

- 无头验证总通过 `headless_all_ok`：**True**（用 `D:/Software/FreeCAD 26.3/bin/freecadcmd.exe` 独立进程执行）。
- 只读打开重算：`28` 个 `Part::Feature`，无效特征 `0`，无效实体 `0`，`root_shape_valid = True`，`root_solids = 19`，`root_size_mm = [44.2, 30.5, 33.0]`。
- `App::Link` 测试（链接 `ComponentRoot`，宿主文档先保存磁盘再链接，随后关闭并重开）：`{"link_shape_nonnull": true, "link_solids": 19, "link_solids_after_reopen": 19, "link_shape_valid_after_reopen": true, "link_size_after_reopen_mm": [44.2, 30.5, 33.0], "link_target_doc": "IEC_C14_Fused_DB14F1"}`（链接保留 19 个默认实体、尺寸 `44.2 × 30.5 × 33.0`，线束隐藏状态同样保留）。
- 只读测试前后组件文件 SHA-256 不变：`file_unchanged_on_disk = True`（SHA-256 为 `7b114ca1075ccf93b94aa208f35325d75e632e120b201a9960eaa9cc95695c9d`）。

---

## 10. 预览图与对比图清单（`previews/iec_c14_fused/`）

模型着色预览（默认闭合抽屉、隐藏线束，除非文件名特别说明）：

- `front.png`：正前视图（从 `-Y` 看向 `+Y`），对应用户正视图 FV。
- `rear.png`：正后视图（从 `+Y` 看向 `-Y`），标准后视方向（`L` 在右、`W/N` 在左）。
- `side_right.png`：右侧视图（从 `+X` 看向 `-X`），与右在正视图右侧的侧视图 SV 同向（前框在左、后插片在右）。
- `bottom_view.png`：仰视图（从 `-Z` 看向 `+Z`，屏幕右为 `+X`、屏幕下为 `+Y`），与 BL 同向。
- `top_view.png`：俯视图。
- `iso_front_1.png` / `iso_front_2.png` / `iso_front_hero.png`：前侧轴测图。
- `iso_rear_photo_angle.png` / `iso_rear_top.png`：后下方/后上方轴测图。
- `drawer_open_view.png`：保险抽屉沿 `-Y` 拉出 `16 mm` 的展示图（渲染后已恢复闭合原位并保存），展示内部玻璃保险管与保险夹。
- `with_wires_view.png`：临时显示可选线束组的展示图（渲染后已恢复隐藏并保存），对应商品图带线状态。

与原图/矢量图的精确对比图（可直接用来检验“完全一致”）：

- `comparison_front_vs_drawing.png`：模型 OCCT HLR 可见边（蓝线）与用户正视图原线（红线）按精确毫米比例叠加，右侧附原正视图。
- `comparison_side_vs_drawing.png`：侧视图 HLR 可见边与原侧视图叠加对比。
- `comparison_bottom_vs_drawing.png`：仰视图 HLR 可见边与原仰视图叠加对比（含 `X=8.5` 插片遮挡 `X=7.0` 插片形成的月牙弧与水滴孔位置）。
- `comparison_rear_photo_vs_model.png`：左为立创高清尾部实拍原图，右为模型从同一相机方向渲染的效果（三插片位置角度、水滴孔、端子垫与金十字铆点、连接片及铆钉、圆孔、`L`/`N` 标记一一对应）。
- `comparison_rear_vs_hctl_vector_overlay.png`：模型后视 HLR 可见边（蓝）叠加官方 `rear_int` 矢量内部图（红）。

> 叠图中极个别外凸圆角外切轮廓未出现在蓝线上的原因：HLR `projectEx` 输出分组里平滑曲面的轮廓母线（outline generator）未被归入所选 `0/1/3` 硬边组，仅影响叠图蓝线的局部圆角外弧显示，模型几何本身包络已用解析包围盒验证精确无误。

---

## 11. 一键重建与重渲方法

在 FreeCAD GUI 的 Python 控制台执行：

```python
p = r"<仓库绝对路径>/scripts/build_iec_c14_fused.py"
exec(compile(open(p, "rb").read(), p, "exec"), {"__file__": p, "IEC14_MODE": "all"})
```

脚本内部已包含 `from pivy import coin`（保证 `view.getCameraNode()` 在任何新启动的 FreeCAD 进程中都能直接使用）。

`IEC14_MODE` 可选：

- `"build"`：仅重建几何、配色、自动校验、保存并做重开验证（更新 `validation.json`、`component_manifest.json`）。
- `"render"`：打开已保存的 `.FCStd` 重新渲染全部预览并恢复默认可见状态后保存。
- `"all"`：依次执行 `build` + `render`（推荐，确保磁盘 `.FCStd` 与脚本和预览完全同步）。

注意：必须在 **FreeCAD GUI** 中运行 `build` / `all`（无头 `freecadcmd` 没有 `ViewObject`，不会写入 `DiffuseColor` 配色）；脚本只会关闭并替换名为 `IEC_C14_Fused_DB14F1` 或指向本输出路径的文档，**不会触碰 `AC_DC_Full_Hight_GPU.FCStd` 或其他已打开文档**。
