# ITX200 正常装机主总装 — 交付与验证记录

## 1. 文件结构（真正“总装引用 components”）

- **主总装文件**：`cad/final/ITX200_MASTER_ASSEMBLY.FCStd`
  - 内部为 **18 个原生 `App::Link` 外部链接**（各自带 `ComponentKey` 属性），不内嵌零件快照。
  - `Document.xml` 内写 **18 条相对路径**：`../components/verified_parts/<Key>.FCStd`。
  - 修改 `verified_parts/` 下组件重开主总装即更新；整体拷贝项目到其他电脑不断链。
- **独立组件目录**：`cad/components/verified_parts/<Key>.FCStd`（每个含根 `App::Part` `ComponentRoot` 与带 `BaseColor` 的子特征）。装配位姿由链接 `LinkPlacement` 赋予（局部坐标干净）。
- **用户专项新建文件**：
  - `cad/components/Kingston_FURY_Beast_DDR4.FCStd`：单条金士顿 FURY Beast 精细模型（`ComponentKey = "Kingston_FURY_Beast_DDR4"`，局部坐标金手指插入边在 `Z=0`、条体向 `-Z` 延伸，与装槽姿态同向）。
  - `cad/components/Noctua_NF_A8_15mm_from_official.STEP`：从 Noctua 官方 NF-A8 STEP 轴向缩放 15 mm 的参考 STEP。
- **参考资料**：全部下载/整理的标准 PDF、官方 STEP、官方尺寸图与实物照片保存在 `references/` 下各硬件子目录，总索引见 **`references/HARDWARE_REFERENCE_INDEX.md`**。
- **原有文件未动**：旧 `FINAL`、拉取的 `V2/V3/MODULAR`、原仓库已修改的 17 个旧 `.FCStd` 均保持原样未提交/未覆盖（本方案输出均为新增目录与文件）。

## 2. 第二轮修复（用户提出的 7+1 项）逐项结果

| # | 问题 | 本轮修复结果 |
|---|---|---|
| 1 | 内存金手指数量不对、应按标准 DDR4 | 按 **JEDEC MO-309** 执行：每根内存 **288 pin（每面 144 = 左段 77 + 右段 67）**、**节距 `0.85 mm`**、焊盘宽 `0.60 mm`、PCB 厚 `1.35 mm`、长 `133.35 mm`、裸板高 `31.25 mm`、MO-309 防呆缺口（中心距板左 `72.25 mm`、净宽 `1.50 mm`）。主板内存槽侧旧 276 个错距触点删除，换成 **每槽 288（144×2）、共 576 个**标准弹簧触点，X 中心与内存金手指公式完全一致（实测偏差 `0.0 mm`），Y 向在槽侧壁间隙与焊盘留 `0.29 mm` 净隙。另外查明原主板 `P035` 防呆键做成 `X 93.5..95.5, Z 31.4..42.4` 的 11 mm 通槽挡墙导致插不进，已移到标准缺口中心 `X=100.575` 内的 `Z [34.65, 40.8]`。 |
| 2 | 电源品字口与实物不符 | 按 **IEC 60320-1 官方 Standard Sheet C14** 原图重做（删除旧 `P003` 示意块与 `P004` 插片）：黑色斜顶倒角护框井（内腔 `24×16`、外截面 `28×20`、壁厚 `2 mm`、腔深 `17 mm`、地脚侧 45° 倒角）+ 3 根平行竖直扁脚（截面沿 X `2.0 mm` × 沿 Z `4.0 mm`，E 在 `(X=180, Z=75.95)`、N 在 `(173.0, 71.95)`、L 在 `(187.0, 71.95)` —— **L–N 中心距 14.0 mm、E 垂直偏距 4.0 mm、居中于中垂线**，正向品字一目了然）。安装在电源壳后壁 `Y ≤ 195.1` 内侧，插孔正对口机框后板窗（整 `24×16` 内口完整在窗洞可视范围内，脚端缩在护框内），对机框与电源其余全部件 `common` 重叠 `0.0 mm³`。 |
| 3 | 风扇有 bug，找猫扇官方 STEP 缩放 | 从 **Noctua 官网下载 NF-A8 PWM 官方 Public CAD STEP**（URL/哈希记录在案），**只缩轴向厚度 25→15 mm（系数 0.6），平面 80×80 与 71.5 mm 孔距不缩放**；排除了官方模型自带会使总厚变 27 mm 的 `NA-AVP` 硅胶附件与凸出贴纸圆片；将官方开放叶片壳体缝合并封为**闭合有效实心体**（`Solids=1, isValid=True`），叶轮完全收在框内（`X 4.8~15.27` 不露框）；去掉旧棕色 L 支架，换 8 颗干净钢螺丝（头贴外壁面、杆与框孔/机框孔均有间隙）。安装孔与机框 8 个通孔中心偏差 `0.0 mm`。 |
| 4 | 机箱内部电源走线先隐藏 | 主总装链接 **`PSU_Power_Cables` 在保存和全新重开后均隐藏**（链接与几何保留在总装中，可随时在模型树勾选恢复显示；终检把它的几何也纳入精确比对仍为 0 干涉）。其余 17 个链接全部可见。注：前置 USB / F_PANEL 信号细线属 `Front_Panel_Leads`（面板信号线非电源线），保持可见，如需一并隐藏改 `HIDDEN_KEYS` 加 `"Front_Panel_Leads"` 即可。 |
| 5 | 主板 PCB 应圆角 | 主板裸 PCB（`170×170×1.6`）四个竖直外角做 **R = 3.0 mm 标准圆角**（体积精确减少 `12.361 mm³`，1 solid、`isValid()` True、内孔与槽位完整保留、世界 bbox 不变），外部零干涉。 |
| 6 | 内存没插进去、不是金士顿 Fury 马甲条，新建文件重新建模 | 新建独立单条模型 `cad/components/Kingston_FURY_Beast_DDR4.FCStd`，并更新套装 `Memory_DDR4_Kit.FCStd`（单条与套装同源几何）。黑铝双马甲 + 16 颗 DRAM 芯片 + 贴片元件 + 浮雕字标（`KINGSTON`、斜线纹理斜体 `FURY™`、斜体 `BEAST`、`DDR4` 凸框银字、顶面小 `FURY`、5 道左上斜鳍槽、6 个短斜槽、3 条长斜框槽、人字斜分割棱线、侧卡口凹口与两端圆孔）按用户图建模。两根分别居中插进真实 DIMM 槽通道 `Y=44.3` 与 `Y=52.9`，**金手指顶端到 `Z=38.5`（进入槽口 `31.4` 内 7.1 mm）**，马甲等厚件全部 `Z≤30.70` 避让槽体/护边，两根马甲外表面间净空气隙 `1.36 mm`；对最新主板全部 2,574 个实体实测重叠 `0.0 mm³`。 |
| 7 | CPU 激光丝印、基板外形与背面金三角/金针阵列（含第三轮用户看图指正修正） | 经高清背面实拍 `back_pins_1/2.jpg`、正面 `ihs_front_1.jpg` 与 Foxconn 官方 AM4 图纸复核修正：**基板为 `40×40×1.25 mm` 90° 直角方板（真实基板四角不缺角，去掉了之前误加的切角）**，**去除外圈不存在的 20 颗裸露电容**；**背面（朝插座面 `Z=38.15`）建满 1,331 根 `Ø0.60 mm` 镀金 PGA 圆针**（节距 `1.0 mm`、针阵 `38×38 mm`），位置直接取自主板插座 `P004` 模型的 **1,331 个真实触孔中心**（误差 `0.0 mm`），针尖插至 `Z=39.05` 刚好填满触孔板且不碰上方插座体；Pin-1 金三角放在针阵 Pin-1 空角内（直角边 `2.2 mm`、与基板面齐平嵌入，与最近针净距 0.55 mm），正面边角亦保留小金三角。IHS 圆角顶盖面保持冷头平面 `Z=34.6`，激光丝印内刻凹槽 + 槽内深色填充：`AMD Ryzen 7 5800X`、`AMD` 箭头标、大号 `RYZEN`、二维码与圆标 `D`、右下 7 行（`100-000000063` 至 `© 2020 AMD`），从 `-Z` 正看全部深黑清晰不镜像。 |
| 8 | PCIe 延长线与参考图不符 | 按用户 **GIGA-MEGA 京兆 PCIe 4.0 双反向 ITX 延长线** 参考图重做（旧方块母座与蓝灰硬板排线全部删除）：显卡端 **LOTES x16 母槽**（`LOTES` 银字、金属屏蔽亮条带竖齿、方格齿纹、卡扣）+ **108.0 mm 孔距固定耳与铜黄圆衬圈**（Ø4.2 通孔）+ 黑色转接底座 PCB（对机箱层板凸台避让）+ 十字浅槽螺丝组（对机箱原配凸台孔位入孔零干涉）；主板端 **PCIe x16 金手指公头**（双面 164 金手指金色独立特征，沿用零干涉插接体插入主板 PCIe 槽）+ **黑色拉片与白色 `PCIe 4.0` 字**；中间 **3 股细圆导线并排的扁平黑排线**（22 / 25 / 25 芯，股间留缝，连续圆弧弯角，两端分别嵌入公头与母座护罩 ≥2 mm 不断线）+ 最左股表面白色喷码 `E32532 / AWM2678 / 105C 150V / VER:1.4`。总面数仅 ~8,353 面，整机干涉 0。 |

### 第三轮精修：内存封闭顶桥/圆弧板边精致化 + 主板 VRM 斜面装饰散热装甲重做

针对用户最新两项反馈完成重做，均已写入磁盘并通过自检、整机全量干涉与 GUI 重开验收：

1. **金士顿 FURY Beast DDR4 内存 v5**（脚本 `scripts/fix_parts/memory_fury/refine_fury_v5.py`，报告 `fix_memory_fury_v5_report.json`，`passed=True`）：
   - **坐标映射按官方正视图像素严格标定**：官图左端 `xm` 对应局部 `x = 66.675 - xm`、高度 `h` 对应局部 `z = -h`，使官图缺口中心 `xm≈61.10` 精确落在局部 `x=+5.575`（与主板防呆键世界中心 `X=100.575` 对齐），修正了旧版 `FURY` 与 `DDR4` 左右颠倒的问题。
   - **一体封闭起伏顶桥 U 壳**：前后侧板与起伏顶桥融合成 **1 个封闭实体**（总高精确 `34.00 mm`，左鳍块 34.0 → V 形小凹口 31.35 → 缓坡 → 右侧 DDR4 高台 34.0）；左高鳍块正面/顶面打 **5 条斜向透白鳍槽**（槽底 `h≈30.05`，相邻鳍之间顶桥保持实心封闭，已在 `Y=0` 中面多点 `isInside` 验证封闭）。
   - **MO-309 圆弧插入边与金手指**：插入边为大半径圆弧（矢高 `0.50 mm`，中心微向下凸），金手指 **内端顶边平直** 在 `z=-2.60`、外端随圆弧 → 中央焊盘长 `2.60 mm`、两端 `2.10 mm`（恰好对应 MO-309 两种焊盘长度规格）；288 pin（144×2，`77+67` 索引）与主板 `DIMM_Contacts` 触点逐根 X 对齐。防呆缺口半宽 `0.85`、内端 `R0.80` 半圆、顶点深至局部 `-4.35`（世界 `Z=34.15`），对主板防呆键 `P035` 留 ≥0.2 mm 净隙、重叠 `0.0 mm³`；两侧卡口按官图实测 `h∈[7.65,10.45]` 与 `[14.22,17.02]` 切透。
   - **精致度细节**：独立单条阶梯下沿（两端耳板 `h=3.05`、中段 `h=4.50`）露出下方裸 PCB 贴片元件排与圆弧板边；`FURY` 做成官方标志性的 **135 段斜纹细条填充斜体大标**，配 `KINGSTON`、斜体 `BEAST`、右侧斜角凸框内 `DDR4`、6 短斜槽 + 3 平行四边形暗槽（含严格位于切除腔体内部的黑色底衬）与中部斜棱装饰线。所有特征两两重叠 `0.0 mm³`。
   - **装机套装同步更新**：`Memory_DDR4_Kit.FCStd` 同源生成两根，插入槽中心 `Y=44.3 / 52.9`，金手指尖 `Z=38.5`，厚马甲及所有厚饰件世界 `Z_max = 30.70 mm`（严格低于金属护边 `30.85`），对主板 DIMM 槽体 `P033`、金属护边 `P034`、防呆键 `P035` 及槽内全部触点实测重叠 **全部为 0**。
2. **主板 VRM 供电散热装甲重做**（脚本 `scripts/fix_parts/vrm_armor/refine_vrm_armor.py`，报告 `fix_vrm_armor_report.json`，`passed=True`）：
   - 通过标定官方透视相机（电感顶面、AM4 螺丝顶面、DIMM 金属护边多 Z 平面联合束调整，暗槽对齐搜索反推 Z）测得官图 **主装饰面是斜面**：内脊 `Y≈164` 处 `Z≈17.1`、外沿 `Y≈191.2` 处 `Z≈8.67`（向 Rear I/O 侧下倾约 `17°`，斜率 `dz/dy≈-0.3104`），不再是旧版水平厚板。
   - 沿 9 个 X 站位的多折面凸六边形横截面直接放样分块（前/后斜面顶板、内侧斜肩体、外侧暗框、下支撑基块共 4 个互不重叠主体块，每块均为 **1 个干净实体**，块间留 0.04–0.05 mm 细装配缝）：银色拉丝阳极氧化斜面顶板 `(0.54,0.56,0.60)` + 中枪灰内斜肩 `(0.31,0.325,0.355)` + 深炭黑外框。
   - 装饰特征：按官图 PCA 四角定位的 **4 条平行锥壁深斜槽**（带近表层黑色槽底内衬）、斜面上 **`AORUS` 银白浮雕字**（实测外框 `X≈32.4–55.4, Y≈165.7–173.3`、纯刚体旋转平移保持解析曲面）、下部收窄斜段 **细密平行斜纹凹槽** 与几何斜棱细刻线。
   - 底部避位与零干涉：利用 1090 个周边邻件缓存 BREP 预先在光滑基体上切出电池座、M.2 WiFi、后置 USB 接口等避位腔（先做避位再刻装饰槽避免布尔退化），自检邻件重叠与特征间重叠均为 0。

### 此前已确认的两个物理事实仍然成立
- **ID-COOLING IS-53-XT** 冷头贴 IHS `Z=34.6` 向下挂装后风扇底面在 `Z=-18.4`（比机框底平面低 `18.4 mm`，从机框底开放区穿出，与机框实体及全部配件重叠为 0），摆放需底部开放或约 `19 mm` 机脚让位。
- **七彩虹 RTX 5060 Ti Mini W OC** 为 `123 mm` 全高卡，超出机箱 `69 mm` 半高卡位，保留为独立精细组件 `cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd`，不强行装入主配置。

## 3. 整机终检数字（全部基于最新磁盘组件实测）

1. **组件健康检查**（`integration_component_health.json`）：18 个 `verified_parts` 组件 + 独立 Fury 单条文件根节点 `ComponentKey` 全部匹配，所有 `Part::Feature` `isValid()=True`、`Visibility=True`、带 `BaseColor`，`problems = {}`。
2. **外部链接检查**（`master_link_check.json` + 解压 `Document.xml` 正则检查）：**18 个 `XLink`** 全为 `../components/verified_parts/*.FCStd` 相对路径，`empty_shapes = []`。
3. **全量跨组件精确干涉审计**（`cross_component_overlap_audit.json`，独立无头进程池对最新磁盘组件快照逐实体 OCCT `common`）：
   - 最新一轮（含内存 v5 与 VRM 新散热装甲、1,331 根 CPU 金针）候选实体对检查数 **9,268**（**2,317** 个作业全部完成，`timed_out_uncomputed_jobs = []`）。
   - 重叠 `>1 mm³` 组件对 **`0`**（`cross_component_pairs = []`）。
   - 进一步遍历全部分片明细：**重叠体积 `> 0.0001 mm³` 的实体对数 = `0`**（包括隐藏的电源走线在内，全部真零重叠！）。
4. **GUI 保存与全新重开验收**（`final_gui_reopen_check.json`）：
   - `link_count = 18`、`invalid_link_shapes = []`、`links_without_solids = []`（所有链接形状有效且含实体，风扇叶轮也已是实心）。
   - `hidden_links = ["PSU_Power_Cables"]`，`visibility_matches_spec = true`（走线默认隐藏，其余 17 个全可见）。
   - 爆炸图导出后恢复 `LinkPlacement` 最大位置误差 **`0.0 mm`**。
   - `ITX200_MASTER_ASSEMBLY` 当前已在用户 FreeCAD GUI 中打开并为活动文档；用户自己的 `ITX200_Fit_AORUS_PSU_Wiring_ASTRA` 文档未动。

## 4. 预览图（`previews/normal_assembly/`，共 29 张）

- 整机与机框：`full_isometric.png`、`front_panel_view.png`、`top_view.png`、`rear_io_psu_view.png`、`exploded_components.png`
- 去机框内部（电源走线已隐藏）：`interior_iso_no_case.png`、`interior_top_no_case.png`、`interior_front_xz_no_case.png`
- **Fury Beast 内存**：`memory_fury_alone_front.png`、`memory_fury_alone_iso.png`、`memory_in_dimm_slots_under.png`、`memory_in_dimm_slots_side.png`
- **CPU 5800X 双面细节**：`cpu_ihs_etching_face.png`（正看 IHS 激光刻字）、`cpu_pins_pga_face.png`（正看背面 1,331 金针阵列与金三角）、`cpu_pins_angle.png`（金针斜视）、`cpu_package_angle.png`、`cpu_in_socket_check.png`（CPU 装在主板 AM4 插座内检查）
- **品字口**：`psu_iec_c14_straight_rear.png`（电源正后视看品字）、`psu_iec_c14_closeup.png`、`rear_iec_straight_in_case.png`（透过机框后板窗）、`rear_iec_in_case.png`
- **京兆延长线**：`pcie_riser_alone_iso1.png`、`pcie_riser_alone_iso2.png`（推荐对照用户参考图看这两张）、`pcie_riser_alone_front.png`、`gpu_riser_mating.png`、`gpu_riser_side_xz.png`
- 猫扇与散热器：`noctua_15mm_fans_closeup.png`、`is53_cooler_mounted_closeup.png`、`is53_cooler_from_below.png`
- **专项特写子目录 `closeups/`（10 张，本轮新增，重渲标准图时不会被清除）**：
  - 内存 v5：`ram_fury_v5_front_official.png`（官图同向正视）、`ram_fury_v5_closed_top_iso.png`（封闭顶桥斜视图）、`ram_fury_v5_left_fin_cap_closeup.png`（左鳍 5 斜透槽与封闭顶桥特写）、`ram_fury_v5_curved_pcb_arc_pins.png`（圆弧 PCB 边 + 平齐金手指内端 + 半圆缺口特写）、`ram_installed_dimm_slots_closeup.png`（装槽实景）
  - VRM 散热装甲：`vrm_armor_top.png`（官图同向俯视）、`vrm_armor_iso_facets.png`（多折面斜面 + 4 深黑槽 + AORUS 斜俯特写）、`vrm_armor_lower_grooves_closeup.png`（下部细斜纹特写）、`vrm_installed_official_top_context.png`（装机正俯视，对照官方俯视图）、`vrm_installed_perspective_context.png`（装机透视）

## 5. 专项脚本与复现位置

- 各专项参数化建模与验证脚本在 `scripts/fix_parts/<topic>/`（`motherboard/`、`memory_fury/`、`cpu_5800x/`、`psu_c14/`、`noctua_fans/`、`pcie_riser/`），各自验证报告在 `references/normal_assembly/fix_*_report.json`。
- 主总装链接重建：`scripts/normal_assembly/build_master_assembly.py`（标签与平移取自 `part_spec.py`，`PSU_Power_Cables` 默认隐藏）。
- 全量并行精确干涉审计：`scripts/normal_assembly/run_overlap_parallel.py`（新增可选环境变量 `OV_SKIP_COMPONENTS` 可跳过指定组件，默认检查全部 18 个）。
- GUI 上色、渲染、隐藏线束、爆炸恢复与重开：`scripts/normal_assembly/apply_colors_and_finalize.py`（`HIDDEN_KEYS = {"PSU_Power_Cables"}`；每次运行自动清理旧 PNG，防旧图混淆，并无保存关闭旧文档后再从磁盘打开组件防止内存旧版覆盖磁盘）。
