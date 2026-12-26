import sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from imgutil import grid_crop, clean_crop, draw_annots

clean_crop("ithome_black/it_009.jpg", (600, 355, 920, 590), 3, "caliper_lcd_zoom.png")
clean_crop("official/official_02.jpg", (140, 75, 880, 715), 2, "official02_card_zoom.png")
grid_crop("official/official_02.jpg", (190, 95, 325, 205), 5, 10, "dim_180_left_39_right.png", True)
grid_crop("official/official_02.jpg", (160, 120, 235, 205), 6, 10, "dim_39_left_arrow.png", True)
grid_crop("official/official_02.jpg", (795, 220, 890, 335), 5, 10, "dim_180_right_123_top.png", True)
grid_crop("official/official_02.jpg", (820, 600, 890, 680), 6, 10, "dim_123_bottom.png", True)
grid_crop("official/official_02.jpg", (145, 570, 290, 685), 5, 10, "dim_card_left_bottom.png", True)
grid_crop("official/official_02.jpg", (730, 580, 860, 705), 5, 10, "dim_card_right_bottom.png", True)
