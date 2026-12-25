"""根据逐图核对记录生成图片清单与 Markdown 目录，保留同图的所有原名。"""
import csv
from collections import defaultdict
from _imgmeta import IMAGES, ROOT, metadata

# 顺序与资料核对顺序一致。短码来自原文件名的 UUID 第一段。
NOTES = {
    "c60cbb3f": ("机框", "白色机框正视图，左上角标 5 cm", "核对标注位置、内侧台阶、四角安装台和长窗。只用于原型比例。"),
    "10e2a595": ("机框", "白色机框斜视图，标 19 cm、约 18 cm、约 17.5 cm、约 4.5 cm", "核对原型外边、内部跨度与转角开窗。按照片保留约数，与 ITX200 修订尺寸分开。"),
    "f1705a65": ("机框", "机框 CAD 斜视截图，可见中板大开孔、侧壁圆孔、矩形孔和边角台阶", "对照转接板支点、背面开窗和中板连接方式。"),
    "0679e423": ("机框", "棕色机框装机实拍。上沿有双风扇，中央有转接板及 GIGABYTE 三风扇卡，下方有 FLEX-500W", "优先核对显卡风罩折线、银色轮毂、FLEX 铭牌与三列长孔、左下收线区。未拍到所有插头终点。"),
    "5555ce07": ("前面板", "前面板 CAD 截图，红圈与红框在蜂窝区下缘", "核对按钮和 USB 拟安放区域。红色标记是设计反馈，未标孔径。"),
    "26014638": ("前面板", "手绘剖面草图，面板内外与耳板紧固件分开表示", "理解 USB 局部内沉、耳板在背面与嵌件螺柱紧固的意图。"),
    "09eb2da0": ("前面板", "面板背面 CAD 截图，红框圈出旧版 USB 圆柱支座", "追溯打印修改要求，复查新版防转平面、孔深、螺丝刀和热熔头空间。"),
    "333058b0": ("电源按钮", "12 mm 金属按钮商品页，含无灯、带灯、平头及高头示例", "核对六角螺母、金属外壳、接线端子及热缩套。尺寸以 cb9baa77 的平头自复位款为准。"),
    "cb9baa77": ("电源按钮", "平头自复位款开孔 Ø12，按面 9.1，正面外径 13.8，总长 20.6，螺纹段 10.3，端子长 4 mm", "核对沉台与背面空间。下方自锁款总长 25.2 mm，需区分。"),
    "7d695b80": ("前置 USB", "蓝色 USB 3.0 双 Type-A 母座、独立双耳、19 针共用主板插头及十字螺钉", "每个母座的两安装孔中心距为 22 mm。两母座之间的排距需要另定。"),
    "2054a29b": ("前置 USB", "USB 3.0 母座工程图。耳板 28.6 × 10.5、厚 5.5、孔距 22、通孔 Ø3.5、外圈 Ø6、圆角 R1.75 mm", "核对接口前伸 10.2 mm、后段 21 mm 及尾部出线。孔径属于耳板，热熔铜螺母底孔需按实物另定。"),
    "fbe5002f": ("主板", "X570 I AORUS PRO WIFI 主板配置图，图左为后 I/O，图下为 PCIEX16", "ATX_12V、CPU_FAN 在左上。右侧 ATX 下为 F_PANEL、SPEAKER、四个 SATA3、F_USB30。底边核对 SYS_FAN1/2、F_USB1 与 F_AUDIO。"),
    "45471512": ("主板", "技嘉 X570 I AORUS PRO WIFI 正视图，板角可见 REV 1.0 字样", "对照 AM4 压杆和扣具、双 DIMM、供电装甲、PCH 风扇、M.2 上盖、前面板针座及四角孔。"),
    "6f57e0c8": ("主板", "AORUS 后 I/O 正视图，横向排列", "核对 2 HDMI、1 DP、4 个蓝白 USB-A、Q-Flash Plus、网口、红 USB-A、USB-C、双天线座与三个音频孔。"),
    "81235036": ("主板", "左为带 DVI、HDMI、DP 的显卡挡板，右为 AORUS 主板后 I/O，竖向合照", "核对主板实物后窗、接口颜色和朝向。左侧显卡与三风扇装机图的对应关系未确认。"),
    "46367ce2": ("处理器", "AMD Ryzen 7 5800X 顶盖与 AM4 背面并列图", "核对顶盖印字、角标、PGA 缺针区和中央无针区。针距须查封装尺寸。"),
    "1e6a472b": ("处理器", "Ryzen 封装 CAD 斜视图，可见绿色基板、银色顶盖、引脚", "参考顶盖圆角与层次。截图未标厚度和高度。"),
    "2e72f921": ("散热器", "薄扇正视图，七片宽弯叶、五边形轮毂纹、四角三角垫和十字螺钉", "核对叶片数量与弯曲方向、内环、框角。图片未标外宽、厚度或孔距。"),
    "a35764ce": ("散热器", "散热器底视斜图，银色接触板、四颗十字螺钉、两侧弹簧扣件及黑色弯管", "核对接触板朝向、散热鳍片错台、避让槽、两侧扣具的形状。"),
    "b19fd09e": ("散热器", "散热器爆炸图，风扇、侧片、分区鳍片、黑色弯管、两端弹簧压片及底板分层排布", "对照装配顺序、侧片折弯、鳍片开槽和底板紧固件。爆炸距离无装配尺寸意义。"),
    "b188ae39": ("散热器", "AMD 平台长短两组扣条，下方有四个双头螺柱，标 AM5/AM4", "核对扣条折角、长槽、两端孔和中间锁点。安装方向按适配方案选择。"),
    "a01c10a6": ("散热器", "配件图局部，四个银灰色短圆柱件，下方平台文字被裁切", "适用平台、螺纹与尺寸待确认。仅作外形参考。"),
    "7667722a": ("PCIe 延长线", "京兆 GIGA-MEGA PCIe 4.0 双反向延长线，三束黑色排线，下端双耳长孔", "孔距标 10.8 cm 即 108 mm。图中线长仅标 L，需单独核实。"),
    "022cee2c": ("明纬电源", "铭牌可读 LOP-200-24。黑色带槽护罩仅遮盖一部分，变压器、电容、白色端子和 PCB 外露", "独立电源项目外观依据。核对罩体覆盖区域、侧面两螺钉、顶槽、元件密度及安装孔。"),
    "7047b77a": ("明纬电源", "EPP 与 LOP 系列对照表。LOP-200 栏为 4 × 2 英寸、高 25.4 mm", "折算 101.6 × 50.8 × 25.4 mm。表列自冷 140 W、外加风扇 200 W，实际工况需查厂商资料。"),
    "0dc2e001": ("实物补充", "主板与带 DVI 的双槽显卡挡板，卷尺竖置", "参考挡板高度和三角散热孔。照片与尺面存在视差，不能确定半高卡尺寸。"),
    "819e5a9a": ("实物补充", "白色电源、AORUS 主板后 I/O、带 DVI 的显卡挡板并列，卷尺横置", "参考外部接口空间。白色电源与棕色机框中的黑色 FLEX 型号是否一致待确认。"),
    "aa8431a0": ("实物补充", "显卡侧面卷尺照，单风扇、侧面蜂窝孔和尾部供电座", "仅供显卡侧面结构对比。与 0679e423 的三风扇卡有明显差异。"),
    "1b7fa2ca": ("实物补充", "旧版散热器 CAD 截图，仅见矩形框及直排鳍片", "用于对照旧稿缺少的叶轮、热管与扣具，不用于读取实物尺寸。"),
}


def build_catalog():
    files = {item["file"].split("-")[2]: item for item in metadata()}
    groups = defaultdict(list)
    for key, item in files.items():
        groups[item["sha256"]].append(key)
    rows = []
    sections = defaultdict(list)
    for key, (category, observed, use) in NOTES.items():
        original = files[key]
        group = groups[original["sha256"]]
        for code in [key] + sorted(k for k in group if k != key):
            row = files[code]
            origin = "同图副本" if key != code else ("本地补充" if category == "实物补充" else "对话附件")
            copies = "; ".join(files[k]["file"] for k in group) if len(group) > 1 else ""
            rows.append(dict(row, duplicate_group=copies, category=category, observed=observed,
                             CAD_use=use, confidence="待确认" if key == "a01c10a6" else "高",
                             origin=origin, key=code, original=key, number=f"{len(rows)+1:02d}"))
            sections[category].append(rows[-1])
    assert len({r["file"] for r in rows}) == len(rows)
    for name, columns in [("MANIFEST.csv", ["file", "bytes", "sha256"]), ("IMAGE_CATALOG.csv", list(rows[0]))]:
        with (IMAGES / name).open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    paths = [(IMAGES / row["file"]).relative_to(ROOT).as_posix() for row in rows]
    (IMAGES / "selected_materials_list.txt").write_text("\n".join(paths) + "\n", encoding="utf-8")

    md = ["# ITX200 图片核对目录", "",
          f"共 {len(rows)} 个文件，按 SHA-256 合并为 {len(NOTES)} 张不同图片。编号与两张缩略图总览一致。单击短码可打开本地原图。",
          "", "[缩略总览](contact_sheet_all.png) · [带编号大图](contact_sheet_labeled.jpg) · [完整数据表](IMAGE_CATALOG.csv) · [文件校验](MANIFEST.csv)", "",
          "对话附件以本次对话列出的原文件名为准。同图副本使用独立文件名，内容与标明的原图相同。本地补充图来自已有项目资料。置信度仅描述图像识别，图示数值仍需与实物或规格书核对。"]
    for category, items in sections.items():
        md += ["", "## " + category, "", "| 序号 | 原图 | 像素 | 来源 | 图中信息 | 建模核对点 |",
               "|---|---|---|---|---|---|"]
        for r in items:
            info, use = r["observed"], r["CAD_use"]
            if r["key"] != r["original"]:
                info, use = "与 " + r["original"] + " 逐字节一致", "沿用该图核对点"
            md.append(f'| {r["number"]} | [{r["key"]}]({r["file"]}) | {r["width"]} × {r["height"]} | {r["origin"]} | {info} | {use} |')
    (IMAGES / "IMAGE_CATALOG.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(len(rows), "files,", len(NOTES), "unique images,", len(sections), "sections")


if __name__ == "__main__":
    build_catalog()
