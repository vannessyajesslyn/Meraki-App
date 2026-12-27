"""Which page is showing and what every click does.

main.py (tkinter) and make_preview.py (video) both drive the app through
this one class, so they behave exactly the same:

    app = AppController("assets", scale, "settings.json", "study_stats.json")
    app.update(dt)            # every frame
    image = app.render()      # PIL image of the current page
    app.click(x, y)           # clicks / hover are passed to the current page
    cursor = app.hover(x, y)

The study timer and the points (rewards.py) live here, not inside a page, so
a running countdown keeps going and points keep counting on every page.
"""
import os
import shutil

from PIL import Image, ImageOps

import rewards as rw
import study_timer as st
import themes
from assignments_page import AssignmentsPage
from homepage import HomePage, clamp01, ease_in_out
from projects_page import ProjectsPage
from themes_page import ThemesPage
from sound import AmbientPlayer
from storage import load_json, save_json
from timer_page import TimerPage
from modal_window import ModalWindow, TITLES

# pages that don't exist yet: the click just shows a small message
COMING_SOON = {}
# homepage click -> page that opens
OPENS = {"timer": "timer", "assignments": "assignments", "projects": "projects",
         "user": "themes"}
PHASE_MESSAGE = {
    "study": "Focus time. You've got this!",
    "break": "Time for a small break.",
    "long_break": "Long break time. You deserve it!",
}
FADE_SECONDS = 0.28
MAX_PHOTOS = 10
PHOTO_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")


class AppController:
    def __init__(self, assets_dir, scale, settings_file, stats_file, sound=None,
                 assignments_file=None, projects_file=None, rewards_file=None):
        self.settings_file = settings_file
        self.settings = load_json(settings_file, {})
        first_time = not self.settings.get("tutorial_done", False)
        # assignments.json / projects.json / rewards.json / my_photos/ sit next to settings.json
        self.data_dir = os.path.dirname(os.path.abspath(settings_file))
        self.photo_dir = os.path.join(self.data_dir, "my_photos")

        self.rewards = rw.Rewards(rewards_file or os.path.join(self.data_dir, "rewards.json"))
        self.timer = st.StudyTimer(save_file=stats_file,
                                   sound=sound if sound is not None else AmbientPlayer())
        self._sessions_seen = self.timer.sessions_today
        self._sessions_in_set = 0                     # focus sessions finished in this pomodoro

        self.assets_dir, self.scale = assets_dir, scale
        self.assignments_file = assignments_file or os.path.join(self.data_dir, "assignments.json")
        self.projects_file = projects_file or os.path.join(self.data_dir, "projects.json")
        themes.set_active(self.rewards.theme)          # pictures come from the theme in use
        self._build_pages(show_tutorial=first_time)
        self.current = "home"
        self.W, self.H = self.home.W, self.home.H

        self._last_frame = None
        self._fade_from = None
        self._fade_t = 0.0
        self.modal = None

    def _build_pages(self, show_tutorial=False):
        """(Re)load every page. Called at start and when a new theme is chosen."""
        a, s = self.assets_dir, self.scale
        if hasattr(self, "home"):
            self.home.close_video()
        if hasattr(self, "timer_page"):
            self.timer_page.video.close()
        self.home = HomePage(a, s, show_tutorial=show_tutorial)
        self.timer_page = TimerPage(a, s, self.timer)
        self.assignments_page = AssignmentsPage(a, s, self.assignments_file)
        self.projects_page = ProjectsPage(a, s, self.projects_file)
        self.themes_page = ThemesPage(a, s)
        for page in (self.assignments_page, self.projects_page, self.themes_page):
            page.rewards = self.rewards
        self.pages = {"home": self.home, "timer": self.timer_page,
                      "assignments": self.assignments_page, "projects": self.projects_page,
                      "themes": self.themes_page}
        self._load_photos()

    def apply_theme(self, theme_id):
        """Switch the whole app to another (unlocked) theme."""
        if not self.rewards.owns(theme_id):
            return
        self.rewards.use_theme(theme_id)
        themes.set_active(theme_id)
        current = self.current
        self._build_pages()
        self.home.skip_intro()                         # no intro animation again
        self.home.update(0)
        self.home.hover_name = None
        self.current = current
        self._set_modal()
        self._fade_from, self._fade_t = None, 0.0
        self.page.show_toast(f"Now using {themes.BY_ID[theme_id]['name']}!")

    @property
    def page(self):
        return self.pages[self.current]

    # ---------------- every frame ----------------
    def update(self, dt, timer_dt=None):
        """timer_dt=None: the countdown follows the real clock (the app).
        A number of seconds: advance it by exactly that much (used for videos/tests)."""
        events = self.timer.update() if timer_dt is None else self.timer.tick(timer_dt)
        for event in events:
            self._on_timer_event(event)
        self._reward_sessions()
        self.home.set_badge(*self.rewards.badge())     # redraws only if it changed
        # Keep the room's video, slideshow and other animation alive even
        # while a child window is open. The timer itself is updated above.
        self.home.update(dt)
        if self.current != "home":
            self.page.update(dt)
        if self._fade_from is not None:
            self._fade_t += dt
            if self._fade_t >= FADE_SECONDS:
                self._fade_from = None

    def _set_modal(self):
        self.modal = None
        if self.current != "home":
            self.modal = ModalWindow((self.W, self.H), (self.page.W, self.page.H),
                                     TITLES.get(self.current, self.current.title()))
            # List pages only draw their old home button in standalone mode.
            self.page.in_modal = True
            self.page.dirty = True

    def needs_redraw(self):
        return (self.home.needs_redraw() or self.page.needs_redraw()
                or (self.modal is not None and self.modal.dirty)
                or self._fade_from is not None)

    def render(self):
        frame = (self.modal.render(self.home, self.page) if self.modal is not None
                 else self.home.render())
        if self._fade_from is not None and self._fade_from.size == frame.size:
            frame = Image.blend(self._fade_from, frame, ease_in_out(clamp01(self._fade_t / FADE_SECONDS)))
        self._last_frame = frame
        return frame

    # ---------------- mouse and keyboard ----------------
    def hover(self, x, y):
        if self.modal is None:
            return self.home.hover(x, y)
        closing = self.modal.hover(x, y)
        point = self.modal.page_point(x, y)
        if point is None:
            # Don't leave a control highlighted when the pointer moves away.
            if self.page.hover_name is not None:
                self.page.hover_name = None
                self.page.dirty = True
            return "hand2" if closing else "arrow"
        return self.page.hover(*point)

    def key(self, char, keysym):
        """Escape closes a nested calendar/details first, then the page."""
        if keysym == "Escape" and self.modal is not None:
            if getattr(self.page, "picker", None) is not None:
                self.page.key(char, keysym)
            elif getattr(self.page, "detail", None) is not None:
                self.page.key(char, keysym)
            elif getattr(self.page, "focus", None) is not None:
                self.page.key(char, keysym)
            elif getattr(self.page, "popup", None) is not None:
                self.page.popup = None
                self.page.dirty = True
            else:
                self.goto("home")
            return
        if hasattr(self.page, "key"):
            self.page.key(char, keysym)

    def scroll(self, steps):
        if hasattr(self.page, "scroll"):
            self.page.scroll(steps)

    def click(self, x, y):
        """Modal windows block clicks on the animated room."""
        if self.modal is not None:
            if self.modal.is_close(x, y):
                self.goto("home")
                return "home"
            point = self.modal.page_point(x, y)
            if point is None:
                return None
            x, y = point
        action = self.page.click(x, y)
        if self.current == "home":
            if action in OPENS:
                self.goto(OPENS[action])
            elif action == "tutorial_done":
                self.settings["tutorial_done"] = True
                save_json(self.settings_file, self.settings)
            elif action == "rewards":
                self.home.show_toast(self.rewards.summary(), 3.5)
            elif action in COMING_SOON:
                self.home.show_toast(COMING_SOON[action])
        elif action == "home":
            self.goto("home")
        elif action and action.startswith("theme:"):
            self.apply_theme(action[6:])
        return action

    def right_click(self, x, y):
        """Right-click on the photo frame removes the photos."""
        if self.current == "home" and self.home.hotspot_at(x, y) == "photo" and self.home.photos:
            self.clear_photos()
            self.home.show_toast("Photos removed. Click the frame to add new ones.", 3.0)

    def goto(self, name):
        if name == self.current:
            return
        old = self.page
        if self.current == "timer":
            self.timer_page.video.pause()
        if hasattr(old, "focus"):
            old.focus = None
        if hasattr(old, "picker"):
            old.picker = None
        if hasattr(old, "detail"):
            old.detail = None
        old.hover_name = None
        self._fade_from, self._fade_t = None, 0.0
        self.current = name
        self.home.hover_name = None
        self.home.dirty = True
        self.page.hover_name = None
        self.page.dirty = True
        self._set_modal()

    # ---------------- photo frame ----------------
    def add_photos(self, paths):
        """Copy the chosen pictures into my_photos/ (so they stay even if the
        originals move) and show them in the frame. Returns how many worked."""
        paths = [p for p in paths if p.lower().endswith(PHOTO_EXTS)][:MAX_PHOTOS]
        if not paths:
            return 0
        if os.path.isdir(self.photo_dir):
            shutil.rmtree(self.photo_dir)              # a new choice replaces the old photos
        os.makedirs(self.photo_dir, exist_ok=True)
        saved = []
        for i, path in enumerate(paths):
            try:
                im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
            except OSError:
                continue                               # not a picture Pillow can read
            im.thumbnail((900, 900))                   # small copy: loads fast
            name = f"photo_{i + 1}.jpg"
            im.save(os.path.join(self.photo_dir, name), quality=90)
            saved.append(name)
        self.settings["photos"] = saved
        save_json(self.settings_file, self.settings)
        self._load_photos()
        if saved:
            self.home.show_toast("Photo added!" if len(saved) == 1 else f"{len(saved)} photos added!")
        else:
            self.home.show_toast("Couldn't open that picture. Try a JPG or PNG.", 3.0)
        return len(saved)

    def clear_photos(self):
        self.settings["photos"] = []
        save_json(self.settings_file, self.settings)
        shutil.rmtree(self.photo_dir, ignore_errors=True)
        self._load_photos()

    def _load_photos(self):
        images = []
        for name in self.settings.get("photos", []):
            try:
                images.append(Image.open(os.path.join(self.photo_dir, name)).convert("RGB"))
            except OSError:
                pass                                   # file deleted by hand -> skip it
        self.home.set_photos(images)

    # ---------------- study timer events + points ----------------
    def _reward_sessions(self):
        """A finished 50-minute focus session gives points (skipped ones don't)."""
        done = self.timer.sessions_today
        if done > self._sessions_seen:
            got = 0
            for n in range(self._sessions_seen + 1, done + 1):
                got += self.rewards.award(f"session:{self.rewards.today()}:{n}",
                                          rw.SESSION_POINTS, "focus session")
                self._sessions_in_set += 1
            self._sessions_seen = done
            if got:
                extra = f" {self.rewards.last_message}" if self.rewards.last_message else ""
                self.page.show_toast(f"Focus session done! +{got} pts{extra}", 3.5)
        elif done < self._sessions_seen:               # a new day started: counter reset
            self._sessions_seen = done

    def _on_timer_event(self, event):
        kind, value = event
        if kind == st.PHASE_CHANGED:
            self.page.show_toast(PHASE_MESSAGE[value])
        elif kind in (st.OVERWORK, st.SET_DONE):
            if kind == st.SET_DONE:
                if self._sessions_in_set >= 2:         # both sessions really finished
                    got = self.rewards.award(
                        f"pomodoro:{self.rewards.today()}:{self.timer.sessions_today}",
                        rw.POMODORO_BONUS, "whole pomodoro")
                    if got:
                        value = f"{value} +{got} pts"
                self._sessions_in_set = 0
            self.timer_page.show_popup(value)           # waits on the timer page until OK
            if self.current != "timer":
                self.home.show_toast(value, 4.0)
