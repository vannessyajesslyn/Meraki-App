"""Study Timer page (follows the Meraki design mockup).

Same interface as HomePage, so main/app code can treat all pages the same:

    page = TimerPage("assets", scale, timer)    # timer = study_timer.StudyTimer
    page.update(dt)       page.render() -> PIL image
    page.click(x, y)      -> "home" when the return-home button is clicked
    page.hover(x, y)      -> "hand2" or "arrow"

Layout numbers are in the mockup's own pixels (1080 x 1920); `k` converts
them to the real window size.

Fonts: Times New Roman everywhere, except the countdown (Winkle).
"""
import os
import io
import json
import zipfile
import threading
import time
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from homepage import (BASE_H, BASE_W, clamp01, cutout_white_bg, ease_out_cubic,
                      load_font, wrap_text)
from sound import SoundUnavailable
from themes import asset

DW, DH = 1080, 1920                      # the mockup size

GREEN = (116, 156, 106)
CARD = (192, 201, 211)
NAVY = (25, 48, 91)
INK = (20, 20, 24)
LIGHT = (226, 233, 245)

CARD_BOX = (28, 224, 1043, 690)
TITLE_CENTER, TITLE_SIZE = (540, 125), 128
LABEL_CENTER, LABEL_SIZE = (552, 290), 48
TIMER_BASELINE, TIMER_CENTER_X = 425, 552
TIMER_SIZE, TIMER_TRACKING, TIMER_BOLD = 128, 8, 0        # Winkle is already chunky; mockup shows "50: 00"
BUTTONS = {"start": (335, 545, 549, 648),
           "reset": (566, 545, 666, 648),
           "skip": (684, 545, 786, 648)}
PILLS = {"white_noise": (15, 1418, 507, 1510),
         "rain": (520, 1418, 1012, 1510)}
PILL_TEXT = {"white_noise": "white noise", "rain": "rain sounds"}
TV_BOX = (20, 723, 1060, 1409)           # the TV clip is a crop of the mockup
HOME_CENTER, HOME_HEIGHT = (905, 1735), 280
POPUP_BOX = (140, 640, 940, 1080)
POPUP_OK = (440, 955, 640, 1043)
TOAST_CENTER = (410, 1650)

WINKLE = os.path.join("fonts", "Winkle-Regular.ttf")


@lru_cache(maxsize=16)
def load_winkle(path, size):
    try:
        return ImageFont.truetype(path, max(6, round(size)))
    except OSError:                       # font file missing -> Times New Roman
        return load_font(size, True)


class LoopVideo:
    """Play the prepared TV crop with Pillow, keeping MP4 as a fallback.

    The room and TV no longer have to compete for two simultaneous video
    decoders. Each cropped JPEG is decoded on demand, at native resolution.
    Only the base image and the current animation frame are held in memory.
    """
    def __init__(self, video_path, still_path, size):
        self.size, self.path = size, video_path
        self._lock = threading.Lock()
        self._latest = None
        self._worker = None
        self._stop = threading.Event()
        self._active = threading.Event()
        self.error = None
        self._archive = None
        self._base = None
        self._frame_index = -1
        self._position = 0.0
        self._fps = 30
        self._count = 0
        self._box = None
        try:
            with Image.open(still_path) as im:
                self.frame = im.convert("RGB").resize(size, Image.LANCZOS)
        except OSError:
            # Missing still image should not crash the entire application.
            self.frame = Image.new("RGB", size, "#fae9e9")
        self._open_frames(os.path.join(os.path.dirname(video_path), "study_tv_frames.zip"))

    def _open_frames(self, path):
        if not os.path.isfile(path):
            return
        archive = None
        try:
            archive = zipfile.ZipFile(path, "r")
            meta = json.loads(archive.read("manifest.json"))
            fps, count = float(meta["fps"]), int(meta["count"])
            box = tuple(int(v) for v in meta["box"])
            if not (1 <= fps <= 120 and count > 0 and len(box) == 4):
                raise ValueError("Invalid TV animation manifest")
            if tuple(meta["size"]) != self.size:
                raise ValueError("TV animation has the wrong canvas size")
            if not (0 <= box[0] < box[2] <= self.size[0] and
                    0 <= box[1] < box[3] <= self.size[1]):
                raise ValueError("TV animation has the wrong crop")
            with Image.open(io.BytesIO(archive.read("base.jpg"))) as image:
                base = image.convert("RGB")
            if base.size != self.size:
                raise ValueError("TV animation base has the wrong size")
            # Check the first crop before committing to the archive.
            with Image.open(io.BytesIO(archive.read("0000.jpg"))) as image:
                first = image.convert("RGB")
            if first.size != (box[2]-box[0], box[3]-box[1]):
                raise ValueError("TV animation frame has the wrong size")
            self._archive = archive
            self._base, self._box = base, box
            self._fps, self._count = fps, count
            # Feather only a few pixels at the crop boundary so static art
            # remains seamless even if JPEG encoding differs slightly.
            w, h = first.size
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rectangle((6, 6, w-7, h-7), fill=255)
            self._mask = mask.filter(ImageFilter.GaussianBlur(2))
            self.frame = self._base.copy()
            self.frame.paste(first, self._box[:2], self._mask)
            self._frame_index = 0
        except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
            if archive is not None:
                archive.close()
            self._archive = None
            print("Meraki TV: cannot open prepared animation:", exc)

    def _advance_frames(self, dt):
        self._position = (self._position + max(0.0, dt) * self._fps) % self._count
        index = int(self._position)
        if index == self._frame_index:
            return False
        try:
            with Image.open(io.BytesIO(self._archive.read(f"{index:04d}.jpg"))) as image:
                crop = image.convert("RGB")
            if crop.size != self._mask.size:
                raise ValueError("Unexpected TV frame size")
            frame = self._base.copy()
            frame.paste(crop, self._box[:2], self._mask)
            self.frame = frame
            self._frame_index = index
            return True
        except (OSError, KeyError, ValueError, zipfile.BadZipFile) as exc:
            self._archive.close()
            self._archive = None
            print("Meraki TV: animation archive failed; trying MP4:", exc)
            return False

    def _report_error(self, message):
        self.error = message
        print("Meraki TV:", message)

    def _decode(self):
        try:
            import cv2
        except ImportError:
            self._report_error("Video reader unavailable. Add study_tv_frames.zip.")
            return
        if not os.path.isfile(self.path):
            self._report_error("TV animation missing. Add study_tv_frames.zip to assets.")
            return
        cap = None
        try:
            # Limit decoder threads if the installed OpenCV supports it.
            try:
                cap = cv2.VideoCapture(self.path, cv2.CAP_FFMPEG,
                                       [cv2.CAP_PROP_N_THREADS, 1])
            except (AttributeError, TypeError, RuntimeError):
                pass
            if cap is None or not cap.isOpened():
                if cap is not None:
                    cap.release()
                cap = cv2.VideoCapture(self.path)
            if not cap.isOpened():
                self._report_error("Cannot open TV video. Add study_tv_frames.zip.")
                return
            fps = cap.get(cv2.CAP_PROP_FPS)
            interval = 1 / (fps if 1 <= fps <= 120 else 25)
            while not self._stop.is_set():
                if not self._active.wait(0.15):
                    continue
                if self._stop.is_set():
                    break
                start = time.perf_counter()
                ok, bgr = cap.read()
                if not ok:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, bgr = cap.read()
                    if not ok:
                        self._report_error("Cannot read TV video. Add study_tv_frames.zip.")
                        return
                if bgr.shape[1::-1] != self.size:
                    bgr = cv2.resize(bgr, self.size, interpolation=cv2.INTER_AREA)
                frame = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                with self._lock:
                    self._latest = frame
                self._stop.wait(max(0, interval - (time.perf_counter() - start)))
        except Exception as exc:
            self._report_error(f"TV video reader failed: {exc}")
        finally:
            if cap is not None:
                cap.release()

    def advance(self, dt):
        if self._stop.is_set():
            return False
        if self._archive is not None:
            changed = self._advance_frames(dt)
            if self._archive is not None:
                return changed
        self._active.set()
        if self._worker is None:
            self._worker = threading.Thread(target=self._decode, daemon=True)
            self._worker.start()
        with self._lock:
            latest, self._latest = self._latest, None
        if latest is None:
            return False
        self.frame = latest
        return True

    def pause(self):
        self._active.clear()

    def close(self):
        self._stop.set()
        self._active.set()
        if self._archive is not None:
            self._archive.close()
            self._archive = None
        if self._worker is not None:
            self._worker.join(timeout=0.3)


class TimerPage:
    def __init__(self, assets_dir, scale, timer):
        self.timer = timer
        self.W=self.H=1080
        self.k=1
        self.video=LoopVideo(os.path.join(assets_dir,"study_square.mp4"),os.path.join(assets_dir,"study_square.jpg"),(1080,1080))
        font_path = asset(assets_dir, WINKLE)
        if not os.path.isfile(font_path):
            font_path = asset(assets_dir, "Winkle-Regular.ttf")
        self.font=load_winkle(font_path,132)
        self.boxes=dict(start=(540,297,710,467),reset=(713,346,866,488),skip=(867,288,1007,434),home=(237,572,375,730),white_noise=(14,751,400,835),rain=(14,846,400,935))
        self.hover_name = None
        self.dirty = True
        self.toast_text, self.toast_left, self.toast_total = None, 0.0, 1.0
        self.popup, self.popup_t = None, 0.0
        self._sprites = {}
        self._last_key = None
        self._video_error = None

    # ================= public API =================
    @property
    def playing(self):
        """The decorative TV plays whenever its window is visible."""
        return True

    def needs_redraw(self):
        return self.dirty

    def show_toast(self, text, seconds=2.4):
        self.toast_text, self.toast_left, self.toast_total = text, seconds, seconds
        self.dirty = True

    def show_popup(self, text):
        self.popup, self.popup_t = text, 0.0
        self.dirty = True

    def update(self, dt):
        if self.playing:
            if self.video.advance(dt):
                self.dirty = True
        else:
            self.video.pause()
        if self.video.error != self._video_error:
            self._video_error = self.video.error
            if self._video_error:
                self.show_toast("TV animation missing or unreadable.", 5.0)
        if self.toast_left > 0:
            self.toast_left -= dt
            self.dirty = True
        if self.popup is not None:
            self.popup_t += dt
            if self.popup_t < 0.4:                     # fade-in
                self.dirty = True
        key = (self.timer.time_text(), self.timer.phase, self.timer.running,
               self.timer.sound.current)
        if key != self._last_key:
            self._last_key = key
            self.dirty = True

    def hover(self, x, y):
        old = self.hover_name
        self.hover_name = self._hit(x, y)
        if old != self.hover_name:
            self.dirty = True
        return "hand2" if self.hover_name else "arrow"

    def click(self, x, y):
        name = self._hit(x, y)
        t = self.timer
        if name == "ok":
            self.popup = None
        elif name == "start":
            t.toggle()
        elif name == "reset":
            t.reset()
        elif name == "skip":
            t.skip()
        elif name in PILLS:
            try:
                t.toggle_sound(name)
            except SoundUnavailable as problem:
                self.show_toast(str(problem), 4.0)
        elif name == "home":
            self.hover_name = None
            return "home"
        self.dirty = True
        return None

    # ================= hit testing =================
    def _hit(self,x,y):
        if self.popup is not None:
            return "ok" if 440<=x<=640 and 955<=y<=1043 else None
        for name,(a,b,c,d) in self.boxes.items():
            if name == "home" and getattr(self, "in_modal", False):
                continue
            if a<=x<=c and b<=y<=d:return name
        if not getattr(self, "in_modal", False) and 0<=x<95 and 0<=y<105:return "home"

    def render(self):
        im=self.video.frame.copy()
        d=ImageDraw.Draw(im)
        if getattr(self, "in_modal", False):
            self._modal_art(d)
        d.rounded_rectangle((121,293,507,452),40,"#fae9e9")
        d.text((314,368),self.timer.time_text(),font=self.font,anchor="mm",fill="#423d3f")
        if self.timer.running:
            d.ellipse((585,341,669,418),"white")
            for x in (609,634):d.rectangle((x,358,x+11,401),"#444444")
        for name,box in self.boxes.items():
            if name==self.hover_name or name==self.timer.sound.current:
                d.rounded_rectangle(box,35,outline="#a63d64",width=5)
        if self.timer.phase!="study":
            d.text((315,482),self.timer.phase.replace("_"," ").title(),font=load_font(30,True),anchor="mm",fill="#543243")
        if self.toast_left>0:
            d.rectangle((0,966,1080,1080),"#fff2ef")
            d.text((540,1020),self.toast_text,font=load_font(29,True),anchor="mm",fill="#543243")
        if self.popup is not None:self._draw_popup(im)
        self.dirty=False
        return im

    def _modal_art(self, d):
        """The supplied video has its home button and photo-viewer UI baked in.
        Replace those pixels with useful timer information, not another button.
        No video re-encoding or additional assets are needed.
        """
        d.rectangle((0, 0, 1079, 107), fill="#fff4f2")
        d.text((540, 53), "50 min focus  ·  10 min break",
               font=load_font(35, True), fill="#694856", anchor="mm")
        d.rounded_rectangle((224, 561, 387, 740), radius=22,
                            fill="#fff0e6", outline="#b7c9a5", width=4)
        phase = self.timer.phase.replace("_", " ").title()
        status = "Running" if self.timer.running else "Ready"
        if self.timer.finished:
            status = "Done"
        elif not self.timer.running and self.timer.remaining < self.timer.phase_total():
            status = "Paused"
        d.ellipse((293, 584, 318, 609), fill="#89ad88" if self.timer.running else "#d8aaa8")
        d.text((305, 638), phase, font=load_font(24, True), anchor="mm", fill="#4d6551")
        d.text((305, 687), status, font=load_font(27), anchor="mm", fill="#694856")
        d.rectangle((0, 972, 1079, 1079), fill="#fff4f2")
        d.text((540, 1027), "Complete a focus session  ·  +20 points",
               font=load_font(34, True), fill="#694856", anchor="mm")

    def _sprite(self, w, h, draw_fn):
        """Draw a shape at 3x size (smooth edges), shrink it, return RGBA.
        draw_fn(draw, s): s converts mockup pixels to canvas pixels."""
        ss, k = 3, self.k
        img = Image.new("RGBA", (max(1, round(w * k * ss)), max(1, round(h * k * ss))), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(img), k * ss)
        return img.resize((max(1, round(w * k)), max(1, round(h * k))), Image.LANCZOS)

    def _draw_popup(self, frame):
        k = self.k
        a = clamp01(self.popup_t / 0.2)
        frame.paste((0, 0, 0), (0, 0), Image.new("L", frame.size, int(255 * 0.5 * a)))
        hover = self.hover_name == "ok"
        key = ("popup", self.popup, hover)
        if key not in self._sprites:
            x0, y0, x1, y1 = POPUP_BOX
            w, h = x1 - x0, y1 - y0
            ox0, oy0, ox1, oy1 = POPUP_OK

            def draw(d, s):
                d.rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=56 * s, fill=CARD + (255,),
                                    outline=NAVY + (255,), width=round(5 * s))
                font = load_font(56 * s, True)
                lines = wrap_text(self.popup, font, (w - 120) * s)
                top = (oy0 - y0) / 2 - len(lines) * 36 + 8
                for i, line in enumerate(lines):
                    d.text((w * s / 2, (top + 36 + i * 72) * s), line, font=font, fill=NAVY, anchor="mm")
                bx0, by0 = (ox0 - x0) * s, (oy0 - y0) * s
                d.rounded_rectangle([bx0, by0, bx0 + (ox1 - ox0) * s, by0 + (oy1 - oy0) * s],
                                    radius=44 * s, fill=((40, 68, 118) if hover else NAVY) + (255,))
                d.text((bx0 + (ox1 - ox0) * s / 2, by0 + (oy1 - oy0) * s / 2), "OK",
                       font=load_font(46 * s, True), fill=LIGHT, anchor="mm")

            self._sprites[key] = self._sprite(w, h, draw)
        img = self._sprites[key]
        alpha = img.getchannel("A").point(lambda v: int(v * a))
        frame.paste(img, (round(POPUP_BOX[0] * k), round(POPUP_BOX[1] * k)), alpha)
