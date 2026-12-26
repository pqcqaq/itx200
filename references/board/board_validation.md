# Board validation against FreeCAD

- Source modeling script: [board_r3.py](../../scripts/board_r3.py)
- Main board group: `Mainboard`
- Board substrate object: `PCB`, modeled as 170 × 170 × 1.6 mm
- Four board mounting locations are represented by `Standoffs` and `MountScrews`.
- AM4 socket, latch, retention rails and backplate are separate objects.
- Two DDR4 slots, one PCIe x16 slot, four SATA objects, ATX 24-pin, CPU EPS 8-pin, F_USB30, F_PANEL, CPU_FAN, SYS_FAN1 and SYS_FAN2 are separate objects.
- Rear I/O is separated into `RearIO`, `Shield`, `Cages`, `SocketFaces`, `WiFi` and port inserts.
- The M2_WIFI module and the rear I/O connector housings are children of the motherboard component. The AORUS I/O faceplate, its legends, retaining tabs and lower metal rim remain a separate cover component. The manual locates M2_WIFI and the rear I/O block on the motherboard layout, then documents the rear connector arrangement on page 10. The teardown review shows the cover and cooling assembly removed, but does not measure a Wi-Fi-specific VRM clearance.
- The reference image has more visual detail than can be measured from a perspective photograph. The CAD model records the visible structures and interface positions while leaving hidden copper routing and exact passive part numbers outside the claimed scope.
