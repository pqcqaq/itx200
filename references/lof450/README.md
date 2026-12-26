# 金升阳 LOF450-20B12 开板电源

[独立 FreeCAD 模型](../../cad/components/rebuilt/MORNSUN_LOF450_20B12.FCStd) · [生成脚本](../../scripts/build_mornsun_lof450.py) · [几何校验](validation.json)

[输入侧](../../previews/lof450/isometric.png) · [输出侧](../../previews/lof450/terminals.png) · [俯视图](../../previews/lof450/top.png) · [隐藏两块散热片](../../previews/lof450/magnetics.png)

## 尺寸依据

金升阳 B/9 版第 5 页三视图给出板形、孔位和高度极限，第 1 页选型表给出 LOF450-20B12 在 25 CFM 下为 12 V、33.3 A、400 W，在表中 Air cooling 条件下为 12 V、20.8 A、250 W。[厂商规格书](https://www.mornsun-power.com/public/uploads/pdf/LOF450-20Bxx.pdf) · [本地 B/9 原件](LOF450-20Bxx_B9.pdf) · [用户中文机械图](mechanical_cn.jpg) · [用户 12 V 实物图](product_12v.jpg)

| 项目 | 采用尺寸 | 来源 |
| --- | --- | --- |
| PCB | 127 × 76.2 × 1.6 mm | B/9 第 5 页 |
| 最大总高与板下突出量 | 38.5 mm、3 mm | B/9 第 5 页，模型按上限构造 |
| 安装孔 | 四孔 Ø3.5，横纵中心距 115.8 ± 0.25 × 64.8 ± 0.25 mm | B/9 第 5 页，按图居中 |
| 直流输出紧固件 | M4 | B/9 第 5 页 |
| AC 输入 | 3.96 mm 间距，L、N 两针，中间 NC | [JST VH 系列](https://www.jst.com/wp-content/uploads/2021/08/eVH-new.pdf) |
| CN2、CN6 | 双排四针，2 mm 间距 | [Hirose DF11 系列](https://www.hirose.com/de/product/p/CL0543-0568-6-00) |
| CN5 | 两针，2.50 mm 间距 | [Molex 511910200](https://www.molex.com/zh-cn/products/part-detail/511910200) |

以俯视图左下角为 XY 原点，X 方向从交流输入通往直流输出。Z=0 为焊脚最低点，PCB 下表面和上表面分别位于 Z=3、4.6 mm。安装孔中心分别位于 X=5.6、121.4 和 Y=5.7、70.5 mm。

## 复原范围

第 5 页注明元件布局仅供参考。以 127 × 76.2 mm 为比例基准，从三视图复原散热片轮廓、开窗、三条贯通槽、接口相对位置与器件包络，再结合用户图片及第 1 页的系列照片细化。系列照片中的样机为 24 V，铭牌采用用户指定的 12 V 型号。厂商表格列的是配套连接器，板端塑壳和卡扣按图复原。

缺少单件工程图的磁芯、绕组、胶带、散热片板厚、折弯、器件封装、压片和紧固件按图估算。遮挡区域、背面贴片与焊点、绕组层数和芯片数量仅作外观参考。模型用于外形与空间校核，电路连通性、绝缘性能及热性能均需另行验证。

FreeCAD 对象树中的“初级散热片”和“次级散热片”可以分别切换显示。磁件、控制板、交流输入、直流输出与焊接面各自成组。使用 FreeCAD 的 Python 控制台重建时先关闭同名文件，将路径改为工作区内脚本的实际位置。脚本将更新独立模型、校验文件和四张视图。

```python
p = r"E:/Projects/itx200/scripts/build_mornsun_lof450.py"
exec(compile(open(p, "rb").read(), p, "exec"), {"__file__": p})
```
