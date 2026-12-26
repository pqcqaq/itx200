# Noctua NF-A8 PWM 官方 STEP 与 15 mm 轴向缩放派生模型 — 来源与验证记录

本目录文件全部位于允许写入目录 `references/noctua/` 内。全程未连接 FreeCAD GUI（未使用 127.0.0.1:9875 XML-RPC），所有几何导入、检查、缩放与重导入验证均由无头程序 **`D:/Software/FreeCAD 26.3/bin/freecadcmd.exe`**（FreeCAD **26.3.0**）完成；验证脚本结尾显式调用 `os._exit(0)`，异常时把错误写入 JSON 后 `os._exit(1)`。

---

## 1. 官方 STEP 来源 URL 与下载文件

- Noctua 官方 3D CAD 模型说明页：https://noctua.at/en/3d-cad-models （即 https://www.noctua.at/en/3d-cad-models ）
  - 官方说明要点：public 3D CAD 模型**准确表达安装尺寸（mounting dimensions）和整体外部尺寸（overall external dimensions）**；为保护知识产权，**扇叶叶轮几何（fan impeller geometries）和部分内部框体结构经过修改/简化**，不建议用于性能仿真或制造。
- NF-A8 PWM 官方产品页 / 下载页：
  - 规格页：https://www.noctua.at/en/products/nf-a8-pwm/specifications
  - 下载页（Downloads 标签 → `3D CAD` 栏目下的 **`STEP`** 链接）：**https://www.noctua.at/en/products/nf-a8-pwm/downloads**
- **官方 STEP 压缩包直链（从上述官方下载页 DOM 中 `STEP` 锚点提取）**：
  **`https://cdn.noctua.at/media/f3e65726/NF-A8_Public-CAD.zip?download=true`**
  （不带查询参数等价：`https://cdn.noctua.at/media/f3e65726/NF-A8_Public-CAD.zip`）

下载方式说明：Noctua 网页 HTML 对裸 `curl` 有 Vercel Security Checkpoint（返回 429 HTML 检查页），因此先用 Playwright 浏览器正常加载官方 `nf-a8-pwm/downloads` 页面读取 `STEP` 按钮的真实 `href`（即上面的 `cdn.noctua.at` 直链），再用 **`curl.exe --ssl-no-revoke -L -A "Mozilla/5.0 ..."`** 直接从 Noctua 官方 CDN `cdn.noctua.at` 下载 ZIP（`cdn.noctua.at` 为 Google Cloud Storage 后端，无 Vercel 拦截，返回 HTTP 200）。Windows 本机离线吊销检查失败需加 `--ssl-no-revoke`。

### 文件完整性校验（SHA-256）

| 文件 | 大小（字节） | 说明 | SHA-256 |
|---|---:|---|---|
| `NF-A8_Public-CAD.zip` | 518,595 | 官方下载原始 zip 包（未改动） | `dfc61a9109ce511946b40db3d37d1196499c17ed6246d39aa5072166da5984e6` |
| `Noctua_NF-A8_PWM_official.step` | 3,006,013 | 从上述 zip 原样解压的官方原始 STEP（zip 内名 `NF-A8_Public-CAD.stp`，Solid Edge / ST-Developer AP214） | `b6dbbc33922844d38642564fdabcf52d54a8769e69123471472242e18bb0e0ef` |
| `NF-A8_Public-CAD_README.txt` | 1,950 | zip 内官方 `README.txt`（Noctua 模型使用说明与免责声明） | `b303b2622b3ab8e56f804dd67d2984470e61355532d318e6acf913acce367793` |
| `Noctua_NF-A8_scaled_15mm.step` | 3,290,334 | 派生的轴向缩放 15 mm 风扇 STEP（保留独立命名对象） | `296e19b71df3cc66db72e94c6751febf965b463b0f22aa14595223eeedfa94a6` |

其他文件：
- `noctua_step_report.json` — 官方导入对象逐项检查报告 + `scaled_15mm` 缩放与重导入验证报告（含上述 SHA-256）。
- `verify_and_scale_noctua.py` — 可复现的无头检查、缩放、导出、重导入验证脚本（用 `freecadcmd.exe` 运行；若运行会重新生成上述 `Noctua_NF-A8_scaled_15mm.step` 与 `noctua_step_report.json`）。

---

## 2. 官方原始 STEP 无头检查结论（任务 C.3）

### 2.1 导入对象结构（`Import.insert` 与 `Part.read` 双重核对）

`Import.insert` 到 FreeCAD 文档后共有：
- **2 个装配容器 `App::Part`**：根装配 `NF-A8_Public-CAD` 与叶轮子装配容器 `NF-A8_impeller-public002`。
- **12 个几何叶对象（`Part::Feature`）**：其中 **11 个 Solid 对象（总 Solids = 11）**，**1 个开放式 Shell 对象（`Solids = 0, Shells = 1`）**。各对象顶层 `Shells` 计数相加为 12，`Part.read` 读得 `Compound`（`Solids = 11, Shells = 12`，`isValid() = True`）。
- **16 个构造基准辅助对象**（`App::Origin`、X/Y/Z `App::Line` 轴、`App::Plane` 基准面、`App::Point` 原点）：它们名义 BoundBox 为无穷大（±1e100），已在报告中单独计数并从几何包围盒计算中排除。
- 所有导入几何对象的 `Placement` 与父装配全局 `Placement` 均为单位阵（位置 (0,0,0)、零旋转），故局部 `Shape` 包围盒与世界坐标包围盒一致（已用 `obj.getGlobalPlacement()` 处理并核实）。

每个对象的 `Name / Label / TypeId / ShapeType / isSolid / Solids / Shells / isValid() / Volume / 世界 BoundBox（loose、optimal、tessellated、vertex 四种）` 均在 `noctua_step_report.json` 的 `all_objects` 与 `imported_objects` 字段中完整列出。

12 个 `Part::Feature` 几何对象清单：

| Label | ShapeType | Solids / Shells | `isValid()` | 角色与轴向 Z 范围（三角网格实测） |
|---|---|---|---|---|
| `NF-A8_frame-public-2` | Solid | 1 / 1 | True | **风扇外框+内部定子结构单实体**（Volume ≈ 26817.3 mm³） |
| `NF-A8_impeller-public` | Solid | 1 / 1 | True | **叶轮的一部分**：小轮毂圆盘实体（Ø约 29.9 mm、厚 1.1 mm），Z ≈ **-15.1 ~ -14.0 mm** |
| `NF-A8_impeller-public001` | **Shell** | **0 / 1** | True | **叶轮叶片开放曲面壳体（0 Solid）**，XY 范围约 ±37 mm，顶点 Z ≈ **-16.0 ~ +1.4 mm**（松散 BoundBox 顶到 +2.65） |
| `NA-AVP5`、`NA-AVP001`、`NA-AVP002`、`NA-AVP003` | Solid | 各 1 / 1 | True | **减振硅胶垫/防振钉附件**（每角一件），Z = **-20.0 ~ -7.0 mm**（长 13 mm） |
| `NA-AVP004`、`NA-AVP005`、`NA-AVP006`、`NA-AVP007` | Solid | 各 1 / 1 | True | **减振硅胶垫/防振钉附件**（另一端每角一件），Z = **-6.0 ~ +7.0 mm**（长 13 mm） |
| `Fan-Label-D29mm-Regular` | Solid | 1 / 1 | True | **轮毂贴纸圆片**（Ø29 mm、厚 0.5 mm），Z = **5.9 ~ 6.4 mm** |

### 2.2 风扇外框尺寸、轴向方向与“为什么直接看 BoundBox 像有 bug”

- **轴向方向 = Z 轴**（风扇厚度/旋转轴沿 Z；风扇平面为 X–Y 平面）。
- **外框本体名义尺寸 = `80.0 × 80.0 × 25.0 mm`**：
  - 侧面主平面精确位于 **`X = -40.0 mm` 和 `+40.0 mm`**、**`Y = -40.0 mm` 和 `+40.0 mm`**（平面方程验证，面积 >20 mm² 的侧平面均在 ±40.0）→ 外框平面尺寸 **80 × 80 mm**。
  - 主底平面在 **`Z = -19.0 mm`**，主顶平面在 **`Z = +6.0 mm`**（顶面 `Z=6.0` 处平面面积约 1001.8 mm²，另有 `Z=5.9` 台阶平面）→ 本体轴向厚度 **`6.0 - (-19.0) = 25.0 mm`**。
  - 表面三角网格离散点（tolerance 0.02 mm，24 万余采样点）实测框体范围：**`Z = -19.0 ~ +6.0`（ZLength 精确 25.0 mm）**，`Y = -40.0 ~ +40.0`，X 主壁在 ±40.0（**+X 侧有一个极小的局部凸点顶点达 `X = 40.1 mm`**，面积仅约 0.2–17 mm² 的小特征，建模装机按标准 80 mm 宽框即可）。
- **为什么朴素 `Shape.BoundBox` 看起来不对**：
  1. OCCT 默认 `Shape.BoundBox` 对 BSpline 曲面使用控制多边形外扩包围盒，导致框体松散包围盒报成 **`±44.128 mm`（约 88.26 × 88.26 mm）**；用 `tessellate` 点集或 `optimalBoundingBox` 加平面位置才看得到真实的 80×80。报告中同时记录了 loose / optimal / tessellated / vertex 四种边界供对照。
  2. **官方 STEP 自带了 8 个 `NA-AVP` 硅胶防振垫附件**，它们伸出风扇本体两端之外（到 `Z = -20.0` 与 `Z = +7.0`），使**整个原始装配的真实总 Z 跨度变成 `27.0 mm`**（三角网格实测含全部 Solid 总包络：X = -40.5~+40.5（81.0 mm，因垫角外缘）、Y = -40.5~+40.5（81.0 mm）、Z = -20.0~+7.0（27.0 mm）），轮毂贴纸还凸到 `Z = 6.4`。这就是直接拿原模型当“80×25 风扇”会量出 27 mm 厚、且四角多出一堆东西的原因。

### 2.3 扇叶叶轮是否独立、是否与框分离

- **叶轮与框体是分开的对象**，没有合并进框体实体；框体风道内圆筒半径约 `41.6 mm`（直径约 83.2 mm），叶片 XY 外缘约 `±37.2 mm`，叶轮与框体之间有径向间隙，框与叶轮轮毂 Solid 的布尔交集体积 `common().Volume = 0.0 mm³`。
- **但叶轮不是一个封闭实体 Solid**：公开版模型把叶轮拆成了一个 1.1 mm 厚的小轮毂圆盘 `Solid`（`NF-A8_impeller-public`）+ **开放叶片 `Shell`**（`NF-A8_impeller-public001`，`Solids = 0`）。`Shell.isValid()` 为 True，可作为曲面模型保留并缩放/导出（`transformGeometry` 对 Shell 缩放后仍返回合法 Shell）。如果后续需要封闭实体叶轮，需自行加厚/缝补或用视觉实体替代——这是官方 public CAD 本身的建模形式，不是本次缩放造成的。

### 2.4 四个安装孔精确中心坐标、孔距与孔径

- **安装孔中心（X, Y，单位 mm）**：**`(-35.75, -35.75)`、`(-35.75, +35.75)`、`(+35.75, -35.75)`、`(+35.75, +35.75)`**（相对风扇中心 (0,0) 对称，框中心即原点）。
- **孔距：X 方向 `71.5 mm`、Y 方向 `71.5 mm`**（精确 **71.5 × 71.5 mm**）。
- **安装孔孔径**：`Ø4.3 mm`（圆柱面半径 `r = 2.15 mm`，M4 螺钉标准间隙孔）。
- **重要结构细节（避免截面测不到孔而误判）**：`r = 2.15 mm` 的圆柱孔段位于**两端安装法兰内**，底法兰孔圆柱段为 **`Z = -19.0 ~ -14.0 mm`**（厚 5 mm），顶法兰孔段靠近顶部（至 `Z = +6.0`，例如 Z=3.5/4.75 截面可见），中段为配合 NA-AVP 防振垫的宽大凹腔——所以在风扇正中 `Z = -6.5` 做水平截面只会切到外框环而切不到 Ø4.3 孔。在原模型 `Z = -17.75` 与 `Z = +4.75` 截面验证均精确找到 **4 个孔，中心在 (±35.75, ±35.75)（偏差 <0.001 mm），间距 71.5 mm**。

### 2.5 是否有减振垫 / 附件 / 螺丝等多余对象

- **有 8 个减振硅胶附件**：`NA-AVP` 系列（Noctua 防振垫/防振钉零件命名）共 **8 个独立 Solid**，无独立螺丝实体（螺钉孔是框体上的圆孔）。
- **有 1 个贴纸实体**：`Fan-Label-D29mm-Regular`（Ø29 × 0.5 mm 轮毂标贴圆片，略凸出主顶面 0.4 mm）。

---

## 3. 厚度缩放到 15 mm 的派生 STEP（任务 C.4）

### 3.1 保留对象与缩放变换

- **缩放系数**：仅缩放轴向 Z，**`Sz = 15.0 / 25.0 = 0.6`**；平面方向 **`Sx = 1.0, Sy = 1.0`（绝对不缩放）**。
- **缩放矩阵（`App.Matrix`）与公式**：
  - `A11 = 1.0, A22 = 1.0, A33 = 0.6`，Z 平移项 `A34 = +11.4 mm`，其余标准单位值。
  - 映射公式：**`z_new = 0.6 * z_old + 11.4`**。
  - 作用效果：原机身底面 `Z = -19.0` → `Z = 0.0`；原机身主顶面 `Z = +6.0` → `Z = 15.0`。即将原 `[Z=-19, +6]` 的 25 mm 机身精确映射为 **`[0, 15]` 的 15 mm 机身**。
- **实现函数**：对每个保留对象的 world Shape 调用 **`Part.Shape.transformGeometry(M)`**（非均匀缩放，曲面转为 BSpline 但保持实体/壳体拓扑与相对位置）。
- **保留并一起缩放的对象（3 个，保证框体与叶轮对齐）**：
  1. `NF-A8_frame-public-2`（框体 Solid）
  2. `NF-A8_impeller-public`（轮毂圆盘 Solid）
  3. `NF-A8_impeller-public001`（叶片开放 Shell）
- **排除的附件对象及原因**：8 个 `NA-AVP` 减振硅胶垫（Z 伸到 -20 和 +7，若原样缩放会使装配总 Z 跨度变成 `27 × 0.6 = 16.2 mm` 而非 15 mm）和 `Fan-Label` 贴纸（Z 顶到 6.4，缩放后顶到 `15.24 mm`）。这些属于额外安装附件/贴纸，不属于 80×25 风扇机身本体。剔除它们并把框体和全部叶轮部件用**同一个矩阵**缩放后，各部件相对轴向位置保持线性一致；单轴线性缩放不会在原本无干涉的部件之间产生新干涉。缩放后的三个对象以 `Import.export` 按独立命名 `Part::Feature` 导出到 **`references/noctua/Noctua_NF-A8_scaled_15mm.step`**。

### 3.2 缩放验证结果（含对导出文件重新导入 `Import.insert` 与 `Part.read` 双重验证）

所有结果同时写入 `noctua_step_report.json` 的 **`scaled_15mm`** 字段（含 `per_object_verification_in_memory`、`reimported_from_exported_step` 与 `verification` 子字段）：

| 验证项目 | 缩放前 | 缩放后（重新导入 `Noctua_NF-A8_scaled_15mm.step` 实测） | 是否通过 |
|---|---|---|---|
| 每个保留对象 `Shape.isValid()` | 全部 True | **全部 True**（`every_shape_isValid = True`） | 通过 |
| `Solids` 数逐件一致 | 框体 1、轮毂盘 1、叶片 Shell 0 | **框体 1、轮毂盘 1、叶片 Shell 0**（`solids_counts_match_per_object = True`，总 Solids **2 → 2**） | 通过 |
| `Shells` 数 / `Part.read` | 保留对象总 Shells 3 | 重导入总 Shells **3**；`Part.read` 得 Compound `isValid() = True`、`Solids = 2`、`Shells = 3`，所有 Solid/Shell `isValid()` 全 True | 通过 |
| 轴向总厚度 | 机身精确 25.0 mm（Z -19~+6） | **精确 15.0 mm**：三角网格包围盒 ZMin ≈ 0.0、ZMax = 15.0，**`ZLength = 15.0`**；顶点包围盒 `ZLength = 15.0`（`thickness_exactly_15mm = True`） | 通过 |
| 外框平面 X/Y 尺寸 | 80.0 × 80.0 mm（侧壁 ±40，小凸点 X=40.1） | **完全不变**（缩放前后框体三角网格 XMin/XMax/YMin/YMax 逐项差 <0.001 mm；`frame_x_y_size_unchanged = True`，Y 向三角网格长 80.0 mm） | 通过 |
| 安装孔位置与孔距 | 中心 (±35.75, ±35.75)，孔距 71.5 × 71.5，孔径 Ø4.3 | 在重导入框体的上下法兰孔段截面（`Z = 0.75 mm` 与 `Z = 14.25 mm`）均切到 **4 个安装孔**，中心仍在 **`(±35.75, ±35.75)`**（最大坐标差 ~0.0009 mm），**孔距 `spacing_x_mm = 71.5`、`spacing_y_mm = 71.5`**（`mounting_hole_spacing_still_71_5 = True`），孔径截面实测 `4.298 mm`（≈4.30 mm，**孔径不变**） | 通过 |
| 框体与叶轮对齐 / 干涉 | 原保留 Solid 间 `common` 体积 = 0.0 mm³ | 缩放后重导入 Solid 间 `common().Volume` 仍为 **`0.0 mm³`**（无相互穿插；叶轮盘缩放后 Z 范围约 2.34–3.0 mm，叶片 Shell 缩放后 Z 约 1.8–12.24 mm，均位于 0–15 mm 机身内且不与框体相交） | 通过 |

### 3.3 建模使用注意事项（交接给主代理）
1. 若把 `Noctua_NF-A8_scaled_15mm.step` 导入 FreeCAD GUI，查看 `Shape.BoundBox` 可能仍看到轻微 BSpline 控制点外扩（松散包围盒 Z 上限略高于 15），请用 **`optimalBoundingBox`、截面、顶点范围或实测网格**核对——真实几何厚度精确为 15.0 mm。
2. 非均匀缩放后，原本解析圆柱面的安装孔面在 STEP 中转为 BSpline 曲面，**但空间几何不变**：孔轴仍平行于厚度方向，孔中心仍是 (±35.75, ±35.75)，孔径仍是 ~4.3 mm（在 XY 平面内未被缩放），孔深变为缩放后的对应厚度段。因此**可直接穿过 71.5 mm 孔距拧标准风扇螺钉**。
3. 叶片部分在原官方 STEP 中即为开放 Shell（0 Solid），本派生文件保留官方公开模型的这一拓扑形式并同样做了 0.6 轴向缩放（叶片 Z 厚度随之压薄为 0.6 倍）。若装配里只需要外观，保持 Shell 即可；若后续布尔操作要求封闭 Solid，请先对叶片 Shell 单独做加厚/缝补（不要再用非均匀矩阵改 XY）。
4. 本派生模型是按用户要求对官方 NF-A8（25 mm）做的**单轴线性缩放 80×15 外观/安装派生版**，不是 Noctua 官方 15 mm 产品（Noctua 也没有 80×15 的 NF-A8 SKU），且公开 CAD 的叶轮/内部结构本身已被官方简化。安装孔距 71.5 mm、外框 80×80 mm 与机箱完全兼容。
