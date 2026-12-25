# ITX200 原图资料

[按部件逐图核对](IMAGE_CATALOG.md) · [缩略总览](contact_sheet_all.png) · [带编号大图](contact_sheet_labeled.jpg) · [缩略图图例](contact_sheet_README.md)

目录保留 37 个原名文件。25 个文件能按文件名与对话附件对应，另有 4 张本地补充图，以及 8 个原名不同但内容相同的副本。按 SHA-256 分组后共有 29 张不同图片，其中 5 组含重复文件。

| 查什么 | 图号 | 复核时注意 |
|---|---|---|
| 机框与装机 | 01–06 | 原型标注和 ITX200 修改后的尺寸要分开看。06 可核对显卡、FLEX 电源及收线位置。 |
| 前面板 | 07–13 | 09 是旧版圆柱支座修改反馈。11 取平头自复位参数，13 查看 USB 母座工程图。 |
| 主板及 CPU | 14–21 | 14 定位排针，15 看实物，16–17 核后 I/O，20 看 CPU 正背面。 |
| 散热器 | 22–26 | 22 看七片弯叶，23 看底面压片，24 看爆炸关系，25 看 AMD 扣具。 |
| PCIe 延长线 | 27 | 108 mm 对应双耳孔距。线长 L 未标数值。 |
| 明纬独立项目 | 28–33 | 28 看局部护罩与裸露元件，31 看 LOP-200 的尺寸和冷却条件。 |
| 本地补充 | 34–37 | 含三张卷尺实拍和一张 CAD 旧稿。单风扇卡只作对比。 |

## 数据与复现

- [IMAGE_CATALOG.csv](IMAGE_CATALOG.csv) 含完整文件名、像素、格式、字节数、校验值、分组、来源、图中信息及核对点。`key` 为文件短码，`original` 指向组内主图。
- [MANIFEST.csv](MANIFEST.csv) 用于核对原文件字节数与 SHA-256。[selected_materials_list.txt](selected_materials_list.txt) 按图号列出相对项目根目录的原文件路径。
- [脚本目录](../../scripts/images/) 内含图片核查脚本，使用 Python 3 与 Pillow 10.1 或更高版本。运行下列命令会重新生成目录及两张总览。比对旧校验值请先运行第一条命令再查看原清单。

```powershell
python -B scripts/images/_imgmeta.py
python -B scripts/images/_catalog.py
python -B scripts/images/_contact.py
```

新增不同内容的图片后，请将图中信息和核对点写进 `_catalog.py` 的 `NOTES`。同图副本按 SHA-256 自动归组。

`064a24fe` 人物卡通附件与机箱项目无关，按要求没有收入本库。原始临时目录里也有部分与本项目无关的图片或文件，本资料包只保留 25 张可对应的聊天参考图片、4 张本地项目图和 8 个重复附件文件。
