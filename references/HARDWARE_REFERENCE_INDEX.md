# ITX200 项目硬件建模参考资料索引（本轮新增标准与实物图）

本索引汇总本轮为用户确认的配件建模/修复从网上检索、下载并保存在项目内的官方标准图纸、官方 STEP、数据手册与实物照片。所有原始 `SOURCES.md` 与详细测量数据均保留在各子目录下，子目录内 `_scratch/` 存放的是下载过程中产生的网页缓存、临时脚本与重复图片副本（无损归档，未删除原始素材）。

## 1. 内存：金士顿 Kingston FURY Beast Black DDR4 黑马甲 + JEDEC MO-309
目录：`references/ram_fury_beast/`
- **用户提供的两张实物参考图**（原图未改动）：
  - `user_front_fury_beast_ddr4.png`（正面高清）
  - `user_perspective_fury_beast_ddr4.png`（斜侧透视，含顶部斜鳍与顶面 FURY 小字）
- **标准机械图纸（DDR4 UDIMM 288-pin，JEDEC MO-309）**：
  - `amphenol_ssio_ddr4_socket_datasheet.pdf` / `amphenol_ddr4_socket_datasheet_0p85mm.pdf`、`amphenol_10136688_mo309_layout_drawing.pdf`：Amphenol 官方图纸（明确标注 `REFER TO JEDEC MO-309`，矢量工程图，用于精确提取 0.85 节距、0.60 触点宽、板厚 1.40±0.10、缺口宽 1.50 / 深 3.85、缺口中心偏距 5.575 / 距端 72.25）。
  - `MO-309_module_layout_sheet2_full.png`、`MO-309_key_notch_detailM_3p85_1p50.png`、`MO-309_side_notches_and_thickness_detailN.png`、`MO-309_socket_mating_and_pins_sheet1.png`：MO-309 高清页截图。
  - `micron_8gb_udimm_mo309.pdf` / `micron_16gb_udimm_mo309.pdf` 及 `micron_*_zoom.png`：Micron 官方 UDIMM 尺寸页（`0.85`、`0.60`、`3.35`、`72.25`、`126.65` 标注）与裁片。
  - `viking_ddr4_udimm.pdf`、`reference_samsung_ddr4_udimm_scan_1280.png`（CC BY 4.0 三星 4800 dpi 实物扫描图）：交叉验证。
- **金士顿官方 FURY Beast DDR4 资料**：
  - `kingston_fury_beast_ddr4_datasheet.pdf`（KF432C16BB/8，Doc 4809940B：`Height 1.34" (34mm), w/heatsink`）、`kf432c16bb1_16_datasheet.pdf`（KF432C16BB1/16，第 2 页标 `133.35 mm`、`34 mm`、`7.2 mm` 总厚与 `MODULE DIMENSIONS` 金手指分组尺寸）、`KF436C18BB_16_datasheet.pdf`。
  - **官方高清产品图 5 张**：`kingston_official_front.jpg`（正视）、`kingston_official_perspective.jpg`（透视）、`kingston_official_back_side.jpg`（背面）、`kingston_official_top_side_profile.jpg`（顶视/侧立面）、`kingston_official_perspective_alt_highres.jpg`（高清 3/4 透视）。
  - **用户本轮补充的 2 张金士顿官方高清图**：`FURY_Beast_Black_DDR4_1-zm-lg.jpg`（2048×2048 正视，用于 v5 精确像素标定：左鳍块 5 斜透槽、KINGSTON/斜纹 FURY/BEAST/DDR4 凸框位置、阶梯下沿 h≈3.05/4.50 mm、圆弧插入边与平齐金手指内端）、`FURY_Beast_Black_DDR4_1_angle-zm-lg.jpg`（斜侧透视，验证顶部鳍槽与 U 型封闭顶桥结构）。
  - **v5 精修建模脚本**：`scripts/fix_parts/memory_fury/refine_fury_v5.py`（生成独立单条 `Kingston_FURY_Beast_DDR4.FCStd` 与双条套装 `Memory_DDR4_Kit.FCStd`，自检报告 `references/normal_assembly/fix_memory_fury_v5_report.json`）。
- **参数文档**：
  - `SOURCES.md`：调研整理的 MO-309 / FURY Beast 完整尺寸、公差、编号关系与来源 URL。
  - `PINMAP_AND_SEATING_CONTRACT.md`：本项目主板防呆键位置与本机双槽插装坐标契约（两根内存、槽触点、防呆键对齐的最终统一数值依据）。
  - `fury_beast_heatsink_measured_params.json`：马甲各标志精确包围盒、斜槽与装饰棱线的毫米坐标表（含从 Kingston PDF 矢量图直接提取的棱线端点）。
  - 另参考独立单条模型文件：`cad/components/Kingston_FURY_Beast_DDR4.FCStd`（由本次建模生成，非下载资料）。

## 2. CPU：AMD Ryzen 7 5800X（AM4）
目录：`references/cpu_5800x/`
- **正面 IHS 高清微距实拍**：`ihs_front_1.jpg`、`ihs_front_2.jpg`、`tpu_5800x_cpu-front.jpg`（5800X 正面丝印：`AMD Ryzen 7 5800X`、`AMD` 箭头标、`RYZEN`、DataMatrix 码、`100-000000063` 等 7 行文字与边角小三角的直接依据）。
- **背面针脚阵列高清实拍**：`back_pins_1.jpg`（1973×1440 微距）、`back_pins_2.jpg`（背面正视，右下角金三角、中央去针矩形、四角去针区）；`side_profile_pins_1.jpg`（侧面看 PGA 金针高度实拍）。
- **斜角与装机实拍**：`angle_pkg_1.jpg`、`angle_in_socket_1.jpg`、`amd_official_5800x_product.jpg`。
- **Foxconn AM4 插座官方机械图纸**：`foxconn_fit_am4_socket_PZ1331A_drawing.pdf` 及 `foxconn_fit_am4_drawing_p1.png` / `p2.png`（PZ1331A，针阵 38.00 mm、节距 1.00、1331X、Pin A01 方向角、PCB 焊盘 Ø0.50）。
- `geometry_verification.json`：调研几何核验数据（39 网格位 × 1.0 节距、1,331 针、基板四角 90° 无缺角、自由针伸出 ~1.95 mm、基板外表面无裸露 SMD 电容等）。
- `SOURCES.md`：丝印逐行文字与第 2b 节更正说明（含本机 `P004` 1,331 触孔精确对位插入参数）。
- 包装参考：`tpu_5800x_package1..3.jpg`、`kg_650px-2-1.jpg`、`kg_650px-3-1.jpg` 等。

## 3. 电源品字口：IEC 60320 C14 标准器具输入插座
目录：`references/iec_c14/`
- `is_iec_60320_1_2001_standard.pdf`：IEC 60320-1 标准完整 PDF（`https://law.resource.org/pub/in/bis/S05/is.iec.60320.1.2001.pdf`）。
- `iec60320_1_page64.png`（Standard Sheet C14 官方活页原图，书页 58）、`iec60320_1_page63.png`（C13 活页）、`iec60320_1_page93..95.png`（Figure 9F GO 量规、9G NOT-GO 量规等官方量规页）。
- 400 dpi 局部裁片：`c14_front_view_400dpi.png`（正视品字与 14±0.2 / 4 偏距标注）、`c14_section_view_400dpi.png`（剖面腔深 17、插脚伸出与缩进）、`c14_pin_details_400dpi.png`（截面 4±0.1 与插脚端部倒角）、`c14_chamfer_400dpi.png`（45° 倒角详图）、`_clean_c13_front.png`、`_clean_9f.png` 等。
- **Interpower 官方 C14 产品 CAD 图纸 PDF 与 PNG**：`interpower_83030100_drawing`（螺丝安装耳款，孔距 40 mm、法兰 49.64×23 mm）、`interpower_83030110_drawing`、`interpower_83030140_drawing`、`interpower_83030800_drawing`（卡扣式，开孔 27.5×20、外法兰 31×23）、`interpower_83030810_drawing`。
- `SOURCES.md`：官方标准尺寸汇总与本机后板窗配合映射坐标。

## 4. 机箱风扇：Noctua NF-A8 官方 STEP 与 15 mm 缩放版
目录：`references/noctua/`（以及 `cad/components/` 下派生模型）
- `NF-A8_Public-CAD.zip`：从 Noctua 官网 NF-A8 PWM Downloads 下载的官方 Public CAD 压缩包（官方直链 `https://cdn.noctua.at/media/f3e65726/NF-A8_Public-CAD.zip?download=true`，页面 `https://www.noctua.at/en/products/nf-a8-pwm/downloads`）。
- `Noctua_NF-A8_PWM_official.step`：压缩包内原样解压的 **Noctua 官方原始 STEP**。
- `NF-A8_Public-CAD_README.txt`：官方说明文件。
- `Noctua_NF-A8_scaled_15mm.step`：调研代理生成的轴向 `0.6` 缩放 15 mm 派生 STEP（仅缩 Z 厚度，XY 80×80 与 71.5 mm 孔距不变）。
- 装机组件实际使用的几何（叶轮封成闭合实心体、去掉超厚 NA-AVP 硅胶角垫与凸出贴纸、加 8 颗钢螺丝）见 `cad/components/verified_parts/Case_Fans_Noctua_8015.FCStd` 与另存的 `cad/components/Noctua_NF_A8_15mm_from_official.STEP`；构建与验证记录在 `scripts/fix_parts/noctua_fans/` 和 `references/normal_assembly/fix_noctua_fans_report.json`。
- `SOURCES.md`、`noctua_step_report.json`：官方 STEP 来源、原始壳体/附件问题分析、缩放验证数据。

## 5. PCIe 延长线：GIGA-MEGA 京兆 PCIe 4.0 双反向（ITX 机箱专用）
目录：`references/pcie_riser/`
- **`user_gigamega_pcie4_dual_reverse_ref.jpg`（用户提供的核心参考图，原图未改动）**：京兆双反向 PCIe 4.0 延长线商品尺寸图（`10.8cm（孔距）` = 108 mm 固定耳孔距、`LOTES` 插槽、3 股细棱扁排、白色认证喷码、顶部金手指公头与拉片）。
- 多角度商品/买家实拍高清图（从京东/亚马逊/什么值得买等公开页面下载并筛过去重）：
  - `_amzaplus_com_dm_*.jpg`、`_amzgal_*.jpg` 等：商品详情与画廊多角度图；
  - `_smzdm_hi_*.jpg`、`_smzdm_buyer_*.jpg`：晒单实拍；
  - `_jdsku_*_lg.jpg`：京东 SKU 高清主图；
  - `_lotes_*.png`、` _lotes_*.jpg`：LOTES（嘉泽）官网 PCIe x16 插槽产品图与结构图。
- `SOURCES.md`：参考图特征拆解与 PCIe x16 标准尺寸（164 pin = 82×2、1.0 mm 节距、槽长等）。

## 6. 主板 VRM 供电散热装甲官方参考图
目录：`references/board/`
- `x570i_aorus_vrm_top_official.png`：X570 I AORUS 官方正俯视图（标定主斜面平面轮廓、4 条平行斜向长装饰凹槽、下部细密斜纹区与 AORUS 字标 `X[32.4,55.4] × Y[165.7,173.3]`）。
- `x570i_aorus_vrm_perspective_1.png`、`x570i_aorus_vrm_perspective_2.png`：官方透视图（多折面斜面与内侧斜肩结构；通过已知电感顶面 Z=37.1、AM4 螺丝顶面 Z=35.55 与 DIMM 金属护边 Z=30.85 联合标定相机后反推主斜面高度：内脊 `Y≈164` 处 `Z≈17.1`、外侧 `Y≈191` 处 `Z≈8.7`，相对水平面下倾约 17°）。
- 精修建模脚本：`scripts/fix_parts/vrm_armor/refine_vrm_armor.py`（生成 `cad/components/verified_parts/VRM_Heatsink_Armor.FCStd`，自检与邻件避位报告 `references/normal_assembly/fix_vrm_armor_report.json`）。

## 7. 组装与验证记录（非下载资料）
- 总装文件：`cad/final/ITX200_MASTER_ASSEMBLY.FCStd`（27 个 `App::Link` 相对路径链接到 `cad/components/verified_parts/`）。
- 本轮各专项建模与验证报告：`references/normal_assembly/fix_*_report.json`；整机全量精确干涉审计：`references/normal_assembly/cross_component_overlap_audit.json`；全新重开验收：`references/normal_assembly/final_gui_reopen_check.json`。

## 8. PET-CF 机箱分件材料与热熔螺母连接资料
- **官方物性表**：`references/materials/Bambu_PET_CF_TDS_V3.0.pdf`（Bambu Lab PET-CF Technical Data Sheet V3.0：XY/Z 拉伸强度 74/35 MPa、弹性模量 4730/2160 MPa、断裂伸长率 4.5%/2.4%、缺口冲击 8.6 / 层间 4.5 kJ/m²；喷嘴 260–290 °C、热床 80–100 °C、腔温 45–60 °C、烘干 80 °C 8–12 h）。官方使用指南另载最大悬垂约 70°、桥接约 30 mm。
- **热熔螺母选型**：Ruthex / CNC Kitchen 标准 **M3×5.7（OD 4.6 mm，深 5.7 mm）**，预置直孔 Ø4.0–4.2 mm（本 CAD 直接打印孔径取 Ø4.20、孔深 6.30 mm）；注意 VORON `M3x5x4` 外径为 5.0 mm 不通用。沉头螺钉按 **ISO 10642 M3**（头径 Ø6.72、90°，沉孔外口 Ø6.90、过孔 Ø3.50）。
- **分件设计与验收文件**：
  - 建模脚本：`scripts/fix_parts/case_split/build_split_case.py`；报告：`references/normal_assembly/fix_case_split_report.json`。
  - 打印与装配说明：`docs/PETCF_CASE_SPLIT_GUIDE.md`；热熔螺母孔径试块：`cad/components/Case_Insert_Test_Coupon.FCStd`。
  - 干净机箱特写：`previews/normal_assembly/closeups/case_petcf_*.png`（外观 hero、后左风扇位、顶蜂窝、分件爆炸、内部隐藏连接、前置 USB 安装与半剖啮合共 7 张）。
