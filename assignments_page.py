"""Square corkboard assignment tracker for Meraki's popup window.

Original user-supplied artwork is preserved. All controls are drawn onto
the 1080 x 1080 board and use the same coordinates for pointer hit testing.
The existing AssignmentTracker, CalendarMixin and points system are reused.
"""
import calendar
import os
from datetime import date, datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps
from assignment_tracker import DATE_FORMAT, AssignmentTracker
from homepage import BASE_H, load_font, wrap_text
from page_kit import PageBase, TextField, fit_text
from scrap_kit import paper, pen_x, seed_of
from due_calendar import CalendarMixin

BOARD = 1080
INK = (79, 66, 69)
MUTED = (124, 105, 104)
PINK = (224, 145, 175)
GREEN = (91, 125, 83)
URGENT = (183, 65, 73)
CARD_STYLES = ("white", "pink", "sticky")
# Exact hit regions on the supplied image.
NAME_BOX = (664, 290, 941, 350)
DUE_BOX = (768, 361, 963, 409)
NOTES_BOX = (734, 414, 966, 448)
ADD_BOX = (909, 451, 1011, 545)
CARD_HEIGHT = 181
CARD_GAP = 28


@lru_cache(maxsize=128)
def _font(path, size):
    try:
        return ImageFont.truetype(path, max(8, round(size)))
    except OSError:
        return load_font(size, True)


def parse_due(text):
    text = " ".join(text.replace("/", "-").split())
    if len(text) <= 10:
        text += " 23:59"
    datetime.strptime(text, DATE_FORMAT)
    return text


class AssignmentsPage(CalendarMixin, PageBase):
    TITLE = "Assignment Tracker"
    BACKGROUND = "assignments_bg.webp"
    LIST_TOP, LIST_BOTTOM = 555, 988
    LIST_PAD = 24
    SCROLLBAR = (231, 165, 179)

    def __init__(self, assets_dir, scale, save_file):
        self.assets_dir = assets_dir
        self.font_path = os.path.join(assets_dir, "Winkle-Regular.ttf")
        if not os.path.isfile(self.font_path):
            self.font_path = os.path.join(assets_dir, "fonts", "Winkle-Regular.ttf")
        # Home uses a 877px reference height; the new art is a square.
        # At the normal GL scale the board is exactly 1080 x 1080.
        super().__init__(assets_dir, scale * BASE_H / BOARD)
        self.W = self.H = max(1, round(BOARD * self.S))
        self.tracker = AssignmentTracker(save_file)
        self.f_title = TextField("assignment name")
        self.f_due = TextField("Choose date")
        self.f_notes = TextField("optional")
        self.fields = [self.f_title, self.f_due, self.f_notes]
        self.detail = None
        self._minute = None

    def _load_background(self, assets_dir):
        size = max(1, round(BOARD * self.S * 2))
        # Layout is specific to this artwork; use the same board in both themes.
        with Image.open(os.path.join(assets_dir, self.BACKGROUND)) as image:
            return ImageOps.fit(image.convert("RGB"), (size, size), Image.LANCZOS)

    def font(self, size):
        return _font(self.font_path, round(size * self.u))

    def body_font(self, size, bold=False):
        return load_font(round(size * self.u), bold)

    def label(self, d, x, y, text, size, color=INK, anchor="lm", body=False, bold=False):
        font = self.body_font(size, bold) if body else self.font(size)
        d.text((x*self.u, y*self.u), str(text), font=font, fill=color, anchor=anchor)

    def rounded(self, d, rect, fill, outline=None, radius=12, width=1):
        d.rounded_rectangle(self.box(*rect), radius=radius*self.u, fill=fill,
                            outline=outline, width=max(1, round(width*self.u)))

    def update(self, dt):
        super().update(dt)
        minute = datetime.now().strftime("%H:%M")  # "time left" changes every minute
        if minute != self._minute:
            self._minute = minute
            self.dirty = True

    def key(self, char, keysym):
        if self.detail is not None:
            if keysym == "Escape":
                self.detail = None
                self.dirty = True
            return
        super().key(char, keysym)

    # ---------------- actions ----------------
    def _index(self, a):
        return self.tracker.assignments.index(a)

    def _finish(self, i):
        import rewards as rw
        a = self.tracker.assignments[i]
        key = f'assign:{a.title}|{a.deadline:%Y-%m-%d %H:%M}'
        timely = a.time_left().total_seconds() >= 0
        self.tracker.toggle_done(i)
        r = self.rewards
        if not r: return
        old = r.points
        if a.done:
            r.award(key, rw.ASSIGNMENT_ON_TIME if timely else rw.ASSIGNMENT_LATE, 'assignment')
        else:
            r.revoke(key)
        self.show_toast(f'Assignment: {r.points-old:+d} pts')

    def on_click(self, name):
        if self.detail is not None:                # pop-up is open
            a = self.detail
            if name == "pop_done":
                self._finish(self._index(a))
            elif name == "pop_delete":
                self.tracker.remove(self._index(a))
                self.detail = None
                self.show_toast("Deleted")
                self.scroll(0)
            elif name in ("pop_close", "pop_bg"):
                self.detail = None
            return
        if name == "field_title":
            self.focus = self.f_title
        elif name == "field_due":
            self.choose("assignment", self.f_due.text)
        elif name == "field_notes":
            self.focus = self.f_notes
        elif name == "add":
            self.add_assignment()
        elif name.startswith("done_"):
            self._finish(int(name[5:]))
        elif name.startswith("del_"):
            self.tracker.remove(int(name[4:]))
            self.show_toast("Deleted")
            self.scroll(0)
        elif name.startswith("open_"):
            self.detail = self.tracker.assignments[int(name[5:])]

    def on_field_action(self, field, action):
        if action == "submit":
            self.add_assignment()
        elif action == "next":
            next_field = self.fields[(self.fields.index(field) + 1) % len(self.fields)]
            if next_field is self.f_due:
                self.choose("assignment", self.f_due.text)
            else:
                self.focus = next_field

    def add_assignment(self):
        title = self.f_title.text.strip()
        if not title:
            self.focus = self.f_title
            self.show_toast("Write the assignment name first")
            return
        try:
            due = parse_due(self.f_due.text)
        except ValueError:
            self.choose("assignment", self.f_due.text)
            return
        self.tracker.add(title, due, self.f_notes.text.strip())
        self.scroll_y = 0.0
        for f in self.fields:
            f.text = ""
        self.focus = None
        self.show_toast("Pinned to your board!")

    # ---------------- board rendering ----------------
    def _render_page(self):
        self.dirty = False
        self._hits = []
        canvas = self.bg.copy()
        self.canvas = canvas
        d = ImageDraw.Draw(canvas)
        count = len(self.tracker.assignments)
        rows = (count+1)//2
        estimated = rows*CARD_HEIGHT + max(0,rows-1)*CARD_GAP if count else 240
        self.content_h = estimated + self.LIST_PAD*2
        self.scroll_y = min(max(0,self.scroll_y),
                            max(0,self.content_h-(self.LIST_BOTTOM-self.LIST_TOP)))
        self.content_h = self.draw_list(d, self.LIST_TOP+self.LIST_PAD-self.scroll_y) + self.LIST_PAD*2
        # Only notes in the corkboard's lower portion can be clicked.
        self._hits = [(n, x0, max(y0,self.LIST_TOP), x1, min(y1,self.LIST_BOTTOM))
                      for n,x0,y0,x1,y1 in self._hits
                      if y1>self.LIST_TOP and y0<self.LIST_BOTTOM]
        for top, bottom in ((0,self.LIST_TOP), (self.LIST_BOTTOM,BOARD)):
            box = (0,round(top*self.u),canvas.width,round(bottom*self.u))
            canvas.paste(self.bg.crop(box), box[:2])
        self.draw_header(d)
        self._draw_board_scrollbar(d)
        self.draw_overlay(d)
        return canvas.resize((self.W,self.H), Image.LANCZOS)

    def scroll(self, steps):
        if self.picker is not None or self.detail is not None:
            return
        view = self.LIST_BOTTOM-self.LIST_TOP
        maximum = max(0, self.content_h-view)
        self.scroll_y = min(max(self.scroll_y+steps*78,0),maximum)
        self.dirty = True

    def _draw_board_scrollbar(self, d):
        view = self.LIST_BOTTOM-self.LIST_TOP
        if self.content_h <= view:
            return
        h = max(55,view*view/self.content_h)
        top = self.LIST_TOP+(view-h)*self.scroll_y/(self.content_h-view)
        self.rounded(d,(1000,top,1010,top+h),self.SCROLLBAR,radius=5)

    def draw_header(self, d):
        # The title, shelf, labels and star button are baked into the user's
        # artwork. Only live information and the form contents are overlaid.
        remaining = sum(not a.done for a in self.tracker.assignments)
        num = str(remaining)
        size = 54 if len(num)<4 else 38
        self.label(d,240,451,num,size,(149,83,111),"mm")
        self._draw_form_field(d,"field_title",self.f_title,NAME_BOX,36,
                              fill=(227,233,234),outline=(165,177,179),radius=28)
        self._draw_form_field(d,"field_due",self.f_due,DUE_BOX,23,
                              fill=(249,246,246),outline=(224,207,215),radius=12)
        self._draw_form_field(d,"field_notes",self.f_notes,NOTES_BOX,28,
                              fill=(252,247,249),outline=(231,215,222),radius=9)
        # Star is already part of the artwork; the whole star is clickable.
        self.add_hit("add",*ADD_BOX)

    def _draw_form_field(self,d,name,field,rect,size,fill,outline,radius):
        x0,y0,x1,y1=rect
        focused=self.focus is field
        hot=self.hover_name==name
        edge=PINK if focused or hot else outline
        # The name field specifically covers the old printed placeholder.
        self.rounded(d,rect,fill,edge,radius=radius,width=2 if focused else 1.4)
        font=self.body_font(size) if name=="field_due" else self.font(size)
        padding=13
        room=(x1-x0-2*padding)*self.u
        if name=="field_title" and field.text and not focused:
            for smaller in range(size,23,-2):
                font=self.font(smaller)
                if font.getlength(field.text)<=room:
                    break
        text=field.text
        if not text:
            text=field.placeholder
            color=(143,146,148) if name=="field_title" else MUTED
        else:
            color=INK
        if focused:
            while text and font.getlength(text)>room-4*self.u:
                text=text[1:]
        else:
            text=fit_text(text,font,room)
        x=(x0+padding)*self.u
        y=(y0+y1)/2*self.u
        d.text((x,y),text,font=font,fill=color,anchor="lm")
        if focused and self._blink:
            end=x+(font.getlength(text) if field.text else 0)+2*self.u
            d.line((end,y-12*self.u,end,y+12*self.u),fill=(148,83,112),width=max(1,round(2*self.u)))
        # Include the printed due/notes labels in their click target.
        self.add_hit(name,644 if name!="field_title" else x0,y0,x1,y1)

    def _pin(self,d,x,y,color):
        d.ellipse(self.box(x-9,y-7,x+11,y+12),fill=(147,111,85))
        d.ellipse(self.box(x-10,y-10,x+10,y+10),fill=color,outline=(148,102,108),width=max(1,round(self.u)))
        d.ellipse(self.box(x-6,y-7,x-1,y-2),fill=(255,247,245))

    def draw_list(self,d,y):
        items=self.tracker.sorted_list()
        if not items:
            x0,x1=355,725
            top=self.LIST_TOP+108
            paper(self.canvas,x0,top,x1,top+143,self.u,"sticky",seed=10)
            self._pin(d,540,top+9,(224,139,168))
            self.label(d,540,top+61,"No assignments yet!",31,INK,"mm")
            self.label(d,540,top+105,"Add one on the note above.",20,MUTED,"mm",body=True)
            return 240
        rows=(len(items)+1)//2
        for pos,a in enumerate(items):
            top=y+(pos//2)*(CARD_HEIGHT+CARD_GAP)
            if top+CARD_HEIGHT+10<self.LIST_TOP or top-10>self.LIST_BOTTOM:
                continue
            x0=90+(pos%2)*458
            x1=x0+420
            self._draw_card(d,a,x0,top,x1,top+CARD_HEIGHT)
        return rows*CARD_HEIGHT+max(0,rows-1)*CARD_GAP

    def _draw_card(self,d,a,x0,y0,x1,y1):
        i=self._index(a)
        style=CARD_STYLES[i%len(CARD_STYLES)]
        color=((222,139,169),(170,194,130),(148,183,211))[i%3]
        paper(self.canvas,x0,y0,x1,y1,self.u,style,seed=seed_of(a.title),line_gap=30)
        self._pin(d,(x0+x1)/2,y0+10,color)
        self.add_hit(f"open_{i}",x0,y0,x1,y1)
        cx,cy=x0+32,y0+43
        hot=self.hover_name==f"done_{i}"
        self.rounded(d,(cx-13,cy-13,cx+13,cy+13),
                     (135,169,112) if a.done else (255,247,242) if hot else (255,253,248),
                     (105,133,91) if a.done else (150,114,124),radius=6,width=2)
        if a.done:
            d.line(( (cx-7)*self.u,cy*self.u,(cx-1)*self.u,(cy+6)*self.u,
                    (cx+8)*self.u,(cy-7)*self.u ), fill=(255,255,255), width=max(2,round(3*self.u)),joint="curve")
        self.add_hit(f"done_{i}",cx-23,cy-23,cx+23,cy+23)
        font=self.font(32)
        title=fit_text(a.title,font,(x1-x0-106)*self.u)
        tx=x0+57
        d.text((tx*self.u,cy*self.u),title,font=font,fill=MUTED if a.done else INK,anchor="lm")
        if a.done:
            d.line((tx*self.u,cy*self.u,tx*self.u+font.getlength(title),cy*self.u),
                   fill=(151,125,127),width=max(1,round(2*self.u)))
        pen_x(d,x1-24,cy,self.u,hot=self.hover_name==f"del_{i}",r=10)
        self.add_hit(f"del_{i}",x1-46,cy-21,x1-5,cy+21)
        self.label(d,x0+25,y0+83,a.deadline.strftime("Due %d %b %Y  ·  %H:%M"),22,INK,body=True)
        left="Completed" if a.done else a.time_left_text()
        color=GREEN if a.done else URGENT if a.is_urgent() or left=="Overdue!" else (124,82,105)
        self.label(d,x0+25,y0+117,left,23,color)
        if a.description:
            f=self.body_font(19)
            text=fit_text(a.description,f,(x1-x0-50)*self.u)
            self.label(d,x0+25,y0+151,text,19,MUTED,body=True)
        elif self.hover_name==f"open_{i}":
            self.label(d,x0+25,y0+151,"Open details",19,MUTED,body=True)

    # ---------------- centered calendar + assignment detail ----------------
    def _overlay_base(self, d, background_hit, panel_hit, rect):
        self.canvas.paste((45,28,31),(0,0),Image.new("L",self.canvas.size,95))
        self._hits=[]
        self.add_hit(background_hit,0,0,BOARD,BOARD)
        self.add_hit(panel_hit,*rect)
        x0,y0,x1,y1=rect
        self.rounded(d,(x0+7,y0+9,x1+7,y1+9),(121,91,86),radius=25)
        self.rounded(d,rect,(255,251,246),(222,157,176),radius=25,width=3)

    def _button(self,d,name,rect,text,primary=False):
        hot=self.hover_name==name
        fill=(193,117,146) if primary and hot else (215,139,166) if primary else (250,221,230) if hot else (255,238,240)
        self.rounded(d,rect,fill,(220,159,177),radius=13,width=1.5)
        x0,y0,x1,y1=rect
        if text in ("<",">","×","-","+"):
            # The decorative Winkle font does not contain every symbol.
            self.label(d,(x0+x1)/2,(y0+y1)/2,text,29,(255,255,255) if primary else INK,"mm",body=True,bold=True)
        else:
            self.label(d,(x0+x1)/2,(y0+y1)/2,text,25,(255,255,255) if primary else INK,"mm")
        self.add_hit(name,*rect)

    def draw_overlay(self,d):
        if self.picker is not None:
            self._draw_calendar(d)
        elif self.detail is not None:
            self._draw_details(d)

    def _draw_calendar(self,d):
        self._overlay_base(d,"outside","panel",(225,142,855,938))
        self.label(d,540,190,"Choose the due date",35,(154,79,111),"mm")
        self._button(d,"prev",(263,231,318,281),"<")
        self._button(d,"next",(762,231,817,281),">")
        self.label(d,540,256,self.month.strftime("%B %Y"),32,INK,"mm")
        x0=291
        for i,day in enumerate(("M","T","W","T","F","S","S")):
            self.label(d,x0+i*83,320,day,23,MUTED,"mm")
        for r,week in enumerate(calendar.Calendar().monthdayscalendar(self.month.year,self.month.month)):
            for c,num in enumerate(week):
                if not num: continue
                x=x0+83*c; y=369+55*r
                selected=self.month.replace(day=num)==self.selected
                today=self.month.replace(day=num)==date.today()
                name=f"day:{num}"
                hot=self.hover_name==name
                rect=(x-32,y-23,x+32,y+23)
                if selected or today or hot:
                    self.rounded(d,rect,(215,139,166) if selected else (255,230,235) if hot else (252,240,204),radius=13)
                self.label(d,x,y,str(num),24,(255,255,255) if selected else INK,"mm")
                self.add_hit(name,*rect)
        self.label(d,540,715,self.selected.strftime("%d %B %Y"),30,INK,"mm")
        # Preserve the shared CalendarMixin's hour/minute controls and keys.
        self.label(d,382,759,"Hour",20,MUTED,"mm")
        self.label(d,698,759,"Minute",20,MUTED,"mm")
        for x,key,val in ((382,"h",self.hour),(698,"m",self.minute)):
            self._button(d,key+"-",(x-106,779,x-58,827),"-")
            self.label(d,x,803,f"{val:02}",35,INK,"mm")
            self._button(d,key+"+",(x+58,779,x+106,827),"+")
        for key,label,x in (("today","Today",253),("clear","Clear",402),("cancel","Cancel",551),("apply","Apply",700)):
            self._button(d,key,(x,861,x+126,913),label,primary=key=="apply")

    def _draw_details(self,d):
        a=self.detail
        if a not in self.tracker.assignments:
            self.detail=None
            return
        self._overlay_base(d,"pop_bg","pop_panel",(220,205,860,875))
        self.label(d,260,253,"Assignment details",33,(154,79,111))
        self._button(d,"pop_close",(786,226,836,276),"×")
        title_font=self.font(34)
        lines=wrap_text(a.title,title_font,555*self.u)[:3] or [""]
        y=315
        for line in lines:
            self.label(d,260,y,fit_text(line,title_font,555*self.u),34)
            y+=43
        y=max(y+17,420)
        self.label(d,260,y,"Due date",24,MUTED)
        self.label(d,260,y+37,a.deadline.strftime("%d %B %Y  ·  %H:%M"),25,INK,body=True,bold=True)
        self.label(d,260,y+86,"Completed" if a.done else a.time_left_text(),28,
                   GREEN if a.done else URGENT if a.is_urgent() or a.time_left_text()=="Overdue!" else INK)
        self.label(d,260,y+145,"Notes",25,MUTED)
        note_font=self.body_font(24)
        lines=wrap_text(a.description,note_font,550*self.u)[:4] if a.description else ["No notes"]
        for j,line in enumerate(lines):
            if y+184+j*31>770: break
            self.label(d,260,y+184+j*31,fit_text(line,note_font,550*self.u),24,INK,body=True)
        self._button(d,"pop_done",(260,792,548,851),"Mark incomplete" if a.done else "Mark complete",primary=True)
        self._button(d,"pop_delete",(573,792,820,851),"Delete")
