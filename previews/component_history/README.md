# 配件与总装多角度历史截图归档

由 FreeCAD GUI 按当前磁盘上已保存的模型渲染（白底、Flat Lines 线框着色、隐藏 Origin 基准面）。

- 生成脚本：`scripts/fix_parts/render_component_history.py`
- 元数据索引：`previews/component_history/index.json`（含各配件体积、实体数、局部包围盒与视图文件名）
- 主总装整机视图：`00_MASTER_ASSEMBLY/`（15 张）
- 每个配件目录：`<ComponentKey>/`（每个 7 个视角）

## 视角说明（配件局部坐标系）

- `iso_zpos.png` / `iso_zneg.png`：沿局部 +Z / -Z 斜向 3/4 视角（分别从两侧看立体外观；薄板与局部 +Z 朝下的主板可互补看正反面）。
- `face_zpos.png` / `face_zneg.png`：正对局部 +Z / -Z 法向正交视图（侧板与主板的两面正投影）。
- `side_front.png` / `side_back.png` / `side_right.png`：沿局部 Y、X 方向的侧视/棱边视图（查看板厚、凸台、接口高度）。

## 主总装视图（`00_MASTER_ASSEMBLY/`）

| 文件 | 内容 |
|---|---|
| `iso_front_right.png` | 整机前右上方等轴测 |
| `iso_front_left.png` | 整机前左上方等轴测 |
| `iso_rear_left_io.png` | 整机后左上方（主板 I/O 区）等轴测 |
| `iso_rear_right_psu.png` | 整机后右上方（显卡/电源区）等轴测 |
| `front.png` | 正前面（前面板蜂窝窗、双 USB、电源键） |
| `rear.png` | 正后面（后置 I/O、显卡挡板、电源排风窗） |
| `left_fan_panel.png` | 左侧板正视（120 风扇方孔版） |
| `right_hex_panel.png` | 右侧板正视（斜边蜂窝散热阵） |
| `top_dual_fan.png` | 顶板俯视（双 8015 猫扇位） |
| `bottom_grille.png` | 底板仰视（蜂窝格栅） |
| `interior_iso_no_panels.png` | 去六块外表面板内部等轴测（保留隔板与五金） |
| `interior_iso_open_core.png` | 去外壳与隔板纯硬件核心内部等轴测 |
| `compare_left_allhex_installed.png` | 替换为左侧板全蜂窝对比件的装机效果 |
| `compare_right_allhex_installed.png` | 替换为右侧板全蜂窝对比件的装机效果 |
| `rear_io_closeup.png` | 后置 I/O 外表面特写（原齐平 3 凸块已改为内缩台阶卡爪） |

## 配件清单（30 个 `verified_parts` 文件，每个 7 张视图）

| 组件 Key | 中文标签 | 主总装默认状态 | 局部包围盒 (mm) |
|---|---|---|---|
| [`Board_Backplate_Armor`](./Board_Backplate_Armor/) | 主板背板与背面护板装甲 | 链接 · 默认可见 | (27.5,24.7,45.0)~(189.9,193.1,48.7) |
| [`CPU_Cooler_IS53XT`](./CPU_Cooler_IS53XT/) | ID-COOLING IS-53-XT BLACK CPU 散热器（冷头贴 IHS） | 链接 · 默认可见 | (-46.0,-47.0,0.0)~(47.0,47.0,53.0) |
| [`CPU_Ryzen5800X`](./CPU_Ryzen5800X/) | AMD Ryzen 7 5800X 处理器 | 链接 · 默认可见 | (-20.0,-20.0,-2.3)~(20.0,20.0,2.1) |
| [`Case_Fans_Noctua_8015`](./Case_Fans_Noctua_8015/) | 机箱双 80×15 猫扇风扇（Noctua 官方 NF-A8 STEP 轴向缩放 15mm） | 链接 · 默认可见 | (3.0,19.5,15.0)~(18.0,180.5,95.0) |
| [`Case_Fasteners_Inserts`](./Case_Fasteners_Inserts/) | 机箱 M3×5.7 黄铜热熔螺母组（装配位置参考） | 链接 · 默认可见 | (5.7,4.7,3.2)~(194.3,193.5,97.2) |
| [`Case_Fasteners_Screws`](./Case_Fasteners_Screws/) | 机箱 M3 ISO 10642 90° 沉头螺丝组（装配位置参考） | 链接 · 默认可见 | (4.4,3.5,0.1)~(195.6,194.8,99.9) |
| [`Case_Frame`](./Case_Frame/) | 机箱一体框架 200×200×100 | 未链接（旧一体骨架存档） | (0.0,-0.0,0.0)~(200.0,205.5,100.0) |
| [`Case_Midplate_Front`](./Case_Midplate_Front/) | 机箱前部中间隔板 | 链接 · 默认可见 | (3.2,-72.5,0.0)~(196.8,-3.2,5.0) |
| [`Case_Midplate_Rear`](./Case_Midplate_Rear/) | 机箱后部中间隔板 | 链接 · 默认可见 | (3.2,-195.1,-0.0)~(196.8,-156.0,5.0) |
| [`Case_Panel_Bottom`](./Case_Panel_Bottom/) | 机箱底板（蜂窝散热格栅 / 斜向装饰槽） | 链接 · 默认可见 | (-197.0,3.1,0.0)~(-3.0,97.3,19.5) |
| [`Case_Panel_Front`](./Case_Panel_Front/) | 机箱前面板（大圆角蜂窝窗 / 前置 USB / 电源按键） | 链接 · 默认可见 | (3.0,-97.3,-0.0)~(197.0,-3.1,16.5) |
| [`Case_Panel_Left`](./Case_Panel_Left/) | 机箱左侧板（121×121 风扇方孔 / 扩大蜂窝进风孔） | 链接 · 默认可见 | (0.0,0.0,0.0)~(200.0,200.0,3.0) |
| [`Case_Panel_Left_AllHex`](./Case_Panel_Left_AllHex/) | 机箱左侧板（全蜂窝对比版 / 无120方孔） | 链接 · 默认隐藏 | (0.0,0.0,0.0)~(200.0,200.0,3.0) |
| [`Case_Panel_Rear`](./Case_Panel_Rear/) | 机箱后面板（主板 I/O / 显卡挡板 / PSU 排风与 IEC 窗 / R10 斜接角） | 链接 · 默认可见 | (-197.0,-97.3,-0.0)~(-3.0,-3.1,19.0) |
| [`Case_Panel_Right`](./Case_Panel_Right/) | 机箱右侧板（斜边蜂窝散热阵 / 平行斜纹槽 / 内缩凹槽圈） | 链接 · 默认可见 | (-0.0,-200.0,-0.0)~(200.0,0.0,2.5) |
| [`Case_Panel_Right_AllHex`](./Case_Panel_Right_AllHex/) | 机箱右侧板（全蜂窝对比版 / 密蜂窝） | 链接 · 默认隐藏 | (-0.0,-200.0,-0.0)~(200.0,0.0,2.5) |
| [`Case_Panel_Top`](./Case_Panel_Top/) | 机箱顶板（双 8015 风扇位 / 双圆环装饰槽） | 链接 · 默认可见 | (3.0,3.1,-0.0)~(197.0,97.3,16.5) |
| [`Chipset_PCH_Cooling`](./Chipset_PCH_Cooling/) | X570 芯片组散热底座/装甲/风扇 | 链接 · 默认可见 | (137.7,62.3,21.4)~(175.7,153.9,41.3) |
| [`Front_Panel_Leads`](./Front_Panel_Leads/) | 前置 USB / F_PANEL 插头与面板连接线 | 链接 · 默认可见 | (138.9,17.3,3.8)~(189.5,46.4,41.0) |
| [`Front_USB_Fasteners`](./Front_USB_Fasteners/) | 前置 USB 耳板热熔螺母与紧固螺钉 | 链接 · 默认可见 | (168.5,4.9,7.5)~(185.0,18.0,34.5) |
| [`Front_USB_Ports`](./Front_USB_Ports/) | 前置双 USB-A 接口（法兰避让安装柱） | 链接 · 默认可见 | (165.2,0.4,6.7)~(187.8,31.6,35.3) |
| [`GPU_Gigabyte_4060LP`](./GPU_Gigabyte_4060LP/) | 技嘉 RTX 4060 LP 半高三风扇显卡（含金手指） | 链接 · 默认可见 | (42.0,13.0,56.7)~(111.0,199.6,97.3) |
| [`Mainboard_X570`](./Mainboard_X570/) | 主板 X570 I AORUS PRO WIFI（含板载后置接口） | 链接 · 默认可见 | (0.0,-0.4,-29.8)~(170.0,183.4,6.6) |
| [`Memory_DDR4_Kit`](./Memory_DDR4_Kit/) | Kingston FURY Beast DDR4 Kit (2x seated v5) | 链接 · 默认可见 | (28.3,40.7,4.5)~(161.7,56.5,38.5) |
| [`PCIe_Riser_Assembly`](./PCIe_Riser_Assembly/) | PCIe 4.0 双反向显卡延长线（GIGA-MEGA 风格 LOTES 母座+三股圆线排+公头） | 链接 · 默认可见 | (180.2,57.7,23.2)~(194.8,177.5,63.9) |
| [`PSU_FLEX_500W`](./PSU_FLEX_500W/) | FLEX-ATX 500W 电源本体（后窗风扇/IEC 对位） | 链接 · 默认可见 | (112.0,45.0,56.5)~(194.0,202.1,97.3) |
| [`PSU_Power_Cables`](./PSU_Power_Cables/) | 电源直流供电线束（ATX24 / EPS8 / 显卡供电，无碰撞走线） | 链接 · 默认隐藏 | (34.0,5.0,4.7)~(166.6,188.8,81.6) |
| [`Power_Button_Switch`](./Power_Button_Switch/) | 前置 Ø12 电源按键开关（穿前板圆孔） | 链接 · 默认可见 | (149.1,-1.0,12.9)~(163.0,19.6,29.1) |
| [`RearIO_Shield_Ports`](./RearIO_Shield_Ports/) | GIGABYTE X570 I AORUS PRO WIFI integrated rear I/O cover | 链接 · 默认可见 | (19.0,194.4,6.3)~(175.5,200.1,53.6) |
| [`VRM_Heatsink_Armor`](./VRM_Heatsink_Armor/) | X570 I AORUS 供电散热装甲（多折面斜面 + 装饰斜槽 + AORUS） | 链接 · 默认可见 | (28.5,155.8,8.7)~(170.0,198.0,38.0) |
