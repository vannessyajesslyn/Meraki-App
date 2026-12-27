"""Meraki - a cozy study companion.

Run:  python main.py

Tech stack: Python 3 + tkinter (window and mouse events), Pillow (drawing and
animation), opencv-python (plays the TV video) and pygame (loops the
white-noise / rain mp3s).

controller.py decides which page is showing and what each click does; the
pages (homepage.py, timer_page.py, assignments_page.py,
projects_page.py) draw every frame. This file only shows
those frames in a window and passes the mouse to the controller.
"""
import os
import sys
import time
import tkinter as tk

from PIL import ImageTk, Image

from controller import AppController
from homepage import BASE_H

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
SETTINGS_FILE = os.path.join(HERE, "settings.json")
STATS_FILE = os.path.join(HERE, "study_stats.json")
FRAME_MS = 15


class MerakiApp:
    def __init__(self, root):
        self.root = root
        root.title("Meraki")
        self.full = False
        self.view = None
        factor = min(1, (root.winfo_screenwidth()-50)/1920, (root.winfo_screenheight()-110)/1080)
        root.geometry(f"{int(1920*factor)}x{int(1080*factor)}")
        root.minsize(480,270)
        root.bind("<F11>", self.toggle)
        root.bind("<Alt-Return>", self.toggle)
        root.bind("<Escape>", self.escape)

        scale = 1080 / BASE_H
        self.app = AppController(ASSETS, scale, SETTINGS_FILE, STATS_FILE)

        self.canvas = tk.Canvas(root, width=self.app.W, height=self.app.H,
                                highlightthickness=0, bd=0, bg="black")
        self.canvas.pack(fill="both", expand=True)
        self.canvas.configure(bg="#302b3c")
        self.canvas.bind("<Configure>", lambda e: setattr(self, "view", None))
        self.image_id = self.canvas.create_image(0, 0, anchor="nw")
        self.canvas.bind("<Button-1>", self.on_click)
        self.canvas.bind("<Motion>", self.on_motion)
        root.bind("<Key>", self.on_key)                      # typing in the text boxes
        root.bind("<MouseWheel>", self.on_wheel)             # Windows / macOS scrolling
        root.bind("<Button-4>", lambda e: self.app.scroll(-1))   # Linux scroll up
        root.bind("<Button-5>", lambda e: self.app.scroll(1))    # Linux scroll down

        self.photo = None
        self.last = time.perf_counter()
        self.tick()

    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.last, 0.1)
        self.last = now
        self.app.update(dt)
        page = self.app.page
        if self.app.needs_redraw() or not self.view or self.view[0] is not page:
            frame = self.app.render()
            w,h = self.canvas.winfo_width(), self.canvas.winfo_height()
            k = min(w/frame.width,h/frame.height)
            a,b = max(1,round(frame.width*k)),max(1,round(frame.height*k))
            x,y = (w-a)//2,(h-b)//2
            self.view = page,x,y,a,b,frame.width,frame.height
            if frame.size != (a,b):
                frame = frame.resize((a,b),Image.Resampling.BILINEAR)
            self.photo = ImageTk.PhotoImage(frame)
            self.canvas.coords(self.image_id,x,y)
            self.canvas.itemconfig(self.image_id,image=self.photo)
        self.root.after(FRAME_MS,self.tick)

    def toggle(self,event):
        self.full = not self.full
        self.root.attributes("-fullscreen",self.full)
        return "break"

    def escape(self,event):
        return self.toggle(event) if self.full else self.on_key(event)

    def point(self,event):
        if self.view and self.view[0] is self.app.page:
            _,x,y,a,b,w,h = self.view
            if x <= event.x < x+a and y <= event.y < y+b:
                return int((event.x-x)*w/a), int((event.y-y)*h/b)
        return (-1,-1)

    def on_motion(self,event):
        self.canvas.config(cursor=self.app.hover(*self.point(event)))

    def on_click(self,event):
        point = self.point(event)
        if point[0] >= 0:
            self.app.click(*point)

    def on_key(self, event):
        self.app.key(event.char, event.keysym)
        return "break"                                   # stop Tab from moving tkinter focus

    def on_wheel(self, event):
        if event.delta:
            self.app.scroll(-1 if event.delta > 0 else 1)


if __name__ == "__main__":
    if sys.platform.startswith("win"):
        try:                                   # sharper window on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    app_root = tk.Tk()
    MerakiApp(app_root)
    app_root.mainloop()
