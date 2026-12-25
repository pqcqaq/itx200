# X570 I AORUS PRO WIFI interface map

The directions below follow the user supplied [X570 I AORUS PRO WIFI 主板配置图](../user_images/codex-clipboard-fbe5002f-b56d-45ff-8c7b-2fc7fd8360e0.png) and the [top side product photograph](../user_images/codex-clipboard-45471512-b91f-4580-9ecb-13ccd1ad8f58.png). “Upper” and “right” refer to the drawing orientation.

## Rear I/O edge

- Upper rear area includes DisplayPort and HDMI outputs.
- USB 3.x Type-A ports are grouped beside the display outputs.
- Q-Flash Plus button and BIOS USB marking sit beside the rear USB group.
- USB 3.1 Type-A and USB 3.1 Type-C are beside the network connector.
- RJ45 LAN is next to the Wi-Fi antenna pair.
- Two SMA Wi-Fi antenna connectors are stacked vertically.
- The audio cluster has MIC, LINE OUT and LINE IN 3.5 mm jacks.

## Top and right board edges

- ATX 24-pin main power is on the right edge.
- Two DDR4 DIMM slots are parallel near the right edge, labeled DDR4_A1 and DDR4_B1.
- CPU_FAN is above the AM4 socket.
- F_PANEL and SPEAKER are adjacent to the ATX / SATA region.
- Four SATA connectors are stacked in two vertical pairs and labeled SATA3 0, 1, 2 and 3.
- F_USB30 is below the SATA area.
- LED_C and D_LED headers are on the lower right region.
- SYS_FAN1 is near the lower right edge.

## Center and lower board

- AM4 socket is centered toward the upper middle with two retention rails.
- AMD X570 and M.2 socket areas are under the CPU region toward the lower middle.
- The PCH/M.2 cover includes the integrated chipset fan.
- PCIEX16 is the long lower slot, with a metal reinforcement cover.
- F_AUDIO and TPM are lower left of the PCIe slot.
- CLR_CMOS, BAT and SYS_FAN2 are around the lower left and chipset area.

## CAD mapping

The FreeCAD group `Mainboard` contains `PCB`, `AM4`, `DDR4`, `PCIE`, `ATX`, `EPS`, `SATA0..3`, `FUSB`, `PowerSwitch`, `CPU_FAN`, `SYS_FAN1`, `SYS_FAN2`, `M2`, `WiFiCard`, `Batt` and the board silkscreen groups. The rear connectors have their own `RearIO` group. The model retains separate objects so later measurements can be corrected without rebuilding the whole board.
