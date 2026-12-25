# ITX200 AORUS Astra 最终装配校验

工程文件

- `ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd`
- 基础来源 `ITX200_Fit_AORUS_ASTRA_Refined.FCStd`
- 独立组件副本 `ITX200_Fit_AORUS_GPU_REAL_ASTRA.FCStd`
- 独立组件副本 `ITX200_Fit_AORUS_PSU_Wiring_ASTRA.FCStd`
- 独立组件副本 `ITX200_Fit_AORUS_COOLER_REAL_ASTRA.FCStd`
- 独立 Mean Well 外壳副本 `cad/components/MeanWell_LOP200_24_ASTRA_Refined.FCStd`

统一装配中保留的真实组

- `GPURealAstra`
- `PSUWiringASTRA`
- `FLEX500W_Housing`
- `FLEX500W_Wiring`
- `CoolerRealKit`
- `AstraRyzen5800X`
- `PowerKey`
- `USBFront`
- `AstraRiserRefined`

隐藏的旧占位组

- `GpuDetail`, `AstraGpuRefined`
- `FlexDetail`, `AstraPsuRefined`, `Loom`, `Bundle`
- `CoolerMountKit`, `CoolerMountKitRefined`, `CpuKit`

校验结果

- 最终工程含 1,519 个非空 Shape
- `Shape.isValid()` 无效数量为 0
- 显卡包围盒 `X 43.10..110.00 / Y 13.80..198.50 / Z 56.45..99.25 mm`
- FLEX 线束检查 `FLEX500W_GeometryCheck = PASS`
- 供电拓扑为 PSU → ATX 24-pin、PSU → CPU EPS 8-pin、PSU → GPU PCIe 8-pin，前置电源键单独接到 F_PANEL
- 散热器风扇顶面 `Z = 93.30 mm`
- 机箱内部顶面约 `Z = 100.70 mm`
- 散热器顶部净空约 `7.40 mm`
- LOP-200-24 外壳包络 `101.60 × 50.80 × 25.40 mm`
- 统一可见实体总包围盒约 `X -2.400..200.000 / Y -1.000..205.500 / Z -0.180..100.000 mm`

预览图

- `previews/final_assembly_overview.png`
- `previews/final_gpu_closeup.png`
- `previews/final_psu_wiring_closeup.png`
- `previews/final_cooler_assembly.png`
- `previews/final_cooler_exploded.png`
- `previews/final_front_panel.png`

资料归档

- 显卡 `references/gpu/`
- FLEX 电源 `references/psu/`
- 92 mm 散热器 `references/cooler/`
- 主板 `references/board/`
- Mean Well LOP-200-24 `references/lop200/`
- PCIe 延长线 `references/riser/`
- 总清单 `references/MANIFEST.md`

所有来源 URL、尺寸表、图片引用说明、检索日志、验证记录、建模脚本、独立 FCStd 文件和最终预览均保存在工作区。厂商图片受网络代理限制时，资料文件保留 URL 和限制说明，不把 CAD 预览冒充厂商原图。
