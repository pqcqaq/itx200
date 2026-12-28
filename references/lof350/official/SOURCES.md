# LOF350-20Bxx 官方资料文件与来源 URL 对照表

所有下载均保留系统默认网络环境，未使用绕过下载；非 PDF/ZIP/STEP/OLE/JPEG/PNG 真实文件头的响应（HTML 查看页、429/403/520 错误页）一律未作为资料保存。下面列出 `references/lof350/official/` 下正式文件及其原始来源 URL。

## 1. 顶层正式下载文件与生成的摘要

| 文件路径（相对 `references/lof350/official/`） | 文件大小 / 格式说明 | 原始下载 URL（或生成来源） |
|---|---|---|
| `LOF350-20Bxx_CN.pdf` | 2,569,436 B；PDF 1.7（`%PDF`）；`2025.09.05-C/1`，5 页 | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf`（官网预览页 `https://www.mornsun.cn/html/pdf/LOF350-20B24.html` 的 iframe 也指向此文件） |
| `LOF350-20Bxx_EN.pdf` | 1,994,808 B；PDF 1.7；**英文官方手册 `2021.09.24-B/0`**，6 页（非 2025 最新版二进制，原因见 FINDINGS.md 第 1.1 节） | `https://www.compel.ru/item-pdf/280b502a0de7e00458dde7b35410b9dd/pn/mornsun~lof350-20b18.pdf`（Compel 资料页链接来自 `https://www.compel.ru/infosheet/MORNSUN/LOF350-20B24`；内容版权与页眉均为 MORNSUN 官方英文手册） |
| `jst_eVH_official.pdf` | 122,881 B；JST 官方 VH 系列（含 B5P-VH）产品规格 PDF，`%PDF-1.7` | `https://www.jst-mfg.com/product/pdf/eng/eVH.pdf`（第 3 页渲染图另存为 `jst_eVH_page3.png`） |
| `step_source_face_colors.json` | 本地生成的逐面原始颜色表（74 个 STEP 叶子件 `Part__Feature`~`Part__Feature073` 的 `DiffuseColor`），由 FreeCAD GUI `ImportGui.insert` 只读导出 | 本地由上述官方 `LOF350-20Bxx.stp` 导出，供 `scripts/build_mornsun_lof350.py` 在无头与 GUI 下一致还原面级颜色映射 |
| `step_items_bboxes.json` | 本地生成的 74 个 STEP 项精确 `optimalBoundingBox` 尺寸清单 | 本地由上述官方 `LOF350-20Bxx.stp` 测量生成 |
| `step_renders/`（`step_iso.png`、`step_top.png`、`step_front.png`、`step_bottom.png`） | 官方 STEP 直接导入后的原始配色四视图渲染（1600×1200） | 本地由官方 STEP 直接导入渲染（未做实体修复或改色），用于核对原始外观与 `#58` 等部件形态 |
| `FINDINGS.md` | 资料核对详细过程报告（55 KB） | 本地核对记录（其中历史过程文件已在最终整理时清理） |
| `LOF350-20Bxx_CN_text.txt` | 中文手册文本提取 | 本地由 `LOF350-20Bxx_CN.pdf` 提取 |

注：另曾保存与 `LOF350-20Bxx_EN.pdf` SHA-256 完全相同的重复副本 `LOF350-20Bxx_EN_2021.09.24-B0_compel.pdf`（同为 Compel URL 字节），最终整理时已去重删除，只保留 `LOF350-20Bxx_EN.pdf`。
| `LOF350-20Bxx.stp` | 18,172,097 B；STEP AP214（`ISO-10303-21;`）；官方文件名 `LOF350-20Bxx.stp`，模型头日期 `2020-12-23T` | `https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.stp.html`（入口在官方产品页 `https://www.mornsun.cn/html/products-detail/LOF350-20Bxx.html` 的“3D图下载”） |
| `LOF350-20Bxx.PcbLib` | 599,040 B；OLE2 复合文档（`D0 CF 11 E0`），Altium `PCB 6.0 Binary Library File` | `https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.PcbLib.html`（官方产品页“PCB封装库下载”） |
| `LOF350-20Bxx.SchLib` | 5,120 B；OLE2 复合文档（`D0 CF 11 E0`），Protel 原理图库 5.0 | `https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.SchLib.html`（官方产品页“原理图库下载”） |
| `LOF350-20Bxx_official_300.jpg` | 35,444 B；JPEG（`FF D8 FF`） | `https://www.mornsun.cn/public/uploads/productsImg/300/LOF350-20Bxx.jpg`（中文官网产品页主图；同页另有 120 档 `https://www.mornsun.cn/public/uploads/productsImg/120/LOF350-20Bxx.jpg`，未单独下载） |
| `step_summary.json` | 本地生成的 JSON 摘要（非下载件）：由官方 `LOF350-20Bxx.stp` 通过 FreeCADCmd `Part.read()` 只读解析生成，并写入板体/孔/电容/高度/坐标系交叉核对数据 | 本地由 `https://www.mornsun.cn/index/goods_category/downloadfile/filename/LOF350-20Bxx.stp.html` 下载的 STEP 生成 |

## 2. 400 DPI 渲染页面 PNG（本地由 PDF 渲染）

| 文件 | 像素尺寸 | 来源 PDF URL 与页码 |
|---|---|---|
| `cn_page5_400dpi.png` | 3308 × 4678 | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` 第 5 页（2025 C/1 机械图整页，fitz `get_pixmap(dpi=400)`） |
| `cn_page1_400dpi.png` | 3308 × 4678 | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` 第 1 页（2025 C/1 产品特点与选型表） |
| `en_page5_400dpi.png` | 3308 × 4678 | 本地 `LOF350-20Bxx_EN.pdf`（即 Compel URL 下载的 `2021.09.24-B/0`）第 5 页；上方带两张效率曲线图，机械图在页面中下部 |
| `en_page1_400dpi.png` | 3308 × 4678 | 本地 `LOF350-20Bxx_EN.pdf`（`2021.09.24-B/0`）第 1 页 |

## 3. `extracted/` 中的主要原始嵌入图片与缓存图

| 文件 | 像素尺寸 / 类型 | 来源（文档 URL + 提取方式） |
|---|---|---|
| `extracted/xref55.jpeg` | **1600 × 1202**，JPEG，236,348 B；2025 中文第 5 页**整张机械图内嵌原图**（非矢量） | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` 第 5 页内嵌图像 `xref=55`（`doc.extract_image(55)` 原字节；页面放置矩形 `Rect(39.96, 92.64, 558.36, 482.16)` pt） |
| `extracted/CN_p1_product_photo_xref22_3351x2613.jpg` | **3351 × 2613**，JPEG，418,582 B；中文第 1 页最大最清晰产品照片原图 | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` 第 1 页内嵌图像 `xref=22`（`doc.extract_image(22)` 原字节，未重压缩） |
| `extracted/EN2021_p1_product_photo_xref35_2757x2313.jpg` | **2757 × 2313**，JPEG，321,786 B；2021 英文官方版第 1 页产品照片原图 | `https://www.compel.ru/item-pdf/280b502a0de7e00458dde7b35410b9dd/pn/mornsun~lof350-20b18.pdf` 第 1 页内嵌图像 `xref=35`（`doc.extract_image(35)` 原字节） |
| `extracted/EN2021_p5_xref53_1600x1184.jpeg` | **1600 × 1184**，JPEG，261,316 B；英文完整机械图位图（英文标签，2021 B/0 公差） | 上述 Compel EN PDF URL 第 5 页内嵌图像 `xref=53`（放置矩形 `Rect(58.92, 243.0, 539.04, 598.56)` pt） |
| `extracted/EN2021_p5_xref49_1771x1177.jpeg` | 1771 × 1177，JPEG；效率曲线图（带 SMask，非机械图） | 上述 Compel EN PDF URL 的页面图像资源 `xref=49` |
| `extracted/EN2021_p5_xref51_1833x1175.jpeg` | 1833 × 1175，JPEG；效率曲线图（非机械图） | 上述 Compel EN PDF URL 的页面图像资源 `xref=51` |
| `extracted/en_2025_mechanical_from_official_pdf_cache.png`（另有相同副本 `extracted/en_mechanical_figure_from_fetchurl.png`） | **1035 × 793**，PNG；**2025 英文官网 PDF（`2025.09.05-C/1`）第 5 页机械图**，英文标签 | 原 PDF 为官方英文 URL `https://www.mornsun-power.com/public/uploads/pdf/LOF350-20Bxx.pdf`；因本机直连该域 IP 超时，通过 FetchURL 提取该官方 PDF 文本/图片后，从其缓存图片地址下载 PNG：`https://kimi-web-img.kimi.ai/prod-data/online-image/search-upload/69852e11345ff7e7d13fbcf4793024bf.png`。属于页面提取缓存分辨率（1035×793），非 PDF 内嵌原图字节 |
| `extracted/en_2025_product_image_from_fetchurl.png` | **434 × 409**，PNG，174,387 B；2025 英文官网 PDF 第 1 页产品图缓存（分辨率较低） | 原 PDF 为 `https://www.mornsun-power.com/public/uploads/pdf/LOF350-20Bxx.pdf`；经 FetchURL 缓存图片地址下载：`https://kimi-web-img.kimi.ai/prod-data/online-image/search-upload/970c539ec775406e9eec0581d6b49d08.png`。高清产品原图请优先用上面的 3351×2613（CN）或 2757×2313（EN2021）JPG |
| `extracted/cn_p1_xref25_2363x1966.jpeg`、`extracted/cn_p1_xref26_2475x2847.jpeg` | 2363×1966 / 2475×2847，JPEG；第 1 页认证标志图形（非产品照片） | `https://www.mornsun.cn/public/uploads/pdf/LOF350-20Bxx.pdf` 第 1 页内嵌图像 `xref=25`、`xref=26`（`doc.extract_image`） |

补充说明：
- `extracted/` 内另有部分页面小图标/页眉页脚原图（如 `en2021_p1_xref13/16/17/18/19.*` 等，对应 EN PDF 第 1 页的 MORNSUN 标志、页脚蓝条和认证小图标），同样来自上表两个 PDF 内嵌 `extract_image`。
- 最终整理时已清理全部以 `_` 开头的临时脚本、局部放大叠合图与中间 JSON、PcbLib/SchLib OLE 二进制流 `.bin` 转储、`_fc_cfg/`、`__pycache__/` 以及第 5 页投影测量试错叠加图（`crops/`）。只保留正式官方文件、提取原图、可复用的 STEP 数据表与本来源对照表。
- 用户提供的两张原图原样归档在 `references/lof350/user_mechanical_p5.png`、`references/lof350/user_features_p1.png`（SHA-256 与会话原图逐一核验一致），未修改、未压缩、未覆盖。
