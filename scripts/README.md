# FreeCAD 脚本与宏

查看整机可直接打开 [最终装配](../cad/final/ITX200_Fit_AORUS_REAL_ASTRA_FINAL.FCStd)。本目录保留各阶段的建模脚本，尚未包含从 R3 合并到 Astra 底稿、再组装最终文件的完整步骤。下表各行可独立使用，按所需输入选择即可。

## 运行

1. 使用带图形界面的 FreeCAD，需支持 `App::VarSet`。主板丝印引用 Windows 字体 `C:/Windows/Fonts/arialbd.ttf` 和 `arialbi.ttf`。
2. 从 [源工程](../cad/source/) 将所需的 `.FCStd` 复制到仓库里的 `build/input/`，保留文件名，在 FreeCAD 打开副本。输入名指文档内部的 `Name`，可用 `list(App.listDocuments())` 核对。先保存并关闭其他同名工程，以免脚本选错文档或自动关闭未保存的副本。
3. 在 FreeCAD 的 Python 控制台执行下面三行。把示例路径换成实际位置，按表替换脚本名。保留 `__file__` 供宏加载同目录依赖及定位输出。

```python
from pathlib import Path
p = Path(r"D:/projects/ITX200_AORUS_PROJECT/scripts/assemble_r3.FCMacro")
exec(compile(p.read_bytes(), str(p), "exec"), {"__file__": str(p), "__name__": "__main__"})
```

## 阶段与输入

表中输入、输出均省略 `.FCStd` 后缀。输出相对仓库根目录的 `build/`，带预览的脚本另写入 `build/previews/`。`build_colorful_5060ti_mini_w_oc.py` 为例外：它独立新建模型并输出到 `cad/components/`，预览与实物对比图写入 `previews/gpu_5060ti_mini_w_oc/`，不读写 `build/`。

| 入口 | 需打开的文档 | 结果 |
|---|---|---|
| `ITX.FCMacro` | 无 | 创建 `ITX200_Fit` 和 `ITX190`，只保留在内存中 |
| `assemble_r3.FCMacro` | `ITX200_Fit` | 从临时副本生成 `ITX200_Fit_AORUS`，目标已存在时停止 |
| `case_refined.py` | `ITX200_Fit_AORUS` | 复制并生成 `ITX200_Fit_AORUS_case_refined` |
| `cooler_upgrade.py` | `ITX200_Fit_AORUS` | 修改当前工作副本，另存 `ITX200_Fit_AORUS_Cooler` |
| `gpu_psu_detail.py` | `ITX200_Fit_AORUS` | 修改当前工作副本，另存 `gpu_psu_detail/ITX200_Fit_AORUS` |
| `AMD_Ryzen7_5800X_AM4.py` | 无 | 新建 `AMD_Ryzen7_5800X_AM4` |
| `lop200_detail.py` | 无 | 关闭同名文档，新建 `MeanWell_LOP200_24` |
| `gpu_real_astra.py` | `ITX200_Fit_AORUS_ASTRA_Refined` | 复制并生成 `ITX200_Fit_AORUS_GPU_REAL_ASTRA` |
| `build_real_cooler.py` | `ITX200_Fit_AORUS_ASTRA_Refined` | 复制并生成 `ITX200_Fit_AORUS_COOLER_REAL_ASTRA` |
| `psu_wiring_astra.py` | `ITX200_Fit_AORUS_ASTRA_Refined` 和 `MeanWell_LOP200_24` | 依次生成 `ITX200_Fit_AORUS_PSU_Wiring_ASTRA` 和 `MeanWell_LOP200_24_ASTRA_Refined` |
| `build_colorful_5060ti_mini_w_oc.py` | 无（独立新建文档） | 生成独立模型 `cad/components/Colorful_iGame_RTX5060Ti_Mini_W_OC_16GB.FCStd`，预览与对比图输出到 `previews/gpu_5060ti_mini_w_oc/`，并做包络/实体有效性/跨模块干涉校验（详见 `references/gpu/colorful_rt5060ti_mini_w_oc_16gb/README.md`） |

`assemble_r3.FCMacro` 顺序加载同目录的 `AORUS_R2.FCMacro`、`board_r3.py`、`front_r3.py`，三者共用宏环境。请保留相对位置，通过主宏运行。`refined_freecad.py` 仅有占位注释。

**重跑前先备份要保留的输出。** 除 R3 主宏外，其他保存脚本可能覆盖同名输出，电源脚本会先移除已有的两份目标文件。分别比较旧散热器和显卡细节时，每次重新打开干净的 `ITX200_Fit_AORUS` 副本，避免叠加前一轮编辑。

## 只读校验

使用与 FreeCAD 同目录的 Python 运行 `python.exe scripts/validate_project.py`。脚本会检查 `cad/` 和 `archive/` 中的非空 Shape，并要求最终装配的 `AssemblyFrame` 是一个有效实体。验证期间不会保存或修改文档。
