# Board sources and evidence

## Direct user supplied evidence

- [45471512](../user_images/codex-clipboard-45471512-b91f-4580-9ecb-13ccd1ad8f58.png) is a clear top side product image of the X570 I AORUS PRO WIFI. It shows the AM4 socket, two DIMM slots, PCIe x16 slot, VRM shield, PCH/M.2 shield, rear I/O cover, power headers, SATA sockets and board labels.
- [fbe5002f](../user_images/codex-clipboard-fbe5002f-b56d-45ff-8c7b-2fc7fd8360e0.png) is the board layout drawing labeled `X570 I AORUS PRO WIFI 主板配置图`. It is the primary connector placement reference.
- [6f57e0c8](../user_images/codex-clipboard-6f57e0c8-42a6-464a-b55f-34ea88414ecf.png) is the rear I/O shield reference image.
- [46367ce2](../user_images/codex-clipboard-46367ce2-1fdd-48a6-ac63-ed2271e38823.png) shows the AMD Ryzen 7 5800X top and AM4 PGA underside.

## Public manufacturer sources

- Product page: https://www.gigabyte.com/Motherboard/X570-I-AORUS-PRO-WIFI-rev-10
- Support page: https://www.gigabyte.com/Motherboard/X570-I-AORUS-PRO-WIFI-rev-10/support
- [X570 I AORUS PRO WIFI User's Manual, Rev. 1002](https://download.gigabyte.com/FileList/Manual/mb_manual_x570-i-aorus-pro-wifi_1002_e.pdf). Page 4 locates M2_WIFI and the rear I/O block on the motherboard layout. Page 10 documents the outward-facing rear-panel connector arrangement. The note beside Intel GbE LAN identifies that controller location on the board back.
- AMD processor page: https://www.amd.com/en/products/processors/desktops/ryzen/5000-series/amd-ryzen-7-5800x.html
- AMD AM4 socket documentation landing page: https://www.amd.com/en/support/tech-docs

## Product teardown photographs

- The [X570 I AORUS PRO WIFI teardown review](https://post.smzdm.com/p/akm75eer/) includes front and back photographs of the REV 1.0 board and photographs of the removed I/O/VRM cooling assembly. These confirm the compact covered arrangement around the rear I/O and power stages. The article does not provide a close-up or measured outline of the M.2 WLAN card, so the CAD retains its M.2 2230 envelope and marks the added RF details as generic.

The Gigabyte product page and support endpoint returned HTTP 403 in the configured retrieval environment. The URL is retained for verification. The layout drawing and board photographs supplied by the user are therefore the decisive evidence for connector placement in this archive.

## What is modeled versus inferred

The board envelope, socket, memory slots, PCIe slot, ATX/EPS headers, SATA stack, F_USB30 header, F_PANEL region and rear I/O apertures are modeled from the supplied layout and photographs. Exact internal copper routing, hidden backside components, connector manufacturer part numbers and every passive component value are not claimed as measured facts.
