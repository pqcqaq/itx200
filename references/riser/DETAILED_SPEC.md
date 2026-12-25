# PCIe 转接板孔距与排线长度

| 项目 | 数值或状态 | 依据 |
|---|---|---|
| 接口及方向 | PCIe 4.0 双反向 | [商品图](../user_images/codex-clipboard-7667722a-7b4a-42ec-ac3e-455767bfa7c4.jpg) |
| 显卡插槽端两耳孔距 | 10.8 cm = 108 mm | 商品图底部横向尺寸，明确标注「孔距」 |
| 排线长度 L | 未给数值 | 商品图右侧纵向尺寸 |
| 机箱转接板安装孔距 | 107 mm | [FreeCAD 主宏](../../scripts/AORUS_R2.FCMacro)的 RiserMount |
| 转接线细节组标注 | 孔距 108 mm，L 200 mm | [细节脚本](../../scripts/gpu_psu_detail.py)的 RiserCableDetail，200 mm 仅为 CAD 设定 |
| 弯曲导向块 | R8 | 同上，仅为 CAD 设定 |

机框孔距和商品图相差 1 mm。需核对实际固定耳孔形、孔径和安装余量后再判断兼容性。线长需要按选购规格和两端折弯路径单独核对。

[图片核对](USER_IMAGE_EVIDENCE.md) · [来源和模型](SOURCES.md)
