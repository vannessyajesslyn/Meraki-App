"""Themes shop (opened by clicking the user icon on the homepage).

Every theme from themes.py is a card: a preview, its name, and a button.
    - locked, enough points  -> "Unlock - 150 pts" (spends the points)
    - locked, not enough     -> "Need 64 more pts" (greyed out)
    - unlocked               -> "Use" (switches the whole app to that theme)
    - the theme in use       -> "In use"

Uses rewards.py for points and themes.py for the list; this file only draws
and handles clicks. Choosing "Use" returns "theme:<id>" to the controller,
which reloads every page with that theme's pictures.
"""
import os

from PIL import Image, ImageDraw, ImageOps

import themes
from homepage import BASE_W, PLUM, ROSE, load_font
from page_kit import SOFT, PageBase, fit_text

CARD_H = 118
THUMB = (30, 12, 110, 106)               # thumbnail box inside a card (x0, y0, x1, y1)


class ThemesPage(PageBase):
    TITLE = "Themes"
    LIST_TOP = 196

    def __init__(self, assets_dir, scale):
        super().__init__(assets_dir, scale)
        self.assets_dir = assets_dir
        self.pending_theme = None
        self._thumbs = {}

    # ---------------- actions ----------------
    def click(self, x, y):
        action = super().click(x, y)
        if self.pending_theme:                      # "Use" was pressed
            theme_id, self.pending_theme = self.pending_theme, None
            return f"theme:{theme_id}"
        return action

    def on_click(self, name):
        r = self.rewards
        if r is None:
            return
        if name.startswith("buy_"):
            t = themes.BY_ID[name[4:]]
            if r.buy(t["id"], t["cost"]):
                self.show_toast(f"Unlocked {t['name']}! Press Use to try it.", 3.0)
            else:
                self.show_toast(f"You need {t['cost'] - r.balance()} more pts. Keep studying!", 3.0)
        elif name.startswith("use_"):
            self.pending_theme = name[4:]

    # ---------------- drawing ----------------
    def draw_header(self, d):
        u = self.u
        r = self.rewards
        balance = r.balance() if r else 0
        self.card(d, 24, 84, 469, 170)
        star_x, star_y = 52, 115
        pts = []
        import math
        for i in range(10):
            rad = (11 if i % 2 == 0 else 4.8)
            a = math.radians(-90 + i * 36)
            pts.append(((star_x + rad * math.cos(a)) * u, (star_y + rad * math.sin(a)) * u))
        d.polygon(pts, fill=(238, 184, 60))
        self.text(d, (72, 115), f"You have {balance} pts to spend", 19, PLUM, bold=True, anchor="lm")
        self.text(d, (40, 146), "Earn points with focus sessions, assignments", 13, SOFT, anchor="lm")
        self.text(d, (40, 162), "and project steps, then unlock a new look.", 13, SOFT, anchor="lm")

    def draw_list(self, d, y):
        top = y
        r = self.rewards
        for t in themes.THEMES:
            owned = r.owns(t["id"]) if r else t["cost"] == 0
            in_use = (r.theme if r else "default") == t["id"]
            self.card(d, 24, y, 469, y + CARD_H, radius=16)
            self._draw_thumb(t, owned, 24 + THUMB[0], y + THUMB[1], 24 + THUMB[2] - 24, y + THUMB[3])

            x = 124
            self.text(d, (x, y + 30), t["name"], 19, PLUM, bold=True, anchor="lm", max_w=300)
            self.text(d, (x, y + 54), t["blurb"], 13.5, SOFT, anchor="lm", max_w=330)
            if not themes.has_art(self.assets_dir, t["id"]):
                self.text(d, (x, y + 74), "art coming soon", 12, ROSE, anchor="lm")

            bx0, by0, bx1, by1 = 300, y + 80, 454, y + 108
            if in_use:
                self.pill(d, (bx0, by0, bx1, by1), "In use", False, primary=False, size=14)
            elif owned:
                name = f"use_{t['id']}"
                self.pill(d, (bx0, by0, bx1, by1), "Use", self.hover_name == name, size=15)
                self.add_hit(name, bx0, by0, bx1, by1)
            else:
                name = f"buy_{t['id']}"
                short = t["cost"] - (r.balance() if r else 0)
                if short <= 0:
                    self.pill(d, (bx0, by0, bx1, by1), f"Unlock  {t['cost']} pts",
                              self.hover_name == name, size=14)
                else:
                    self.pill(d, (bx0, by0, bx1, by1), f"Need {short} more pts",
                              self.hover_name == name, primary=False, size=13)
                self.add_hit(name, bx0, by0, bx1, by1)
            y += CARD_H + 12
        return y - top

    def _draw_thumb(self, t, owned, x0, y0, x1, y1):
        u = self.u
        key = (t["id"], owned)
        if key not in self._thumbs:
            w, h = round((x1 - x0) * u), round((y1 - y0) * u)
            path = themes.preview_path(self.assets_dir, t["id"])
            if path and os.path.exists(path):
                img = ImageOps.fit(Image.open(path).convert("RGB"), (w, h), Image.LANCZOS,
                                   centering=(0.5, 0.3))
            else:                                   # no art yet: the theme's colour
                img = Image.new("RGB", (w, h), t["color"])
            if not owned:                           # locked: dim it and draw a padlock
                img = Image.blend(img, Image.new("RGB", (w, h), (40, 30, 40)), 0.45)
                d = ImageDraw.Draw(img)
                cx, cy, s = w / 2, h / 2 + 4 * u, u
                d.rounded_rectangle([cx - 13 * s, cy - 6 * s, cx + 13 * s, cy + 14 * s], radius=4 * s,
                                    fill=(255, 247, 249))
                d.arc([cx - 9 * s, cy - 20 * s, cx + 9 * s, cy + 2 * s], 180, 360, fill=(255, 247, 249),
                      width=round(3.5 * s))
                d.ellipse([cx - 3 * s, cy + 1 * s, cx + 3 * s, cy + 7 * s], fill=PLUM)
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, w - 1, h - 1], radius=10 * u, fill=255)
            self._thumbs[key] = (img, mask)
        img, mask = self._thumbs[key]
        self.canvas.paste(img, (round(x0 * u), round(y0 * u)), mask)
