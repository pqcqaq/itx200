# MORNSUN（金升阳）LOF350-20Bxx 开板 AC/DC 电源 — 精细建模与参考资料

本目录归档 **MORNSUN LOF350-20Bxx 系列（350 W 级 5"×3"×1" 开板电源）** 的建模成品校验数据、官方规格书/STEP/封装库、JST 接插件规范、高清实物拆解与商品照片，以及用户提供的两张原始资料截图。

## 0. 成品与建模依据（先看这里）

- **成品组件文件**：`cad/components/MORNSUN_LOF350_20Bxx.FCStd`（原生 FreeCAD 文档，约 5.44 MB）
- **一键重建脚本**：`scripts/build_mornsun_lof350.py`
- **根对象**：`ComponentRoot`（`App::Part`，带 `ComponentKey = "MORNSUN_LOF350_20Bxx"`、`Manufacturer`、`ModelSeries`、`SourceURL`、`CoordinateConvention` 等元数据属性）
- **几何来源与建模基准**：
  - 几何与全部器件相对位置 **严格采用金升阳官方 3D 模型 `LOF350-20Bxx.stp`**（模型头日期 `2020-12-23`），未重新排布器件位置、未旋转或平移零件坐标。
  - 这是用户在得知版本差异后明确拍板的决定：*“我觉得可以就用这个 step 文件，非常合理”*。
  - **配色与材质外观按高清实物照片重新校准**（用户要求：*“配色什么的好好改改，尽可能和真实图片吻合”*），并增加了散热罩铭牌、变压器窗口铜绕组表现层、安装孔白丝印环三项可关闭的外观细节。
- **版本差异说明（重要）**：官方 STEP（2020-12-23）的内部布局与规格书第 5 页机械示意图一致；而 2025 手册第 1 页产品照、立创实拍等属于后续生产批次布局（变压器、散热罩、输入插座、输出接线端子的排布方向不同）。本组件**布局按用户选定的官方 STEP，颜色材质按实物照片**。官方 STEP 未重排器件位置。
- **总装链接状态**：已按用户后续要求把本组件通过 `App::Link` 链接进 `cad/final/AC_DC_Full_Hight_GPU.FCStd`：
  - 链接名 `PSU_MORNSUN_LOF350_20Bxx`，挂在根容器 `MasterAssembly` 下，`ComponentKey = "MORNSUN_LOF350_20Bxx"`，相对路径引用 `../components/MORNSUN_LOF350_20Bxx.FCStd`；
  - 初始 `LinkPlacement` 为单位位姿（原点 `(0,0,0)`、无旋转）、可见性 `True`（摆放与机箱调整由用户自行处理）；
  - 原 `PSU_MORNSUN_LOF450_20B12` 链接保持原有隐藏状态与位置 `(60, 20, 119)` 未动；总装链接总数由 33 变为 34；
  - 已在独立无头 FreeCAD 进程全新重开该总装验证：34 个链接全部正常解析、无空形状，新链接 183 个实体 `isValid=True`。
  - `ITX200_MASTER_ASSEMBLY.FCStd` 未改动。

---

## 1. 坐标系、整体尺寸与安装孔

### 1.1 坐标约定（与官方 STEP 完全一致）

| 轴 | 方向与范围 | 含义 |
|---|---|---|
| `X` | PCB `0.00 ~ 127.00 mm` | 长边方向：`X≈0` 为 AC 输入侧，`X≈127` 为 DC 输出侧（两个 M3.5 接线柱螺钉头外伸至 `X≈132.81`） |
| `Y` | PCB `0.00 ~ 76.20 mm` | 短边（跨板宽）方向 |
| `Z` | PCB 顶面 `Z = 0.00`，底面 `Z = -1.60 mm` | 器件主要朝 `+Z` 生长，焊脚向 `-Z` 伸出 |

原点位于 PCB 顶面一角 `(0, 0, 0)`，未重设为中心原点。放进机箱时通过 `App::Link` 的 `LinkPlacement` 定位即可。

### 1.2 实测包络与手册标称对照

| 项目 | 数值 | 说明 |
|---|---|---|
| PCB 外形（模型实测） | `127.00 × 76.20 mm`，四角 R2.0 圆角，板厚 `1.60 mm` | 与手册第 5 页 `127.00`、`76.20` 一致 |
| 安装孔 | `4` 个通孔，STEP 孔半径约 `2.03 mm`（手册标 `4-Ø4.00`） | 孔心精确在 `(5.70, 5.70)`、`(121.30, 5.70)`、`(5.70, 70.50)`、`(121.30, 70.50)` |
| 安装孔距 | `115.60 × 64.80 mm` | 手册标 `115.60 ±0.25`、`64.805 ±0.25`；模型孔心探针检查 4 孔全通（`isInside=False`） |
| 手册标称总高 | `25.40 mm` | 构成：`20.80`（板顶以上最高主体器件面，STEP 顶板面实测正为 `Z=20.80`）+ `1.60`（板厚）+ `3.00`（板下焊脚最大伸出 `3.00 max`） |
| 本模型全几何精确包络 | **`133.7715 × 77.1266 × 26.7156 mm`** | `optimalBoundingBox(useTriangulation=False)`：X `[-0.958, 132.8135]`、Y `[-0.0063, 77.1203]`、Z `[-4.73, 21.9856]`。比手册标称略大的原因：含输出端子螺钉头越出板边约 `5.8 mm`、部分 Y 电容越出板边约 `0.9 mm`、F36 合并壳内个别焊脚最低点至 `Z=-4.73`、外观铜线顶端至 `Z≈21.99`。做机箱干涉检查请以本模型的实体包络/实体布尔求交为准 |

关于官方 `PcbLib` 封装库里 4 个安装孔周围额外出现的 8 个 `Ø0.7` 小孔：它们**不在**手册第 5 页图、STEP 板面或实物照片 PCB 上，因此未建入模型（详见 `official/FINDINGS.md`）。

---

## 2. 组件结构与模型统计

### 2.1 顶层结构

```
ComponentRoot (App::Part)
├── Grp_PCB_Board                     电路板 PCB（含安装孔与丝印）
├── Grp_Heatsink_Anodized             黑色散热罩与黑色阳极散热件
├── Grp_Transformer_Main              主变压器（黄胶带与铜窗口）
├── Grp_Magnetics_Windings            电感、磁环与绕组铜件
├── Grp_Electrolytic_Capacitors       铝电解与聚合物电容
├── Grp_Blue_Y_Capacitors             蓝色安规电容与压敏件
├── Grp_Input_Filter_Fuse             输入滤波、继电器与保险丝
├── Grp_Power_Semiconductors          功率管、TO-220/DPAK 与金属支架
├── Grp_Connectors_Terminals          输出接线柱与接插件针座
├── Grp_Controls_LED                  ADJ 电位器、LED 与小控制件
├── Grp_SMD_Components                贴片 IC、二极管、电阻电容
├── Grp_Hardware_Fasteners            螺母、螺丝、插针与弯脚
├── Grp_Labels_Silkscreen             铭牌贴纸与外观丝印细节
└── Grp_STEP_Micro_Faces_Hidden       STEP 微小保留面片（Visibility=False，默认隐藏）
```

全部 14 个分组均为嵌套 `App::Part`（不使用普通 `App::DocumentObjectGroup` 混挂），因此 `root.Group` 无重复成员、`root.Shape` 不会重复累加实体。

### 2.2 实测统计（保存重开与无头全新进程双重核对）

| 指标 | 实测值 |
|---|---|
| `App::Part` 容器数 | `15`（1 根 + 14 分组） |
| 叶子 `Part::Feature` 数 | `124`（可见 `108` + 默认隐藏微面片 `16`） |
| 含实体的叶子特征数 / 总实体数 | `87` 个特征，合计 **`183` 个实体** |
| 非实体曲面叶子特征数 | `37`（其中 `21` 个可见：F36 拆出的 `15` 个材料曲面组 + `4` 个贴片二极管原壳 `#56/57/70/72` + 原壳 `#61` 磁件、`#73` 螺钉；另有 `16` 个默认隐藏的单面微片）。**所有非实体壳的 `Shape.isValid()` 也全部为 `True`** |
| `ComponentRoot.Shape` | `isValid() = True`，`183` 个 Solid，`6030` 个 Face（自动排除隐藏的 Micro 组；全部 124 个叶子面数之和为 `6046`） |
| 实体总体积（逐 Solid 体积求和） | `65232.171 mm³`（保存前后、重开后差值 `0.0 mm³`） |
| 无效形状数（`isNull() or not isValid()`） | **`0`**（构建时、保存重开后、独立无头进程重开后均为 `0`） |

> 体积口径说明：`Shape.Volume` 对包含开放壳面的 Compound 会做散度定理伪体积累加（开放壳会贡献非真实体积），所以模型与校验统一采用 **`sum(s.Volume for s in Shape.Solids)`** 作为实体体积口径。

### 2.3 各分组明细

| 分组内部名 | 中文标签 | 叶子特征数 | 实体数 | 面数 |
|---|---|---:|---:|---:|
| `Grp_PCB_Board` | 电路板 PCB（含安装孔与丝印） | 5 | 5 | 86 |
| `Grp_Heatsink_Anodized` | 黑色散热罩与黑色阳极散热件 | 1 | 0 | 504 |
| `Grp_Transformer_Main` | 主变压器（黄胶带与铜窗口） | 23 | 21 | 150 |
| `Grp_Magnetics_Windings` | 电感、磁环与绕组铜件 | 15 | 8 | 639 |
| `Grp_Electrolytic_Capacitors` | 铝电解与聚合物电容 | 5 | 5 | 190 |
| `Grp_Blue_Y_Capacitors` | 蓝色安规电容与压敏件 | 4 | 2 | 246 |
| `Grp_Input_Filter_Fuse` | 输入滤波、继电器与保险丝 | 3 | 2 | 112 |
| `Grp_Power_Semiconductors` | 功率管、TO-220/DPAK 与金属支架 | 7 | 7 | 317 |
| `Grp_Connectors_Terminals` | 输出接线柱与接插件针座 | 3 | 3 | 344 |
| `Grp_Controls_LED` | ADJ 电位器、LED 与小控制件 | 2 | 2 | 51 |
| `Grp_SMD_Components` | 贴片 IC、二极管、电阻电容 | 16 | 12 | 1466 |
| `Grp_Hardware_Fasteners` | 螺母、螺丝、插针与弯脚 | 16 | 12 | 211 |
| `Grp_Labels_Silkscreen` | 铭牌贴纸与外观丝印细节 | 8 | 104（文字笔画小实体） | 1714 |
| `Grp_STEP_Micro_Faces_Hidden` | STEP 微小保留面片（默认隐藏） | 16 | 0 | 16 |

逐零件名称、尺寸包围盒、颜色 RGB、来源 STEP 索引见 `component_manifest.json`。

---

## 3. 几何修复与拓扑处理清单（不丢源几何、不做破坏性布尔）

官方 STEP 导入后共 `74` 个叶子项（索引 `0..73`，对应原 `Part__Feature` ~ `Part__Feature073`）。原模型质量参差：部分是有效实体，部分是开放壳面，少数壳体拓扑损坏（`isValid=False`），还有一个 `995` 面的多材料合并壳 `F36`。处理原则：

1. **原样保留有效实体拓扑**：索引 `0..35` 在原 STEP 中就是 `isValid=True` 的 `Solid`。建模时直接 `Shape.copy()` 保留其 `Solid` 拓扑，**没有拆成散装面片**——因此散热罩以外的主变压器、接线柱壳件、功率管、支架、电感等可直接参与 `Shape.common()` 布尔体积干涉计算（已在链接模型上实测验证）。
2. **PCB（`#48`）精确实体化**：取板顶面 `Z=0` 上最大平面（1 个外轮廓 + 4 个安装内孔环）向下 `extrude(Vector(0,0,-1.6))` 生成单一有效实体 `PCB_MainBoard`，轮廓、R2 圆角与 4 孔位置与 STEP 完全一致，体积 `15399.54 mm³`。原 STEP 板壳其余 73 面存在自交/开边，未直接保留坏壳。
3. **可缝合壳体恢复为正体积实体**：`#37、#38`（两个 M3.5 金属框接线柱）、`#39、#53、#55、#68`（4 个铝电解电容）、`#59、#60、#69、#71`（4 个贴片陶瓷/被动件）、`#62`（贴片功率电阻）在**深拷贝面片**上经过去向修复、缝纫与平面 `FaceMakerBullseye` 补底盖，恢复为 `isValid=True` 的正体积实体。
   - 注意：所有修复都在 `f.copy()` 深拷贝面上进行，绝不改动原始 TShape。
4. **损坏件按实测原位等价实体重建**（所有子实体互不重叠、各自 `isValid=True`）：
   - **`#58`（原拓扑损坏 `isValid=False`）**：隔离渲染确认它是**立式铜绕组电感**，不是普通电容（磁芯端面 `r=2.75`、外缠黑带 `r=3.75`、内部铜绕组外露成橙铜环、底部两根扁脚）。按实测尺寸原位重建为 5 个互不重叠的有效实体（`Choke_F58_*`）：
     - 深灰磁芯圆柱：`r=2.75 mm`，`Z=1.00~17.50 mm`，中心 `(111.60, 55.81)`；
     - 橙铜绕组环：外径 `r=3.62`、内径 `r=2.75`（与磁芯相切不重叠），`Z=1.06~17.44 mm`；
     - 黑色外缠绝缘带：内径 `r=3.62`、外径 `r=3.75`，`Z=1.48~16.52 mm`，并按原模型开孔位置切出 3 个侧窗（方位角 `-39°、4°、44°`，`Z=2.0~3.85 mm`）；
     - 2 个镀锡扁平引脚：截面 `1.04 × 0.55 mm`，中心 `(111.60, 58.82)` 与 `(111.60, 52.82)`（间距 `6.0 mm`），从 `Z=-3.02` 延伸至本体底面 `Z=1.0`。
   - **`#49、#63`**（损坏微贴片壳）：按原最优包围盒中心与实测尺寸 `0.81 × 1.61 × 0.31 mm` 重建为带镀锡端头的贴片电阻实体（`SMD_MicroResistor_49/63`）。
5. **保留原有效 Shell 拓扑不硬封**：`#56、#57、#70、#72`（板底贴片二极管，各 69 面）、`#61`（扁平磁件，229 面）、`#73`（十字盘头螺钉，34 面）在原 STEP 中 `isValid()=True` 但壳体非完全闭合，保留其原始 Shell 曲面与配色，渲染干净、不伪造实体体积。
6. **多材料合并壳 `F36` 按材质拆分**：原 `F36`（995 面）把散热罩、PFC 磁芯、蓝电容、黄 X2 电容、铜绕组、白尼龙骨架、绿油/金属支架合并在一个壳里且单色。按原 STEP 自带的 13 种材质颜色面集合拆成 `GrpF36_*` 命名曲面特征（其中黑色 `(0.35)` 面再细分出 `PFC 磁芯顶面`、`PFC 金属卡扣压片` 独立特征，共 `15` 个 `GrpF36_` 特征），使散热罩、深灰铁氧体磁芯、银卡扣、蓝电容、铜绕组各自获得正确材质色。
7. **16 个微小单面片不删除**：索引 `40–47、50–52、54、64–67`（多为面积 `<0.1 mm²` 的零碎残片，全部 `isValid=True`）集中放进 `Grp_STEP_Micro_Faces_Hidden` 并设 `Visibility=False`。源几何零丢弃，正常视图与链接模型保持干净。

---

## 4. 配色与材质方案（按真实照片像素校准）

### 4.1 校准方法

- 从高清实物原图（官方手册内嵌 `3351×2613` 原图 `official/extracted/CN_p1_product_photo_xref22_3351x2613.jpg`、立创近正俯视 `photos/A111F2F224DCC01566CEE0B47C92720B.jpg`）直接采样关键材质的中位像素 RGB：
  - 黑阳极散热罩受光面：`RGB ≈ (43,44,45)`；
  - 变压器奶油黄胶带受光顶面：`RGB ≈ (240,236,203)`（偏浅象牙黄，不是深黄/芥末黄）；
  - 电容银色铝顶：`RGB ≈ (215,215,212)`；黑套管暗部 `RGB ≈ (25~40)`；
  - 蓝色 Y 电容：`RGB ≈ (0,77,168)`；PFC 深灰铁氧体顶面：`RGB ≈ (106,106,106)`；铜 Litz 线高光/中间调 `(241,185,135)` / `(226,145,92)`。
- 实测了 FreeCAD `Shaded`（默认头灯）顶面渲染增益：`输出 sRGB ≈ 输入 × 0.81 + 0.045`。直接把黑色设为 `(0.05)` 会在渲染中压成死黑导致散热槽与磁件轮廓全糊；因此按上述增益**反推 `DiffuseColor` 输入值**，使 `Shaded` 平滑着色下的实际观感贴近照片，同时保证相邻黑色件（散热罩 vs 黑塑壳 vs 黑套管 vs 铁氧体磁芯）层次分明。
- 所有叶子统一：`DisplayMode = "Shaded"`、`Deviation = 0.06`、`AngularDeflection = 10°`，同时写入 `ShapeColor` 和逐面 `DiffuseColor`。

### 4.2 主要材质配色表（脚本 `PALETTE`）

| 部件/材质 | `DiffuseColor` RGB (0~1) | 实物依据与细节处理 |
|---|---|---|
| 黑色阳极氧化散热罩 | `(0.16, 0.16, 0.168)` | 哑光黑铝氧化色，散热槽内底板单独加深至 `(0.06,0.06,0.07)` 形成真实槽深与圆角槽轮廓 |
| PFC 铁氧体磁芯顶面 / 金属卡扣 | `(0.38, 0.38, 0.41)` / `(0.80, 0.82, 0.85)` | 深灰磁芯配 8 块镀镍银色卡扣压片，四角露出铜绕组 |
| 主变压器黄胶带 | `(0.99, 0.96, 0.85)` | 浅奶油象牙黄绝缘胶带，引脚底部 `Z<0` 着镀锡色 |
| 变压器窗口铜 Litz 线 / 铜箔 | `(0.92, 0.53, 0.25)` / 衬底 `(0.16,0.12,0.09)` | 14 根相切圆铜线 + 小窗 4 根扁铜箔，下垫深棕灰铁芯暗隙层 |
| 铝电解电容 | 银顶 `(0.97,0.98,0.99)`、套管 `(0.105,0.11,0.125)`、防爆纹槽 `(0.36,0.36,0.38)`、脚 `TIN` | 黑套管 + 亮银顶 + 清晰 `Y` 防爆刻痕与顶部倒角环；`#39` 另保留套侧银灰极性条；`#10` 小电容用相对面积阈值保证小顶面十字纹清晰 |
| 蓝色安规 Y 电容 / 压敏件 | `(0.015, 0.32, 0.78)` | 钴蓝色环氧包封 + 镀锡引脚；含 F7、F9、F36 蓝电容桶与 F36 亮蓝圆柱件 |
| 黄色 X2 薄膜安规电容 | `(0.97, 0.80, 0.20)` | 输入侧黄色方块薄膜电容 |
| 输入保险丝 `FUSE`（`#20`） | 棕褐 `(0.34, 0.17, 0.11)` + 引脚镀锡 `(0.88,0.89,0.91)` | 原 STEP 面 `(0.35)` 为保险丝本体（`0.8` 才是引脚，已纠正早期反转），保留模型自带的 `FUSE` 浮雕字 |
| 输入 EMI 滤波/屏蔽壳模块（`#4`） | 金属壳 `(0.88,0.90,0.92)`、镍框 `(0.80,0.82,0.85)`、顶贴 `(0.62,0.24,0.20)`、脚镀锡 | 精确按原 `(0.84,0.45,0.39)` 单面贴标，不误染整块顶面 |
| TO-220（`#21/22`） | 黑塑封 `(0.10,0.105,0.12)`、银背板 `(0.88,0.90,0.92)`、脚镀锡 | 原 `(1,1,1)` 24 面为 3 根引脚、金属背板位于 `X≤49.3` 区，已按实测面位置精确区分 |
| M3.5 金属框接线柱（`#37/38`） | 镀镍框 `(0.80,0.82,0.85)`、铜螺母/内衬 `(0.88,0.68,0.26)`、十字盘头钢螺钉 `(0.95,0.96,0.98)`、焊脚镀锡 | 螺钉头外伸段（`X>129.2`）银白十字槽，框内铜合金螺母呈黄铜色 |
| 蓝 ADJ 电位器（`#6`） | 蓝壳 `(0.015,0.32,0.78)` + 银白调节螺丝 `(0.97,0.98,0.99)` | 与实物蓝色方电位器一致 |
| 绿 LED（`#34`） | 发光体 `(0.12,0.88,0.22)`、法兰 `(0.80,0.94,0.80)`、脚镀锡 | 绿色灯帽 + 浅色法兰圈 + 银脚 |
| PCB 与丝印 | 板面 `(0.04,0.50,0.25)`、孔壁 `(0.03,0.34,0.17)`、丝印环 `(0.94,0.95,0.94)` | 深绿 FR-4 阻焊，孔壁稍深，安装孔外白色丝印圆环 |

### 4.3 外观补充层（可在脚本 `OPTIONS` 独立开关）

1. `add_nameplate`（默认 `True`）——散热罩铭牌（`Grp_Labels_Silkscreen` 下 8 个特征）：
   - 自动在散热顶板 `Z=20.8` 面（外框内含全部散热槽内环）搜索避开所有孔槽且留安全间距的空白矩形，并用 5×5 网格点 `isInside` 在面验证，贴合放置白色贴纸（厚 `0.14 mm`，与板面留 `0.01 mm` 防共面闪烁间隙）；
   - 顶部蓝色 `MORNSUN` 厂牌条 + 白色 `MORNSUN` 凸字 + 5 行黑色参数文字（内容与官方实物铭牌一致：`LOF350-20B12`、`INPUT: 100-240V~ 50/60Hz`、`OUTPUT: 12V 25A(20.5CFM)`、`12V 15A(Air cooling)`、`RoHS CE MADE IN CHINA`）；
   - 文字用 `Part.makeWireString`（Arial / Arial Bold 字体）生成真实 3D 薄实体并自动限宽、等距排布在蓝条下方白色区域内，各层间留 `0.01 mm` 高差互不穿插。
2. `add_transformer_copper_bars`（默认 `True`）——主变压器窗口铜绕组表现层（在 `Grp_Transformer_Main` 下）：2 片暗隙衬底 + 14 根主窗相切圆铜 Litz 线 + 4 根小窗扁平铜箔（与本体均相切接触、无体积重叠）。
3. `add_mounting_silk_rings`（默认 `True`）——4 个安装孔白丝印圆环（在 `Grp_PCB_Board` 下，从 STEP 孔环实测圆心生成，`r_in = r_hole + 1.9`，`r_out = r_hole + 3.1`）。

---

## 5. 官方规格关键数据与接口定义（建模/装机引用）

来源：`official/LOF350-20Bxx_CN.pdf`（`2025.09.05-C/1`，与用户第 5 页截图同版）。详细逐项核对见 `official/FINDINGS.md`。

### 5.1 电气与系列概况

- 输入电压范围：`90–264VAC / 127–370VDC`（交直流两用，同一端子输入）；实物铭牌印刷 `INPUT: 100-240V~ 50/60Hz`。
- 主动式 PFC；隔离耐压 `4000VAC`；漏电流 `<0.1 mA`；空载功耗 `<1.0 W`；基板涂覆三防漆；效率典型 `92%~94%`（随电压档不同）；适用 `BF` 类应用、`Class I`（有 PE）或 `Class II`（无 PE）系统。
- 选型系列：`LOF350-20B12 / 15 / 18 / 19 / 24 / 27 / 36 / 48 / 54`（额定输出电压 `12V~54V`）。自然风冷功率约 `180~200.2 W`；配 `20.5 CFM` 强迫风冷时约 `300~351 W`（如 `20B12`：自然风冷 `180W / 12V 15A`，20.5CFM 风冷 `300W / 12V 25A`；`20B24` 风冷 `350.4W`）。本组件铭牌按官方主图型号做成 `LOF350-20B12`。
- **冷却风扇说明（对机箱布局重要）**：裸板**本体不自带风扇**。第 5 页下方的 `60x60x15mm FAN 20.5CFM`、`56.00` 尺寸与向上的气流箭头是**推荐外置强迫风冷风扇及气流方向参考**。因此模型忠实建成开板裸板、未加风扇；若机箱内要利用 350W 满功率档，需要用户自行另配 `6015` 风扇并留出板上方风道（手册注 12 另建议电源本体表面与客户系统保持 `≥3 mm` 安全距离，PCB 板边与客户器件推荐预留 `10 mm`）。

### 5.2 安装与紧固

| 项目 | 官方推荐值 |
|---|---|
| 安装孔位置 ①–④ 螺丝 | `M3`，建议螺丝长度 `L = 6 mm`（含穿过客户板厚后的有效长度按安装图 `L` 定义理解），推荐扭矩 **`0.4 N·m ±10%`** |
| 客户支撑铜柱/螺柱 | 建议高度 `8 mm`，外径 **`Ø6.00 mm` max** |
| 安装孔接地（注 8、9） | `Class I` 系统 ①②④ 三个位置必须接大地（⏚）；`Class II` 系统 ①②④ 三个位置必须短接（图中圆圈 ①②③④ 标记在 4 个安装孔旁） |
| 输出接线端子（M3.5 螺钉） | 扭矩 **`M3.5：0.8 N·m ±10%`**；接线线径 **`18–14 AWG`** |
| 公差/其他 | 未标注公差 `±1.00 mm`；连接器扭力大小 `M3.5, 0.8 N·m ±10%`；注意双保险丝（注 9）维修前断电；工作温度 `-40℃~+70℃`；5000 m 海拔（2000 m 以上每 1000 m 温度降额 5℃） |

### 5.3 引脚定义与连接器（第 5 页表格原文）

| 引脚 | 功能 | 产品连接器 | 客户端连接器 |
|---|---|---|---|
| 1 | `AC(N)` | `JST B5P-VH` 或同等品（1–5 脚共用此 5P 插座） | 连接器 `JST VHR`；端子 `JST SVH-21T-P1.1` 或 `PJA-018`（金升阳配件） |
| 2 | `NC` | 同上 | 同上 |
| 3 | `AC(L)` | 同上 | 同上 |
| 4 | `NC` | 同上 | 同上 |
| 5 | `PE`（接地符号 ⏚） | 同上 | 同上 |
| 6 | `FAN−` | 康导 `2.5XHS-2A` 或同等品（6–7 脚共用 2P 风扇座） | 连接器 `康导 2.5XHS-2Y` 或 `PJA-008`（金升阳配件） |
| 7 | `FAN+` | 同上 | 同上 |
| 8 | `−Vo` | — | 输出端子 1（M3.5 螺钉接线柱） |
| 9 | `+Vo` | — | 输出端子 2（M3.5 螺钉接线柱） |

- **JST `B5P-VH` 官方尺寸核对**（已下载 JST 官方 `eVH.pdf` 至 `official/jst_eVH_official.pdf`，第 3 页图见 `official/jst_eVH_page3.png`）：
  - 间距（pitch）是 **`3.96 mm`**（JST VH 系列标准间距，**不是 5.0 mm**，也不是 XH 的 2.5 mm）；
  - 5 针跨距 `A = 15.84 mm`，护套总长 `B = 19.74 mm`，顶入式护套高度 `8.5 mm`、深度 `10.9 mm`、针排相对中心偏移 `3.7 mm`。
- 手册注 6 明确“器件布局仅供参考，具体以实物为准”；本模型接插件几何直接采用官方 STEP 自带连接器几何，位置与 STEP / 第 5 页示意图布局一致。

---

## 6. `App::Link` 链接方法与验证结果

### 6.1 在项目总装中链接（与项目现有 `ComponentKey` 约定一致）

目标组件已带 `ComponentKey = "MORNSUN_LOF350_20Bxx"` 的根节点 `ComponentRoot`。在宿主文档中引用时，**宿主文档须先 `saveAs` 落盘**（FreeCAD 外部 `App::Link` 的硬性要求）：

```python
import FreeCAD as App

comp_path = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/cad/components/MORNSUN_LOF350_20Bxx.FCStd"
cdoc = App.openDocument(comp_path)
croot = cdoc.getObject("ComponentRoot")

# host_doc 必须已 saveAs 到 cad/final/ 等目录下
lk = host_doc.addObject("App::Link", "PSU_MORNSUN_LOF350_20Bxx")
lk.Label = "金升阳 LOF350-20Bxx AC/DC 电源"
lk.setLink(croot)
lk.addProperty("App::PropertyString", "ComponentKey", "Assembly")
lk.ComponentKey = "MORNSUN_LOF350_20Bxx"
lk.LinkPlacement = App.Placement(App.Vector(0, 0, 0), App.Rotation())
host_doc.recompute()
host_doc.save()
```

从 `cad/final/*.FCStd` 引用时，FreeCAD 自动以相对路径 `../components/MORNSUN_LOF350_20Bxx.FCStd` 存储链接。放置到机箱目标位时修改 `lk.LinkPlacement`（注意模型 PCB 顶面在 `Z=0`、孔心在 `(5.7,5.7)` 等，必要时先计算安装孔心或板角基准偏移）。

### 6.2 已实测通过的链接与干涉验证

| 验证项 | 结果 |
|---|---|
| GUI 内 `App::Link` → `ComponentRoot` | `Shape` 非空，`183` 个 Solid、`6030` 个 Face，与源 `ComponentRoot.Shape` 完全一致 |
| 链接布尔干涉求交（`Shape.common`） | 用 `20×20×40` 测试方块探针求交：链接 `common` 体积 `8078.413 mm³`，源根对象 `common` 体积 `8078.413 mm³`（完全一致）——可正常用于机箱面板/器件干涉分析 |
| 链接逐面颜色传递 | **完整保留所有嵌套分组和逐面 `DiffuseColor`**。链接渲染图见 `previews/lof350/app_link_render.png`（链接默认 `DisplayMode="Link"`、未开 `OverrideMaterial`，直接继承组件配色） |
| 独立无头进程（`freecadcmd.exe`）只读重开组件 | 124 个 `Part::Feature` 全部 `isValid=True`（`0` 无效），`ComponentRoot` 含 `183` 实体、体积 `65232.171 mm³`、实体和体积与 GUI 完全一致；Micro 组保持隐藏 |
| 跨目录相对路径自动加载（无头、未预开组件） | 在 `cad/final/` 建临时宿主文档链接组件，保存关闭后重新只开宿主文档：自动沿 `../components/MORNSUN_LOF350_20Bxx.FCStd` 加载组件文档，链接 `183` 实体、`isValid=True`、布尔求交 `8078.413 mm³` 正常；临时宿主测试文件已删除干净 |
| 组件文件只读性核验 | 无头测试前后 `MORNSUN_LOF350_20Bxx.FCStd` 的 SHA-256 完全一致 |

---

## 7. 验证与归档文件说明

### 7.1 模型侧文件

| 路径 | 内容 |
|---|---|
| `cad/components/MORNSUN_LOF350_20Bxx.FCStd` | 最终 FreeCAD 组件（已在 GUI 保存；SHA-256 记录于 `validation.json`，当前为 `0a1cf92576eecc02951735045153a92f54514191333821c37fc54ae9e452c72c`） |
| `validation.json` | 构建/重开/精确包络/孔探针/SHA-256/`App::Link` 与无头验证汇总（`passed: true`） |
| `component_manifest.json` | 全部 `124` 个叶子特征的 `name`、中文 `label`、所属分组、实体数、面数、`is_valid`、体积、精确包围盒、默认可见性、对应源 STEP 索引、主用色 RGB 与说明 |
| `previews/lof350/` | 11 张高分辨率渲染预览（见第 8 节） |
| `scripts/build_mornsun_lof350.py` | 完整可复现建模脚本（含调色板、几何修复、等价重建、铭牌/铜线/丝印生成、重开自检与预览渲染） |

### 7.2 用户提供的原始资料（原样字节归档，未做任何编辑/压缩）

| 归档文件 | 尺寸 / 大小 | 内容 | SHA-256（已与会话原图逐字节比对一致） |
|---|---|---|---|
| `references/lof350/user_mechanical_p5.png` | `1200×1698` / `952,084 B` | 官方中文手册第 5 页（外观尺寸、建议印刷版图、引脚表、安装螺丝与螺柱示意图、注 1–9 及页脚说明） | `bbbbb845a1742c325b70a6c608d5fcf7a7a229f25ccaa2cb72e6621b940048c0` |
| `references/lof350/user_features_p1.png` | `1200×1698` / `1,049,894 B` | 官方中文手册第 1 页（高清产品斜视图、产品特点、认证标志与 9 个电压型号选型表） | `18af19a3e7bb0f593525df8d35c77bbcb6e42be54f6b7d9779588900a90bdfeb` |

### 7.3 `official/` 官方与权威资料

| 文件 | 说明与原始来源 URL |
|---|---|
| `LOF350-20Bxx_CN.pdf` | 金升阳中文官网 `2025.09.05-C/1`（5 页，2,569,436 B）：`https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` |
| `LOF350-20Bxx_EN.pdf` | 官方英文手册 `2021.09.24-B/0`（Compel 存档镜像，字节经 `%PDF` 验证）：`https://www.compel.ru/item-pdf/280b502a0de7e00458dde7b35410b9dd/pn/mornsun~lof350-20b18.pdf` |
| `LOF350-20Bxx.stp` | 官方 STEP AP214 三维模型（18,172,097 B，模型头 `2020-12-23`）：`https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.stp.html` |
| `LOF350-20Bxx.PcbLib`、`LOF350-20Bxx.SchLib` | 官方 Altium PCB 封装库与原理图库：`https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.PcbLib.html` 等 |
| `jst_eVH_official.pdf`、`jst_eVH_page3.png` | JST 官方 VH 系列（含 `B5P-VH`）规格书与第 3 页尺寸渲染：`https://www.jst-mfg.com/product/pdf/eng/eVH.pdf` |
| `extracted/CN_p1_product_photo_xref22_3351x2613.jpg` | 中文第 1 页内嵌最高清产品照片原图（`3351×2613`，`extract_image` 原字节未重压缩） |
| `extracted/xref55.jpeg` | 中文第 5 页整张机械图内嵌原图（`1600×1202`；第 5 页机械图为位图非矢量） |
| `extracted/EN2021_p1_product_photo_xref35_2757x2313.jpg`、`extracted/en_2025_mechanical_from_official_pdf_cache.png` 等 | 英文版产品高清原图与 2025 英文版机械图缓存图（完整说明见 `official/SOURCES.md`） |
| `cn_page5_400dpi.png` 等 4 张页面 PNG | 中英文第 1、5 页 400 DPI 整页渲染（`3308×4678`），方便放大读标注 |
| `step_source_face_colors.json`、`step_items_bboxes.json`、`step_summary.json` | STEP 逐面原始颜色表（建模脚本颜色映射依赖，勿删）、74 项精确包围盒与整体摘要 |
| `step_renders/` | 官方 STEP 原样导入未改色四视图（`step_iso/top/front/bottom.png`），用于对比原始布局 |
| `SOURCES.md`、`FINDINGS.md` | 全部下载 URL 与文件哈希/大小对照表、资料核对详细报告 |

补充：最新英文官网 PDF URL 为 `https://www.mornsun-power.com/public/uploads/pdf/LOF350-20Bxx.pdf`（`2025.09.05-C/1`），本机直连该域名 IP 超时，已通过 FetchURL 核对英文文本与标注并保存其机械图缓存 PNG；本地英文 PDF 二进制为 `2021.09.24-B/0` 版。两版差异（孔距公差 `64.80±0.20`→`64.805±0.25`、扭矩写法补 `±10%`）已在 `FINDINGS.md` 核对，建模尺寸说明一律采用 2025 C/1 值。

### 7.4 `photos/` 精选实物照片（严格来源清单 `photos/sources.json`）

`photos/sources.json` 与磁盘文件保持**严格一一对应**（32 个文件 ↔ 32 条记录 ↔ **32 个互不重复的可追溯 HTTP(S) URL**），每条记录含 `image_url`、`page_url`、`sha256`、`bytes`、像素宽高、`view_type`、`sku_label`、`category` 与核对备注：

- **`photos/` 顶层：`28` 张裸板直接参考资料（`category = "bare_board_reference"`）**，来源分布：
  - 立创商城 LCSC 商品实拍原图 `17` 张（`1200×1200`~`1831×1831`，含近正俯视 `A111F2F224DCC01566CEE0B47C92720B.jpg`（`LOF350-20B12`，`1621×1621`）、`F67191AF7163E71DB74BF935A2569E60.jpg`（`LOF350-20B24`，`1776×1776`）及多张高清正底视/底斜视图）；
  - 官方 PDF 提取高清产品原图副本 `2` 张（CN `3351×2613`、EN2021 `2757×2313`）与官网 `LOF350-20Bxx-CZ` 白底裸板图 `1` 张（`640×640`）；
  - StepperOnline 原厂系列无水印大图 `1` 张（`so_lof350-20bxx-1.jpg`，`1500×1500`，铭牌 `LOF350-20B36`，与手册第 1 页同棚拍视角高清版）；
  - Audiophonics 商品图/接线示意 `3` 张（其中 `audio_desc_DESC_SCHEMA.jpg` 为接线示意图 `view_type=diagram`）；
  - eBay 商品图 `3` 张（含 `LOF350-20B48` 尺寸参数宣传合成图 `eb48_1_lqw.jpg`，已注明非纯实拍特写）；
  - `blog.exz.me` 装机内部实拍 `1` 张（`blog_orig_IMG_20241230_002105.jpg`，LOF350 裸板装机俯视，变压器/黑护罩/电容簇/走线清晰）。
- **`photos/context_and_variants/`：`4` 张对照背景图（`category = "context_or_variant"`，不要当作裸板布局依据）**：
  - `0C27E36C78E4E7A9914359D728CC29DC.jpg`：带外壳衍生型号 `LOF350-20B24-C` 输出端正视（仅用于看 `-Vo/+Vo`、风扇座、LED、ADJ 相对位置关系）；
  - `blog_orig_IMG_20241230_001907.jpg`、`001939.jpg`：外壳背板/侧板外观图（非裸板）；
  - `blog_orig_IMG_20241230_001546-1.jpg`：睿登 RD6006 模块侧立图（主体非 LOF350，仅保留接线上下文）。
- **清洗剔除说明**：已删除子代理早期下载候选池中的无关电源图、字节完全重复的 4 张 `blog_*` 重复副本、2 个重复 300×300 低清缩略图记录，以及 5 个备注明确“未框到铭牌/非铭牌”的本地 ASR 铭牌裁剪与 1 张无 URL 的本地拼图（其原图来自公开 ASR 附件页，如需复查可访问 `https://www.audiosciencereview.com/forum/index.php?threads/dual-merus-ma12070-amplifier-sabaj-a20-fully-balanced-pictures-inside.23311/page-19`）。

---

## 8. 预览图清单（`previews/lof350/`）

| 文件 | 内容 |
|---|---|
| `isometric.png` | 主等轴测视图（`1800×1350`，白底，`Shaded` 平滑着色）——最接近整体实拍观感的主视图 |
| `isometric_rear_ac.png` | AC 输入侧斜轴测（可见输入白色针座、X2 黄电容、棕保险丝、蓝 Y 电容与 EMI 金属壳） |
| `isometric_opposite.png` | 对侧斜轴测（背面散热罩、电容簇、TO-220 背板与另一侧接线端子） |
| `top.png` | 正俯视（含铭牌 `MORNSUN / LOF350-20B12`、散热槽、PFC 灰磁芯银卡扣、变压器铜窗、Y 防爆纹电容顶、4 个白丝印孔环） |
| `bottom.png` | 正仰视（PCB 背面阻焊绿、SOIC-16/SOT-23/TO-252/二极管贴片与焊脚） |
| `front_dc_terminals.png` | `+X` DC 输出端子端正视（`2000×1000` 宽幅正交：M3.5 十字盘头螺钉、铜螺母侧板、镍框、绿 LED、风扇白插座、蓝 ADJ、Y 电容） |
| `rear_ac_input.png` | `-X` AC 输入端正视（`2000×1000` 正交） |
| `side_y0.png` | `Y=0` 侧正交视图（`2000×1000`：带 `FUSE` 浮雕字的棕保险丝、黄 X2 电容、黑散热罩侧立面、奶油黄变压器、端子螺钉头与板底焊脚） |
| `side_y76.png` | `Y=76.2` 侧正交视图（`2000×1000`） |
| `internals_heatsink_cover_hidden.png` | 临时隐藏散热罩与顶面铭牌/螺钉后的内部透视图（渲染后已恢复可见性并保存；露出罩下 5P 白输入插座、`FUSE` 保险丝、蓝电容、TO-220 与铜绕组） |
| `app_link_render.png` | 外部 `App::Link` 链接到 `ComponentRoot` 后的实际渲染验证图（证明链接保留全部逐面配色） |

---

## 9. 如何重建与修改

正式带配色的 `.FCStd` **必须在 FreeCAD GUI 下运行脚本生成**：`freecadcmd` 无头模式下 `ViewObject` 为 `None`，不会把 `DiffuseColor` 写进 `.FCStd`。脚本会先无头友好的 `Import.insert` 读取几何并用已导出的 `official/step_source_face_colors.json` 恢复源面颜色映射，因此无需重复手工导出颜色表；若该 JSON 丢失且缺失校验，脚本会自动回退用 GUI `ImportGui.insert` 重新读取源面颜色。

在 FreeCAD GUI 的 Python 控制台或通过 MCP `execute_code` 执行：

```python
p = r"D:/Develop/Projects/computer cases/ITX200_AORUS_PROJECT/scripts/build_mornsun_lof350.py"
exec(compile(open(p, "rb").read(), p, "exec"), {"__file__": p})
```

默认执行全部阶段（`LOF350_MODE="all"`）：导入官方 STEP → 深拷贝修复/等价重建 → 按实物配色 → 生成外观细节层 → 全部叶子 `isValid` 与根实体不重复校验 → `saveAs` 保存并关闭 → 全新 `openDocument` 重开校验 → 再次保存 → 输出全部预览图并保存干净轴测视角。所有校验失败会直接抛出异常，不会把不合格结果标记为通过。

分阶段与开关参数（在 `exec` 的 globals 字典里传入）：

| 变量 | 可选值 / 默认 | 说明 |
|---|---|---|
| `LOF350_MODE` | `"all"`（默认）/ `"build"` / `"render"` / `"finalize"` | `build` 只建模型并做保存重开校验；`render` 对已有文档只渲染预览并保存；`finalize` 确保 Micro 组隐藏并保存 |
| `LOF350_BATCH` | `"all"`（默认）/ `1` / `2` | 预览分批：`1` 出 3 张轴测 + 顶视 + 底视；`2` 出 4 张正交侧视 + 内部透视（渲染后恢复可见性） |

外观补充层开关在脚本顶部 `OPTIONS` 字典（改后重新 `build` 生效）：

- `"add_nameplate": True` — 是否生成散热罩铭牌贴纸、蓝条与文字；
- `"add_transformer_copper_bars": True` — 是否生成变压器顶窗 Litz 铜线与铜箔外观表现层；
- `"add_mounting_silk_rings": True` — 是否生成 4 个安装孔白丝印圆环；
- `"display_mode": "Shaded"`、`"deviation": 0.06`、`"angular_deflection": 10.0` — 显示模式与网格细分精度。

重建不会修改 `references/lof350/official/LOF350-20Bxx.stp` 与两张用户原图；若文档同名已打开且是未保存半成品或本目标路径，脚本会自动先关闭再重建。
