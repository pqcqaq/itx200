# Exact SKU audit

## Kingston FURY Beast DDR4

- Selected reference part `KF432C16BB/8`, an 8 GB DDR4-3200 CL16 1Rx8 desktop UDIMM.
- Kingston document 4809940B specifies a module length of 133.35 mm, a heatspreader height of 34 mm and side thickness of 7.2 mm.
- The rebuilt module uses those three envelope dimensions and 288 gold contact positions.
- The two motherboard DIMM slot contact groups each contain 288 individual contact solids, split into 144 front and 144 rear positions.
- Source [Kingston datasheet](https://www.kingston.com/datasheets/KF432C16BB_8.pdf).

## Samsung PM9A1 NVMe

- Selected reference part `MZVL21T0HCLR-00B00`, 1 TB, M.2 2280-S3-M, M-key, single-sided reference.
- The product reference specifies 80.15 × 22.15 × 2.38 mm.
- The rebuilt model includes a label face, Elpis controller, LPDDR4 DRAM, two V-NAND packages and representative passives.
- The supplied component photographs guide the layout appearance. They do not prove that the photographed board is the selected exact SKU.
- Source [PM9A1 product specification](https://drivesolutions.com/mzvl21t0hclr-00b00-samsung-pm9a1-1tb-nvme-2280-ssd-127291.html).

## AMD Ryzen 7 5800X

- The package remains 40 × 40 mm with sharp PCB corners.
- The model contains 1331 AM4 PGA pin solids, the gold pin-1 triangle and `RYZEN 7 5800X` raised lid glyphs.
- Pin exposed length and glyph stroke geometry remain reconstructed values. The AMD product page confirms the AM4 socket and Ryzen 7 5800X identity.
- Sources [AMD product page](https://www.amd.com/en/products/processors/desktops/ryzen/5000-series/amd-ryzen-7-5800x.html) and [Foxconn AM4 1331 contact drawing](https://www.fit-foxconn.com/w73/fit/image/Products/Spec/Spec/PZ1331A-51ZZ0-1H_20181218103237.pdf).

## Motherboard separation

The rebuilt motherboard file contains the PCB, socket, interfaces, DDR4 slots and board armor. It contains no standoff or motherboard screw objects. Those belong in the assembly module.
