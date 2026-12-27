# ITX200 正常装机主总装（App::Link 链接独立组件）

本目录是一套**可复现、使用 FreeCAD 原生 `App::Link` 外部链接**的整机装机方案：

- **主总装文件**：`cad/final/ITX200_MASTER_ASSEMBLY.FCStd`
- **独立组件目录**：`cad/components/verified_parts/`（每个组件是一个带 `ComponentRoot` `App::Part` 的独立 `.FCStd`）
- **链接方式**：`App::Link` 使用相对路径引用 `../components/verified_parts/<组件名>.FCStd`（写入 `.FCStd` 内部 `<XLink file="../components/verified_parts/...">`）。在组件文件里修改零件后重开主总装会自动更新；移动整个项目文件夹也不会断链。
- **校验与记录**：`references/normal_assembly/`
- **预览渲染图**：`previews/normal_assembly/`

所有脚本均通过 `Path(__file__).resolve()` 相对定位仓库根目录，**不硬编码电脑盘符**（两台电脑通用）。原有总装和原组件文件未被覆盖或修改。

## 为什么不用旧 FINAL 或拉下来的 V2/V3 / rebuilt 直接修

1. 旧 `ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd` 没有任何 `App::Link`，是把各阶段整机快照直接拷进一个文件：隐藏了本来在原位零干涉的原生组件组，换上朝向/坐标假设冲突的 `*Real*` 组（主板背面朝上、AM4 背板嵌进插座、显卡穿 CPU 散热、CPU 组件掉在 `(0,0,0)`、两套延长线同亮等）。旧 `validate_project.py` 只查 `Shape.isValid()` 不查干涉，且把 1,344 个隐藏布尔刀具体算进了“1,519 个 Shape”。
2. 另一台电脑提交的 `VERIFIED_ASSEMBLY_V2/V3` 与 `MODULAR_ASSEMBLY`：
   - `V3` 自带文档明确标注为未通过的诊断产物（GPU 伸出机框外、内存穿主板被标为 intentional 等）。
   - `rebuilt/` 独立组件是示意块级配合审查模型（板无安装孔、PCIe/ATX/EPS 插座是无内腔实心示意块、示意块组内互叠，机箱后板未开 IO/电源孔），且总装脚本未考虑可见性把散热隐藏配件/参考框一起拷入。
3. 而项目 R3 原生组件在原机箱坐标下经我们**逐实体精确布尔实测**互相之间以及跟机框开孔均为零干涉——是真正适配这台 200×200×100 机箱的几何。因此主总装从这些经过实测的原生几何拆出独立组件文件（外加用户指定的官方 ID-COOLING 散热和 15 mm 猫扇）。

## 用户确认的配件配置（当前主总装 27 个链接组件：26 可见 + 电源线束默认隐藏）

| 组件 Key（链接文件名前缀） | 内容 | 装机位置与配合说明 |
|---|---|---|
| `Case_Panel_Front` / `Case_Panel_Rear` / `Case_Panel_Top` / `Case_Panel_Bottom` | PET-CF 前、后、顶、底四块围边外表面板（按立式方位命名，R10 圆角 + 45° 斜接细缝，替换原 `Case_Frame`） | 组成立式外框（`X∈[0,100], Y∈[0,200], Z∈[0,200]`）；前板保留电源键/USB/蜂窝进风与 4 个内侧 USB 螺母凸台，后板保留全部 I/O/显卡/PSU 窗孔；顶板 `Case_Panel_Top`（原 `Case_Panel_Left_Fan`）为双 8015 风扇位带装饰圆环；底板 `Case_Panel_Bottom`（原 `Case_Panel_Right`）为蜂窝格栅+斜纹槽 |
| `Case_Panel_Left` / `Case_Panel_Right` | PET-CF 立式左、右侧板（分别为原 `Case_Panel_Bottom` / 原 `Case_Panel_Top`） | 左侧板 `Case_Panel_Left`（`X∈[0,3]`）开 `121 × 121 mm` 直角风扇方孔（左缘距 CPU 散热器风扇框 `1 mm`）与扩大蜂窝进风孔，原线束孔已封平；右侧板 `Case_Panel_Right`（`X∈[97.5,100]`）保留斜边蜂窝散热阵与平行斜纹装饰槽 |
| `Case_Midplate_Front` / `Case_Midplate_Rear` | 前部/后部中间隔板（`Z∈[50,55]`，保留原主板铜柱孔、延长线孔位与线束通道） | 由侧板内藏牛腿托板（M3×10 从隔板顶面拧入）与上方悬挂凸台（M3×8 从隔板底面拧入）固定 |
| `Case_Fasteners_Inserts` / `Case_Fasteners_Screws` | 机箱新增 M3×5.7 黄铜热熔螺母（27 颗）与 ISO 10642 沉头螺钉（M3×8 ×24 + M3×10 ×3，共 27 颗）装配位置模型 | 左/右侧板各 6 颗周边沉头螺钉；前隔板保留 3 颗 M3×10；PET-CF 打印与热熔螺母孔径说明详见 `docs/PETCF_CASE_SPLIT_GUIDE.md`。旧 `Case_Frame.FCStd` 保留在磁盘但不再被主总装链接 |
| `Mainboard_X570` | X570 I AORUS PRO WIFI 主板（含 AM4 插座、内存槽、PCIe 槽、接口座、铜柱螺钉） | PCB `Z 43.4..45.0`，插槽面朝 `-Z`（此机箱下层为 CPU/内存舱、上层为显卡/电源舱的原生水平分层布局） |
| `Board_Backplate_Armor` | AM4 钢背板与主板背面护板装甲 | 位于主板背面 `+Z` 侧（`Z 45..48.72`） |
| `CPU_Ryzen5800X` | AMD Ryzen 7 5800X（40×40 直角方基板 + 背面 1,331 根 PGA 金针阵列 + Pin-1 金三角 + 圆角 IHS 激光刻字丝印槽） | 插在 AM4 插槽内腔中（2026-12-27 按实物照片修正落座深度，IHS 冷头接触面由旧 `Z=34.6` 修正为 `Z=37.6`，距 PCB 正面 5.8 mm）；1,331 根金针（半径 0.30）穿过 `P004` 触孔板插进底座 `P003` 针孔（孔半径 0.322），针尖离 PCB 表面 0.95 mm 不触板，全 0 干涉 |
| `CPU_Cooler_IS53XT_Heatsink` / `CPU_Cooler_IS53XT_Fan`（原合并链接 `CPU_Cooler_IS53XT` 已拆分替换） | **ID-COOLING IS-53-XT BLACK**（官方规格含风扇总高 53 mm = 裸本体 36 mm + 风扇 17 mm，外形 94×94 mm，风扇 92×92×17 mm） | 本体与风扇按原生零件拆为两个独立引用组件原位组装（本体 82 件、风扇 27 件）。冷头接触面 `Z_local=0` 贴修正后的 CPU IHS 面（世界 `Z=37.6` / 立式世界 `X=37.6`），绕 X 旋转 180° 使散热本体朝下挂装。**详见下方高度说明** |
| `Memory_DDR4_Kit` | 金士顿 FURY Beast Black DDR4 黑马甲内存（v5 精修；单条独立母模型另存 `cad/components/Kingston_FURY_Beast_DDR4.FCStd`） | 一体封闭起伏顶桥 U 壳 + 左鳍块 5 斜透槽 + 官方斜纹 FURY/BEAST/DDR4 凸框字标；MO-309 圆弧插入边（矢高 0.5 mm，平齐金手指内端对应 2.6/2.1 mm 焊盘长），每面 144（77+67）/ 0.85 mm 节距与主板触点逐根对齐；插入槽中心 `Y=44.3/52.9`、金手指尖 `Z=38.5`，厚件 `Z≤30.70` 避槽，对主板槽体/护边/防呆键/触点与内部各特征实测全 0 重叠（脚本 `scripts/fix_parts/memory_fury/refine_fury_v5.py`） |
| `RearIO_Shield_Ports` | X570 I AORUS PRO WIFI 一体式后置 I/O 罩 | AORUS 面板、开孔标识、顶部卡扣与下沿金属边。USB、视频、网口、音频和天线连接器随 `Mainboard_X570` 主板组件 |
| `VRM_Heatsink_Armor` | 供电散热装甲（重做：多折面斜面 + 装饰斜槽 + AORUS 字标） | 主斜面按官图标定坡度下倾约 17°（内脊 `Y≈164, Z≈17.1` 至外沿 `Y≈191, Z≈8.67`），4 个互不重叠分块主体各为单实体，含 4 条深斜槽（黑底衬）、下部细斜纹槽、斜面 `AORUS` 浮雕字与底部邻件避位腔；原位 0 干涉（脚本 `scripts/fix_parts/vrm_armor/refine_vrm_armor.py`） |
| `Chipset_PCH_Cooling` | X570 芯片组底座/装甲/风扇 | 原位，0 干涉 |
| `Case_Fans_Noctua_8015` | **15 mm 猫扇**（Noctua 官网 NF-A8 PWM 官方 STEP 仅轴向缩 0.6 到 15 mm，剔除 NA-AVP 超厚附件与贴纸圆片，叶轮缝合封成闭合实心体，配 8 颗钢螺丝，无旧棕色 L 支架） | 中心 `(Y=59.5, Z=55)` 与 `(Y=140.5, Z=55)` 对准侧壁风孔；孔距 71.5 mm 实测零偏差；外框 `X [3.0,18.0]` 贴内壁；叶轮全在框内，全机 0 干涉 |
| `Front_USB_Ports` / `Front_USB_Fasteners` | 前置双 USB-A 与热熔螺母/螺钉 | 前板原位窗口，USB 法兰对安装柱做布尔避让后 0 干涉 |
| `Power_Button_Switch` / `Front_Panel_Leads` | 前置电源按键、USB/F_PANEL 插头与面板线 | 开关穿前板 `(X=156, Z=21)` 圆孔；插头干净对接主板 FUSB/F_PANEL 口 |
| `GPU_Gigabyte_4060LP` | 技嘉 GV-N4060OC-8GL 半高三风扇显卡（`VideoCard` 干净本体 + KiCad x16 双面金手指 82×2、防呆缺口） | 上层卡位（背板朝下、三风扇朝上），补全的金手指插入转接母座内腔；挡板与视频口贴后窗 |
| `PCIe_Riser_Assembly` | 京兆 GIGA-MEGA PCIe 4.0 双反向 ITX 延长线（108 mm 孔距铜圈耳、LOTES x16 母槽、公头金手指与拉片、3 股细圆棱黑排 + 白喷码） | 主板端公头插主板 PCIe 槽内腔；显卡端母槽承接显卡金手指；3 股连续细棱排线两端埋入两端接头 ≥2 mm；全机精确干涉 0 |
| `PSU_FLEX_500W` | FLEX-ATX 500W 电源本体（40 mm 风扇网罩、三点安装螺钉；**IEC C14 品字口已按 IEC 60320-1 Sheet C14 标准重做**） | 右侧电源位，后风扇对后板圆孔；品字口为 `2.0×4.0` 三根平行扁脚（N-L 中心距 14.0 mm、地脚偏距 4.0 mm，E 上中 N/L 下为正向品），黑色斜顶护框井 24×16 / 腔深 17 mm，装在电源后壁内侧 `Y≤195.1` 正对后板窗，对机框与电源其余件 0 干涉 |
| `PSU_Power_Cables`（**默认隐藏**） | 电源三组连续供电线束（链接保留在总装中，主总装里 `Visibility=False` 隐藏） | 插头壳贴合主板 ATX 底口、EPS 底口、显卡口（与插座贴合距离 0.0 mm、重叠 0）；导线起始点深入自有插头内部 2.5 mm 保证物理连通（每个特征全实体连通组数=1），2 mm 直径圆柱+关节圆球形成圆滑弯角连续线；走“走廊路点 + 精确 OCCT 布尔搜索”（不取体素阶梯路径、不切角不断段），按三维分层互不交叉路径布线：EPS8 走低层前槽 `Y≈7.2, Z≈7` → 竖井 `X≈142` → 护套右侧 `(164, 44.95, 66)`；ATX24 走 `Y≈13.5` → 竖井 `X≈120` → 护套左侧 `(126, 44.95, 65)`；GPU 走前部上方 `Z≈79` 飞越两条竖井 → 护套中间 `(148, 44.95, 79)`。末端均为纯 `+Y` 到 `Y=44.95`（距电源出线护套端面 `Y=45.0` 仅 0.05 mm，零穿透），跨线束与外部精确布尔重叠均为 0 |

### IS-53-XT 高度的物理事实（需要知晓）

- 注：本节硬件行的 `Z` 坐标为平放建模坐标（平放底板 `Z=0`）。立式装配后平放底板已转至立式左侧板（`Case_Panel_Left`，`X∈[0,3]`），其上的大开口位于立式机箱左侧板，用于 `120 mm` 风扇方孔。
- IS-53-XT 官方**含风扇总高为 `53 mm`**（裸散热本体高 **`36 mm`** + 风扇厚度 **`17 mm`**，外形 94×94 mm、风扇 92×92×17 mm）。修正 CPU 落座深度后冷头贴在 IHS 顶面（`Z = 37.6` / 立式 `X = 37.6`）：**裸散热鳍片顶位于 `Z = 1.6 mm`**（距主板正面 PCB `41.8 mm`，仅比 I/O 挡板外沿 `X = 3.1` 高 1.5 mm，与实物照片齐平一致）；**若装上风扇**，风扇外底面位于 **`Z = -15.4 mm`**（比机箱外平面低 **15.4 mm**，对应平放高度说明）。
- 经逐实体精确布尔检查：CPU（含插进插座针孔的 1,331 根针脚）、散热本体、风扇以及所有其他配件（主板含插座新内腔、内存、供电/芯片装甲、显卡、电源、转接、面板件，含装入左侧板 `Case_Panel_Left` 穿方孔状态）**重叠体积全部为 0**。
- 若日常按实物照片状态**拆掉 CPU 风扇使用**，裸散热顶面（`X = 1.6`）完全收在机箱左侧板外表面（`X = 0`）以内，无需外凸让位；若装上原配 17 mm 风扇，则通过左侧板 `121×121` 方孔向外伸出约 `15.4 mm`，竖直放置时需注意左侧悬空让位。
- **全蜂窝左侧板 `Case_Panel_Left_AllHex`（左侧板方案2：全蜂窝 + 无 CPU 风扇、无 120 mm 方孔）已做内侧打薄 1.5 mm**：蜂窝格栅区（局部 `x 16~184, y 16~184`，313 个六角孔）内侧切掉 1.5 mm，格栅厚度由 3.0 → **1.5 mm**（局部 `z=0~1.5`，世界 `X=0~1.5` 外表面平齐）；外围 16 mm 宽边框保持 3.0 mm 原厚，6 个沉头螺丝孔、外侧装饰环槽与外轮廓完全不变。原因：裸散热鳍片顶在世界 `X=1.6`，原 3.0 mm 全蜂窝板内侧伸到 `X=3.0` 会与散热块重叠（并集干涉约 `619.67 mm³`）；打薄后留有 **0.1 mm 间隙、干涉为 0**，与方案内其他已安装零件也无干涉。生成/复现脚本：`scripts/fix_parts/case_split/thin_left_allhex_inner.py`（离线校验报告 `references/normal_assembly/left_allhex_inner_thin_report.json`）。

### 为什么没把七彩虹 RTX 5060 Ti Mini W OC 装进本机主配置

本机箱卡位按半高（Low Profile 69 mm 高、40 mm 厚）显卡设计。七彩虹 RTX 5060 Ti Mini W OC 官方高度 **123 mm**（全高卡），强行放入会超出卡位/与电源干涉；它继续作为独立精细模型保存在 `cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd`，未强行塞进本主总装。

> **新布局对比总装 `AC_DC_Full_Hight_GPU`**（不影响上面的原主总装）：`cad/final/AC_DC_Full_Hight_GPU.FCStd` 移除了原显卡、FLEX 电源本体与机箱后面板，装入全高双槽七彩虹 RTX 5060 Ti（`LinkPlacement = (56.0, 196.9, 128.0)`：白色外壳顶部 `Z=5.0` 距底板内侧平面 `Z=3.0` 正好 `2.0 mm`，白色外壳 `Y=16.9..196.9`、挡板主面 `198.9..199.9` 均收在 `Y≤200` 内；底板及个别紧固件链接改指向带局部让位切口的变体 `Case_Panel_Bottom_ACDC` / `Case_Fasteners_Inserts_ACDC` / `Case_Fasteners_Screws_ACDC`，切口位于 `Z≥4.0` 不伤底面）。`PCIe_Riser_Assembly` 链接改指向专用变体 `PCIe_Riser_FullHight_GPU.FCStd`：显卡端母口已替换为从 ADT-Link 官方 STEP 提取的 **LOTES `AAA-PCI-014-K20` 原厂母槽实体**（`89.0 × 11.15 × 8.78 mm`、1.80 mm 槽道带 0.3 mm 喇叭口倒角、7.75 mm 插入深度、侧壁方格筋与斜鼻端块，提取脚本 `extract_lotes_official.py`，缓存 `references/pcie_riser/lotes_official_breps/housing.brep`）：槽道中心对齐显卡 PCB 中面 `X=61.10`、槽口端面世界 `Z=120.65` 朝下接卡、腔顶 `Z=128.40`（显卡 PCB 顶边 `128.0` 留 0.40 mm 间隙）、防呆键中心 `Y=140.27` 正对显卡金手指缺口中心 `Y=140.27`；耳片（孔距 108.0 mm 带铜衬套）贴隔板安装凸台内侧，转接 PCB 位于槽顶上方与耳片叠合，配 M4 内六角螺丝与小十字螺丝，全机干涉实测为 0，并恢复了原厂黑/银/金/铜配色；母口随后按用户实测图进一步精修（`rebuild_riser_185_lotes.py`）：转接 PCB 严格居中在槽道中面 `X=61.10`（`X 60.30..61.90`、厚 1.6 mm、Y 长 90 mm），两侧面各布一排双面焊点细焊脚；两端耳片开 **`10.8 mm × 4.2 mm` 腰形长圆孔**并嵌外圈 `12.8×6.4` 金属鸡眼，孔距 **108.0 mm**，耳外跨距 **122.0 mm**、内部压条跨距 **93.0 mm**（配 93 mm 长压条与两端螺丝），低端带防掉卡扣；排线总长按用户实物改为精确 **`18.5 cm = 185.0 mm`**（解析直线+圆弧 U 形中心线，OCCT 长度精确 185.0 mm，最小弯半径 3.5 mm、G1 连续、三股 Y 位置与公头护套原厂边距不变；排线端部 1.35 mm 焊入 PCB 背面而不穿透正面 `X=61.90`），全部尺寸探针实测与全零件精确干涉 0 验证见 `references/normal_assembly/ac_dc_riser_185_lotes_validation.json`）。前后中间隔板链接改指向连续扩展变体 `Case_Midplate_Front_ACDC` / `Case_Midplate_Rear_ACDC`（在原板 **5 mm 板厚平面 `X=50..55`** 内直接连片外扩，两面与原板完全平齐：前板补齐 `Y 43.5..72.5, Z 125.3..180.75`、后板补齐 `Y 156..183.5, Z 125.3..180.75`，内凹角与原板一致的 R4.5 圆角；**只加原板外轮廓之外的材料，原板所有孔位/沉孔/凸舌 100% 原样保留**；仅在安装孔内侧加同轴圆柱凸台 OD8 伸至 `X=58.5` 衔接延长线固定耳 `X=58.8`，开 `Ø4.2` 同心通孔：前孔 `(Y=56.27, Z=129.45)`、后孔 `(Y=164.27, Z=129.45)`，并在 `Case_Fasteners_Screws_ACDC` 中保留 2 颗 M4 固定螺丝；与所有外部零件精确布尔 0 重叠，脚本 `scripts/fix_parts/pcie_riser/acdc_fullheight/build_midplate_extensions.py`）。后面板链接 `Case_Panel_Rear` 改指向纯参数化整体后板变体 `Case_Panel_Rear_5060.FCStd`（**唯一参数化源码脚本 `scripts/build_case_panel_rear_5060.py`**，改尺寸只改 `PARAMS` 重跑，不复制旧实体、不打补丁、不塞填孔柱、不叠旧骨架：外平面精确在原后板平面世界 `Y=200.0`（平直段 Z `10~190`），上下外框为与机箱顶/底板同轴同心的 **R10 圆弧**（圆心世界 `(Y=190, Z=190)` 与 `(Y=190, Z=10)`，内平面 `Y=195.2`）；内侧 I/O 打薄内凹台阶槽底 `Y=199.0` 留 1.0 mm 打薄边条 + 内侧显卡尾部矩形让位盲槽（槽底 `Y=197.05`，板皮 2.95 mm）；只开两个规整窗：主板 I/O 直角窗 `X 5.10~49.90, Z 23.37~182.12` 和显卡全挡板/接口/散热一体圆角窗 `X 59.0~96.3, Z 22.3~143.7`（完整包住显卡挡板 `59.5~95.8, Z 23.3~143.2` 与底部折脚）；电源品字口、旧风扇孔、旧半高窗在外表面均不存在；按严格 `>0.01 mm³` 阈值实测全部非变体零件精确干涉为 0，验收 `references/normal_assembly/ac_dc_rear_panel_5060_validation.json`）。

## 复现流程

1. **构建独立静态组件**（在 FreeCAD GUI Python 控制台或 MCP 中执行 `scripts/normal_assembly/build_components.py` 的 `main()`）：
   生成 `cad/components/verified_parts/` 下的各组件 `.FCStd` 和 `component_extraction_manifest.json`（自动清理被替换的旧散热/风扇文件）。
2. **生成电源线束组件**（无头 `freecadcmd` 单进程，秒级完成）：
   用 `freecadcmd.exe` 执行 `scripts/normal_assembly/clean_cables.py` 的 `main()`（内部使用 `fast_occ.py` 的 `OverlapIndex` 做 numpy 预筛 + 逐实体精确 OCCT `common` 复核）。输出 `cad/components/verified_parts/PSU_Power_Cables.FCStd` 与 `references/normal_assembly/cable_routing_report.json`（含 `cross_branch_overlaps`、`external_index_overlaps_on_full_features`、`connected_groups_per_feature` 与 `invalid` 校验，要求全部为空/0 重叠/连通组=1）。旧的 `run_cables_fast.py` / `build_psu_cables.py` 直接成文法会产生断线，仅留档不要再用。

   > 注意：FreeCAD GUI 若已打开同名旧组件文档（如 `PSU_Power_Cables`），`doc.save()` 会把内存里的旧几何覆盖回磁盘。`apply_colors_and_finalize.py` 已做防护：先关闭主总装与所有 `verified_parts` 组件文档（无保存），再从磁盘全新 `openDocument` 后上色保存。手工改组件文件前也请先在 GUI 关掉对应旧文档。
3. **构建/更新 `App::Link` 主总装**（在 `freecadcmd` 或 GUI Python 中执行 `scripts/normal_assembly/build_master_assembly.py` 的 `main()`）：
   自动链接 manifest 中组件与 `PSU_Power_Cables` 共 **27 个组件**（其中 PET-CF 机箱 10 个组件由 `scripts/fix_parts/case_split/build_split_case.py` 生成），保存后全新重开验证外部相对路径链接加载和包围盒。
4. **并行精确跨组件干涉审计**（独立 `freecadcmd` 工作进程池 + 看门狗自动拆分重试，不占 GUI 线程）：
   运行 `python scripts/normal_assembly/run_overlap_parallel.py` → 输出 `references/normal_assembly/cross_component_overlap_audit.json`。
5. **GUI 上色、全套预览渲染、爆炸恢复、保存与全新重开验收**（在 FreeCAD GUI 中执行 `scripts/normal_assembly/apply_colors_and_finalize.py` 的 `main()`）：
   输出 `previews/normal_assembly/*.png` 与 `references/normal_assembly/final_gui_reopen_check.json`，并在 FreeCAD 窗口中打开主总装供查看。
