import os, re
from pathlib import Path
import fitz
import numpy as np
from PIL import Image, ImageDraw

base = Path('references/pcie_riser')
tmp = base / '_adt_3d_tmp'

def fix_name(name):
    try:
        return name.encode('cp437').decode('gbk')
    except Exception:
        return name

pdfs = []
for p in sorted(tmp.iterdir()):
    real = fix_name(p.name)
    print('ENTRY', p.name, '->', real, p.stat().st_size)
    if p.suffix.lower() == '.pdf':
        pdfs.append((real, p))

for real, p in pdfs:
    doc = fitz.open(str(p))
    print('\nPDF', real, 'pages', doc.page_count)
    mcode = re.search(r'M33JK-[A-Z]+', real)
    tag = mcode.group(0).replace('M33JK-', '') if mcode else real[:8]
    for i in range(min(doc.page_count, 3)):
        txt = doc[i].get_text()
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        print(f' page {i+1} text:', ' | '.join(lines)[:1800])
        pix = doc[i].get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=False)
        out = base / f'_adtpdf_{tag}_p{i+1}.png'
        pix.save(str(out))
        print('  saved', out.name, pix.width, pix.height)
