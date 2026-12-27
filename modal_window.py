"""In-app modal windows, fitted to the original room without stretching."""
from PIL import Image, ImageDraw, ImageFilter
from homepage import load_font

# Change these values to adjust the glass-like room backdrop.
BLUR_RADIUS = 15       # equivalent blur radius at 1080p
TINT_COLOR = (255, 238, 242)
TINT_OPACITY = 0.32
WINDOW_HEIGHT = 0.91   # fraction of the room height, including title bar
WINDOW_WIDTH = 0.88

TITLES = {
    "assignments": "Assignment Tracker",
    "projects": "Project Management",
    "timer": "Study Timer",
    "themes": "Themes",
}


class ModalWindow:
    def __init__(self, room_size, page_size, title):
        self.room_size = room_size
        self.page_size = page_size
        self.title = title
        w, h = room_size
        self.ui = h / 1080
        self.bar_h = max(22, round(45 * self.ui))
        self.border = max(2, round(3 * self.ui))
        self.radius = max(6, round(15 * self.ui))
        pw, ph = page_size
        ratio = min((h * WINDOW_HEIGHT - self.bar_h - 2 * self.border) / ph,
                    (w * WINDOW_WIDTH - 2 * self.border) / pw, 1.0)
        cw, ch = max(1, round(pw * ratio)), max(1, round(ph * ratio))
        ww, wh = cw + 2 * self.border, ch + self.bar_h + 2 * self.border
        self.size = ww, wh
        self.x, self.y = (w - ww) // 2, (h - wh) // 2
        self.content = (self.x + self.border, self.y + self.border + self.bar_h,
                        cw, ch)
        close_width = max(30, round(52 * self.ui))
        self.close_box = (self.x + ww - self.border - close_width,
                          self.y + self.border,
                          self.x + ww - self.border,
                          self.y + self.border + self.bar_h)
        self.close_hot = False
        self.dirty = True
        self._background = None
        self._content_image = None
        self._panel = None

        # Cached shadow and rounded window mask: never blur the window itself.
        pad = max(8, round(34 * self.ui))
        self.shadow_pos = (self.x - pad, self.y - pad + round(6 * self.ui))
        shadow = Image.new("L", (ww + 2 * pad, wh + 2 * pad), 0)
        ImageDraw.Draw(shadow).rounded_rectangle(
            (pad, pad, pad + ww - 1, pad + wh - 1),
            radius=self.radius, fill=140)
        self.shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, 12 * self.ui)))
        self.mask = Image.new("L", self.size, 0)
        ImageDraw.Draw(self.mask).rounded_rectangle(
            (0, 0, ww - 1, wh - 1), radius=self.radius, fill=255)

    def is_close(self, x, y):
        a, b, c, d = self.close_box
        return a <= x < c and b <= y < d

    def page_point(self, x, y):
        """Convert canvas position to the original page coordinate system."""
        a, b, w, h = self.content
        if not (a <= x < a + w and b <= y < b + h):
            return None
        pw, ph = self.page_size
        return (x - a) * pw / w, (y - b) * ph / h

    def hover(self, x, y):
        hot = self.is_close(x, y)
        if hot != self.close_hot:
            self.close_hot = hot
            self.dirty = True
        return hot

    def _blur_room(self, room):
        # Heavy Gaussian work is done on 1/4-resolution pixels. Only the
        # background is reduced; all popup text and controls stay sharp.
        w, h = self.room_size
        small = room.convert("RGB").resize((max(1, w // 4), max(1, h // 4)),
                                           Image.BILINEAR)
        small = small.filter(ImageFilter.GaussianBlur(max(1, BLUR_RADIUS * self.ui / 4)))
        tinted = Image.blend(small, Image.new("RGB", small.size, TINT_COLOR), TINT_OPACITY)
        return tinted.resize(self.room_size, Image.BILINEAR)

    def _draw_panel(self):
        ww, wh = self.size
        panel = Image.new("RGB", self.size, (220, 182, 194))
        d = ImageDraw.Draw(panel)
        b = self.border
        d.rectangle((b, b, ww - b - 1, b + self.bar_h - 1), fill=(255, 246, 248))
        d.text((b + round(16 * self.ui), b + self.bar_h / 2),
               self.title, font=load_font(max(12, round(21 * self.ui)), True),
               fill=(104, 55, 76), anchor="lm")
        x0, y0, x1, y1 = self.close_box
        box = (x0 - self.x, y0 - self.y, x1 - self.x, y1 - self.y)
        if self.close_hot:
            d.rectangle(box, fill=(194, 72, 109))
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        r = max(4, round(7 * self.ui))
        ink = (255, 255, 255) if self.close_hot else (104, 55, 76)
        stroke = max(2, round(2.3 * self.ui))
        d.line((cx-r, cy-r, cx+r, cy+r), fill=ink, width=stroke)
        d.line((cx+r, cy-r, cx-r, cy+r), fill=ink, width=stroke)
        panel.paste(self._content_image, (b, b + self.bar_h))
        return panel

    def render(self, home, page):
        # Each layer is independently cached. Updating the room does not
        # force the page to rebuild its text, lists or calendar.
        if self._background is None or home.needs_redraw():
            self._background = self._blur_room(home.render())
        if self._content_image is None or page.needs_redraw():
            _, _, w, h = self.content
            artwork = page.render().convert("RGB")
            self._content_image = (artwork if artwork.size == (w, h)
                                   else artwork.resize((w, h), Image.BILINEAR))
            self.dirty = True
        if self._panel is None or self.dirty:
            self._panel = self._draw_panel()
            self.dirty = False
        frame = self._background.copy()
        frame.paste((60, 37, 50), self.shadow_pos, self.shadow)
        frame.paste(self._panel, (self.x, self.y), self.mask)
        return frame
