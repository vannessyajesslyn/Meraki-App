"""Square, scrapbook Project Manager popup using the supplied Meraki artwork.

The existing ProjectManager, project JSON format, CalendarMixin and points
keys remain unchanged. All UI coordinates are in the original 1080px artwork.
"""
import calendar
import os
from datetime import date, datetime
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps
from homepage import BASE_H, load_font
from page_kit import PageBase, TextField, fit_text
from project_manager import ProjectManager
from due_calendar import CalendarMixin

BOARD = 1080
INK = (69, 75, 80)
MUTED = (94, 112, 119)
PINK = (224, 117, 170)
GREEN = (104, 143, 72)
CREAM = (255, 253, 242)
BLUE_EDGE = (110, 197, 232)
CARD_HEIGHT, CARD_GAP = 192, 15
GRID_X = (130, 550)
GRID_WIDTH = 400
VISIBLE_TASKS = 2
# Winkle's supplied font lacks several punctuation glyphs (% / & etc.).
WINKLE_GLYPHS = set(" !'*+,-.0123456789:;?ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")


@lru_cache(maxsize=96)
def _fallback_font(size, bold=False, cjk=False):
    names = []
    if cjk:
        names += ["msyh.ttc", r"C:\Windows\Fonts\msyh.ttc",
                  r"C:\Windows\Fonts\mingliu.ttc", "NotoSansCJK-Regular.ttc"]
    names += (["arialbd.ttf", r"C:\Windows\Fonts\arialbd.ttf", "DejaVuSans-Bold.ttf"]
              if bold else ["arial.ttf", r"C:\Windows\Fonts\arial.ttf", "DejaVuSans.ttf"])
    for name in names:
        try:
            return ImageFont.truetype(name,max(8,round(size)))
        except OSError:
            pass
    return load_font(size,bold)


@lru_cache(maxsize=96)
def _font(path, size, bold=False):
    try:
        return ImageFont.truetype(path, max(8, round(size)))
    except OSError:
        return load_font(size, bold)


@lru_cache(maxsize=40)
def _gradient_surface(w, h, r, top, middle, bottom):
    """Cached UI skin, not a resized or edited copy of the artwork."""
    layer = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(layer)
    for y in range(h):
        f = y / max(1, h-1)
        a, b, t = (top, middle, f*2) if f <= .5 else (middle, bottom, 2*f-1)
        color = tuple(round(x+(z-x)*t) for x,z in zip(a,b))
        d.line((0,y,w-1,y), fill=color)
    mask = Image.new("L", (w,h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),
                                          radius=min(r,w//2,h//2), fill=255)
    return layer, mask


class ProjectsPage(CalendarMixin, PageBase):
    TITLE = "Project Manager"
    BACKGROUND = "projects_board.webp"
    LIST_TOP, LIST_BOTTOM = 530, 952
    SCROLLBAR = (177, 201, 112)
    TOAST = ((255,244,250),(224,153,183),(103,65,80))

    def __init__(self, assets_dir, scale, save_file):
        self.assets_dir = assets_dir
        self.font_path = os.path.join(assets_dir, "Winkle-Regular.ttf")
        if not os.path.isfile(self.font_path):
            self.font_path = os.path.join(assets_dir, "fonts", "Winkle-Regular.ttf")
        super().__init__(assets_dir, scale * BASE_H / BOARD)
        self.W = self.H = max(1, round(BOARD*self.S))
        self.manager = ProjectManager(save_file)
        self.f_project = TextField("Project name")
        self.f_first = TextField("Type a small step")
        self.f_task = TextField("Type to add a subtask")
        self.open_index = 0 if self.manager.projects else None
        self.pending_due = ""
        self.picker = None
        self.detail = None  # delete confirmation; also handled by controller Escape
        self.task_offset = 0

    def _load_background(self, assets_dir):
        size = max(1, round(BOARD*self.S*2))
        with Image.open(os.path.join(assets_dir,self.BACKGROUND)) as im:
            return ImageOps.fit(im.convert("RGB"),(size,size),Image.Resampling.LANCZOS)

    def font(self,size,bold=False):
        return _font(self.font_path,round(size*self.u),bold)

    def text_font(self,text,size,bold=False,body=False):
        if body or any(c not in WINKLE_GLYPHS for c in text):
            return _fallback_font(round(size*self.u),bold,any(ord(c)>0x2FFF for c in text))
        return self.font(size,bold)

    def label(self,d,x,y,text,size,color=INK,anchor="lm",max_w=None,body=False,bold=False):
        text = str(text)
        f = self.text_font(text,size,bold,body)
        if max_w is not None:
            text = fit_text(text,f,max_w*self.u)
        d.text((x*self.u,y*self.u),text,font=f,fill=color,anchor=anchor)
        return f.getlength(text)/self.u

    def rounded(self,d,rect,fill,outline=None,radius=12,width=1):
        d.rounded_rectangle(self.box(*rect),radius=radius*self.u,fill=fill,
                            outline=outline,width=max(1,round(width*self.u)))

    def gradient(self,d,rect,colors,radius=18,outline=None,width=1):
        x0,y0,x1,y1=map(round,self.box(*rect))
        layer,mask=_gradient_surface(max(1,x1-x0),max(1,y1-y0),
                                     round(radius*self.u),*colors)
        self.canvas.paste(layer,(x0,y0),mask)
        if outline:
            self.rounded(d,rect,None,outline,radius,width)

    def button(self,d,name,rect,text,primary=False,green=False,size=25):
        hot=self.hover_name==name
        if green:
            colors=((236,249,192),(215,233,150),(198,221,118))
            edge=(157,184,88)
        elif primary:
            colors=((255,219,236),(247,175,211),(237,139,189))
            edge=(218,119,168)
        else:
            colors=((255,255,255),(240,249,252),(220,235,240))
            edge=(163,193,207)
        if hot:
            colors=(colors[1],colors[2],colors[1])
        self.gradient(d,rect,colors,radius=(rect[3]-rect[1])/2,outline=edge,width=1.5)
        x0,y0,x1,y1=rect
        self.label(d,(x0+x1)/2,(y0+y1)/2,text,size,INK,"mm",
                   max_w=x1-x0-12,body=text in ("<",">","×","-","+"),bold=True)
        self.add_hit(name,*rect)

    def input_field(self,d,name,field,rect,size=23,fill=(247,253,255)):
        x0,y0,x1,y1=rect
        active=self.focus is field
        self.rounded(d,rect,fill,PINK if active else (152,201,220),radius=13,width=2 if active else 1)
        shown=field.text or field.placeholder
        f=self.text_font(shown,size)
        maxw=(x1-x0-20)*self.u
        if field.text and active:
            while shown and f.getlength(shown)>maxw-3*self.u:
                shown=shown[1:]
        else:
            shown=fit_text(shown,f,maxw)
        d.text(((x0+10)*self.u,(y0+y1)/2*self.u),shown,font=f,
               fill=INK if field.text else MUTED,anchor="lm")
        if active and self._blink:
            end=(x0+10)*self.u+(f.getlength(shown) if field.text else 0)
            cy=(y0+y1)/2*self.u
            d.line((end+1.5*self.u,cy-11*self.u,end+1.5*self.u,cy+11*self.u),
                   fill=PINK,width=max(1,round(2*self.u)))
        self.add_hit(name,*rect)

    def check(self,d,name,cx,cy,done,size=24):
        r=size/2
        self.rounded(d,(cx-r,cy-r,cx+r,cy+r),(247,175,211) if done else (248,253,255),
                     PINK,radius=3,width=2.5)
        if done:
            points=((cx-r*.55,cy),(cx-r*.12,cy+r*.43),(cx+r*.63,cy-r*.55))
            d.line([(x*self.u,y*self.u) for x,y in points],fill=(255,255,255),
                   width=max(2,round(3*self.u)),joint="curve")
        self.add_hit(name,cx-r-5,cy-r-5,cx+r+5,cy+r+5)

    def task_text(self,d,task,x,y,max_w,size=23):
        w=self.label(d,x,y,task["name"],size,MUTED if task["done"] else INK,
                     max_w=max_w)
        if task["done"]:
            d.line((x*self.u,y*self.u,(x+w)*self.u,y*self.u),
                   fill=(115,149,141),width=max(1,round(2*self.u)))

    def x_button(self,d,name,cx,cy,r=13):
        hot=self.hover_name==name
        d.ellipse(self.box(cx-r,cy-r,cx+r,cy+r),
                  fill=(242,177,203) if hot else (250,236,144),
                  outline=(230,201,106),width=max(1,round(self.u)))
        a=r*.42
        d.line(self.box(cx-a,cy-a,cx+a,cy+a),fill=(255,255,255),width=max(2,round(2.8*self.u)))
        d.line(self.box(cx-a,cy+a,cx+a,cy-a),fill=(255,255,255),width=max(2,round(2.8*self.u)))
        self.add_hit(name,cx-r-4,cy-r-4,cx+r+4,cy+r+4)

    def progress(self,d,rect,fraction,pct_x,cy,size=24):
        x0,y0,x1,y1=rect
        frac=max(0,min(1,fraction))
        self.rounded(d,rect,(255,255,252),(190,215,222),radius=4)
        end=x0+(x1-x0)*frac
        if frac>0:
            d.rectangle(self.box(x0+1,y0+1,max(x0+1,end-1),y1-1),
                        fill=(255,241,162))
            # Peach/pink polka dots, within the completed part only.
            for yy in range(int(y0+6),int(y1-3),15):
                for xx in range(int(x0+8+((yy-int(y0+6))//15%2)*9),int(end-4),20):
                    d.ellipse(self.box(xx-3,yy-3,xx+3,yy+3),fill=(239,179,176))
        self.label(d,pct_x,cy,f"{round(frac*100)}%",size,GREEN if frac==1 else INK,"rm",bold=True)

    # ---------------- project and subtask actions ----------------
    def _current(self):
        return self.manager.projects[self.open_index] if self.open_index is not None and 0<=self.open_index<len(self.manager.projects) else None

    def new_project(self):
        self.open_index=None
        self.task_offset=0
        self.f_project.text=self.f_first.text=self.f_task.text=""
        self.pending_due=""
        self.focus=self.f_project

    def select_project(self,i):
        self.open_index=i
        self.task_offset=0
        self.f_task.text=""
        self.focus=None

    def add_project(self):
        name=self.f_project.text.strip()
        if not name:
            self.focus=self.f_project
            self.show_toast("Write a project name first")
            return
        self.manager.add_project(name,self.pending_due)
        self.open_index=len(self.manager.projects)-1
        p=self._current()
        first=self.f_first.text.strip()
        if first:
            p.add_subtask(first)
            self.manager.save()
        self.f_project.text=self.f_first.text=self.f_task.text=""
        self.pending_due=""
        self.task_offset=0
        # The newly added card is reachable at the end of the board.
        rows=(len(self.manager.projects)+1)//2
        self.scroll_y=max(0, rows*(CARD_HEIGHT+CARD_GAP)-CARD_GAP-(self.LIST_BOTTOM-self.LIST_TOP))
        self.focus=self.f_task
        self.show_toast("Project added!")

    def add_task(self):
        p=self._current()
        if p is None:
            return
        name=self.f_task.text.strip()
        if not name:
            self.focus=self.f_task
            return
        p.add_subtask(name)
        self.manager.save()
        self.f_task.text=""
        self.focus=self.f_task
        self.task_offset=max(0,len(p.subtasks)-VISIBLE_TASKS)

    def _toggle_task(self,i,t):
        p=self.manager.projects[i]
        p.toggle_subtask(t)
        self.manager.save()
        # Preserve the existing reward keys and award/revoke behavior.
        import rewards as rw
        r=self.rewards
        if r:
            before=r.points
            task=p.subtasks[t]
            key=f"task:{p.name}|{task['name']}"
            bonus="project:"+p.name
            if task["done"]:
                r.award(key,rw.SUBTASK_POINTS,"project step")
                if p.is_complete():
                    r.award(bonus,rw.PROJECT_POINTS,"project complete")
            else:
                r.revoke(key)
                r.revoke(bonus)
            self.show_toast(f"Project: {r.points-before:+d} pts",3)

    def _delete_project(self):
        p=self.detail
        if p in self.manager.projects:
            i=self.manager.projects.index(p)
            self.manager.remove_project(i)
            if self.open_index is not None:
                if self.open_index==i:
                    if self.manager.projects:
                        self.select_project(min(i,len(self.manager.projects)-1))
                    else:
                        self.new_project()
                elif self.open_index>i:
                    self.open_index-=1
        self.detail=None
        self.focus=None
        self.show_toast("Project deleted")
        self.scroll(0)

    def on_click(self,name):
        if self.detail is not None:
            if name=="confirm_delete":
                self._delete_project()
            elif name in ("cancel_delete","outside_delete"):
                self.detail=None
            return
        p=self._current()
        if name=="new_project":
            self.new_project()
        elif name=="field_project":
            self.focus=self.f_project
        elif name=="field_first":
            self.focus=self.f_first
        elif name=="add_project":
            self.add_project()
        elif name=="field_task":
            self.focus=self.f_task
        elif name=="add_task":
            self.add_task()
        elif name=="new_due":
            self.choose("new",self.pending_due)
        elif name.startswith("edit_due:"):
            project=self.manager.projects[int(name.split(":")[1])]
            self.choose(project,project.due)
        elif name.startswith("open_"):
            self.select_project(int(name[5:]))
        elif name=="tasks_prev" and p:
            self.task_offset=max(0,self.task_offset-VISIBLE_TASKS)
        elif name=="tasks_next" and p:
            self.task_offset=min(max(0,len(p.subtasks)-VISIBLE_TASKS),self.task_offset+VISIBLE_TASKS)
        elif name.startswith("task_"):
            i,t=map(int,name[5:].split("_"))
            self._toggle_task(i,t)
        elif name.startswith("delt_"):
            i,t=map(int,name[5:].split("_"))
            self.manager.projects[i].remove_subtask(t)
            self.manager.save()
            if i==self.open_index:
                self.task_offset=min(self.task_offset,max(0,len(p.subtasks)-VISIBLE_TASKS))
        elif name.startswith("delp_"):
            self.detail=self.manager.projects[int(name[5:])]

    def key(self,char,keysym):
        if self.detail is not None:
            if keysym=="Escape":
                self.detail=None
                self.dirty=True
            return
        super().key(char,keysym)

    def on_field_action(self,field,action):
        if action=="submit":
            if field in (self.f_project,self.f_first):
                self.add_project()
            else:
                self.add_task()
        elif action=="next":
            if field is self.f_project:
                self.focus=self.f_first
            elif field is self.f_first:
                self.choose("new",self.pending_due)

    def scroll(self,steps):
        if self.picker is not None or self.detail is not None:
            return
        max_y=max(0,self.content_h-(self.LIST_BOTTOM-self.LIST_TOP))
        self.scroll_y=min(max(0,self.scroll_y+steps*75),max_y)
        self.dirty=True

    # ---------------- square board ----------------
    def _render_page(self):
        self.dirty=False
        self._hits=[]
        self.canvas=self.bg.copy()
        d=ImageDraw.Draw(self.canvas)
        rows=(len(self.manager.projects)+1)//2
        self.content_h=rows*CARD_HEIGHT+max(0,rows-1)*CARD_GAP
        view=self.LIST_BOTTOM-self.LIST_TOP
        self.scroll_y=min(max(0,self.scroll_y),max(0,self.content_h-view))
        self.draw_list(d,self.LIST_TOP-self.scroll_y)
        # Restore the fixed header/footer after drawing scrolling cards.
        self._hits=[(n,x0,max(y0,self.LIST_TOP),x1,min(y1,self.LIST_BOTTOM))
                    for n,x0,y0,x1,y1 in self._hits if y1>self.LIST_TOP and y0<self.LIST_BOTTOM]
        for top,bottom in ((0,self.LIST_TOP),(self.LIST_BOTTOM,BOARD)):
            box=(0,round(top*self.u),self.canvas.width,round(bottom*self.u))
            self.canvas.paste(self.bg.crop(box),box[:2])
        self.draw_header(d)
        if self.content_h>view:
            h=max(48,view*view/self.content_h)
            y=self.LIST_TOP+(view-h)*self.scroll_y/(self.content_h-view)
            self.rounded(d,(953,y,961,y+h),self.SCROLLBAR,radius=4)
        self.draw_overlay(d)
        return self.canvas.resize((self.W,self.H),Image.Resampling.LANCZOS)

    def draw_header(self,d):
        # Original gingham background, borders, fabric lettering and cherry
        # remain visible. Repaint just the sample's live content areas.
        blue=((166,224,247),(238,250,255),(199,236,249))
        self.gradient(d,(146,202,505,448),blue,radius=26)
        self.rounded(d,(149,141,404,185),(200,238,253),radius=15)
        # The source cherry's stem survives; repaint its circle above the panel.
        d.ellipse(self.box(409,160,463,213),fill=(242,96,146))
        d.ellipse(self.box(416,162,451,182),fill=(249,114,163))
        p=self._current()
        if p is None:
            self.input_field(d,"field_project",self.f_project,(153,141,402,182),size=27,fill=(220,245,255))
            self.label(d,159,232,"First subtask - optional",23)
            self.input_field(d,"field_first",self.f_first,(154,250,493,290),size=23)
            self.label(d,159,312,"Due date - optional",23)
            self.button(d,"new_due",(154,331,493,370),
                        self.pending_due or "Choose date and time",size=22)
            self.button(d,"add_project",(155,395,493,437),"+ Add project",primary=True,size=27)
        else:
            i=self.open_index
            self.label(d,155,161,p.name,29,max_w=242)
            self.x_button(d,f"delp_{i}",486,184,r=13)
            total=len(p.subtasks)
            self.task_offset=min(max(0,self.task_offset),max(0,total-VISIBLE_TASKS))
            if not total:
                self.label(d,160,232,"No subtasks yet",23,MUTED)
            for row,t in enumerate(range(self.task_offset,min(total,self.task_offset+VISIBLE_TASKS))):
                cy=229+40*row
                self.check(d,f"task_{i}_{t}",168,cy,p.subtasks[t]["done"])
                self.task_text(d,p.subtasks[t],192,cy,270,22)
                self.x_button(d,f"delt_{i}_{t}",482,cy,r=11)
            if total>VISIBLE_TASKS:
                first=self.task_offset+1
                last=min(total,self.task_offset+VISIBLE_TASKS)
                self.label(d,160,300,f"{first}-{last} of {total} tasks",20,MUTED)
                if self.task_offset>0:
                    self.button(d,"tasks_prev",(405,286,444,314),"<",size=19)
                if last<total:
                    self.button(d,"tasks_next",(451,286,490,314),">",size=19)
            self.input_field(d,"field_task",self.f_task,(154,320,418,357),size=22)
            self.button(d,"add_task",(426,320,493,357),"Add",size=23)
            self.button(d,f"edit_due:{i}",(154,365,493,396),
                        "Due: "+(p.due or "Choose date and time"),size=20)
            self.progress(d,(154,405,395,435),p.progress(),490,420,26)
        self._draw_stats(d)
        self.label(d,132,496,"My projects",31,(93,116,62))
        self.button(d,"new_project",(737,472,950,520),"+ New project",primary=True,size=26)

    def _draw_stats(self,d):
        total=len(self.manager.projects)
        done=sum(p.is_complete() for p in self.manager.projects)
        self.gradient(d,(531,321,768,374),
                      ((255,229,241),(255,201,226),(246,171,207)),radius=26,
                      outline=(227,140,178),width=1.7)
        self.gradient(d,(531,391,768,443),
                      ((239,249,184),(224,239,153),(198,220,112)),radius=26,
                      outline=(159,182,93),width=1.7)
        self.label(d,649,347,f"{total} Total Projects",25,INK,"mm",max_w=214)
        self.label(d,649,417,f"{done} Completed",25,INK,"mm",max_w=214)
        # Cover the mock-up's placeholder text and render a real pie chart.
        pie=(782,316,938,460)
        d.ellipse(self.box(*pie),fill=(250,163,211),outline=(255,241,248),width=max(1,round(2*self.u)))
        frac=done/total if total else 0
        if frac>=1:
            d.ellipse(self.box(*pie),fill=(201,224,126),outline=(255,247,232),width=max(1,round(2*self.u)))
        elif frac>0:
            d.pieslice(self.box(*pie),start=-90,end=-90+360*frac,
                       fill=(201,224,126),outline=(255,246,236),width=max(1,round(2*self.u)))
        # A small readable center label leaves the actual pie visible.
        self.rounded(d,(810,364,910,415),(255,248,242),radius=22)
        self.label(d,860,389,f"{round(frac*100)}%",31,INK,"mm",bold=True)

    def draw_list(self,d,y):
        projects=self.manager.projects
        if not projects:
            # The artwork remains visible; a single useful empty state.
            self.label(d,540,700,"Add your first project above.",28,(110,130,87),"mm")
            return
        for i,p in enumerate(projects):
            yy=y+(i//2)*(CARD_HEIGHT+CARD_GAP)
            if yy+CARD_HEIGHT<self.LIST_TOP or yy>self.LIST_BOTTOM:
                continue
            x=GRID_X[i%2]
            self.draw_card(d,i,p,x,yy)

    def draw_card(self,d,i,p,x,y):
        w,h=GRID_WIDTH,CARD_HEIGHT
        selected=i==self.open_index
        self.gradient(d,(x,y,x+w,y+h),
                      ((186,234,254),(241,252,255),(205,239,251)),
                      radius=21,outline=PINK if selected else BLUE_EDGE,width=3 if selected else 1.6)
        self.add_hit(f"open_{i}",x,y,x+w,y+h)
        self.label(d,x+18,y+30,p.name,27,max_w=w-110)
        self.label(d,x+w-18,y+30,"Editing" if selected else "Open",
                   20,(168,91,133) if selected else GREEN,"rm")
        # Check any of the two preview tasks from the card; the upper
        # editor gives access to every other task and the add field.
        for t,task in enumerate(p.subtasks[:2]):
            cy=y+70+t*34
            self.check(d,f"task_{i}_{t}",x+30,cy,task["done"],size=22)
            self.task_text(d,task,x+53,cy,w-74,22)
        if not p.subtasks:
            self.label(d,x+20,y+74,"No subtasks yet",23,MUTED)
        n=len(p.subtasks)
        count=sum(t["done"] for t in p.subtasks)
        due=" - "+p.due[:10] if p.due else ""
        self.label(d,x+20,y+134,f"{count} of {n} tasks"+due,20,MUTED,max_w=w-40)
        self.progress(d,(x+20,y+151,x+w-94,y+176),p.progress(),x+w-18,y+163,24)

    # ---------------- calendar and delete confirmation ----------------
    def overlay_base(self,d,name,rect):
        self.canvas.paste((45,28,31),(0,0),Image.new("L",self.canvas.size,90))
        self._hits=[]
        self.add_hit(name,0,0,BOARD,BOARD)
        self.add_hit("panel",*rect)
        x0,y0,x1,y1=rect
        self.rounded(d,(x0+7,y0+9,x1+7,y1+9),(144,125,125),radius=25)
        self.rounded(d,rect,(255,252,245),(222,157,176),radius=25,width=3)

    def draw_overlay(self,d):
        if self.picker is not None:
            self.draw_calendar(d)
        elif self.detail is not None:
            self.overlay_base(d,"outside_delete",(248,337,832,720))
            self.label(d,540,400,"Delete project?",37,(154,79,111),"mm")
            self.label(d,540,484,self.detail.name,32,INK,"mm",max_w=510)
            self.label(d,540,535,"Its subtasks will also be deleted.",24,MUTED,"mm")
            self.button(d,"cancel_delete",(296,618,520,678),"Cancel",size=28)
            self.button(d,"confirm_delete",(560,618,784,678),"Delete",primary=True,size=28)

    def draw_calendar(self,d):
        self.overlay_base(d,"outside",(225,142,855,938))
        self.label(d,540,190,"Choose the due date",35,(154,79,111),"mm")
        self.button(d,"prev",(263,231,318,281),"<")
        self.button(d,"next",(762,231,817,281),">")
        self.label(d,540,256,self.month.strftime("%B %Y"),32,INK,"mm")
        for i,day in enumerate(("M","T","W","T","F","S","S")):
            self.label(d,291+i*83,320,day,23,MUTED,"mm")
        for r,week in enumerate(calendar.Calendar().monthdayscalendar(self.month.year,self.month.month)):
            for c,num in enumerate(week):
                if not num:
                    continue
                x,y=291+c*83,369+r*55
                day=self.month.replace(day=num)
                name=f"day:{num}"
                rect=(x-32,y-23,x+32,y+23)
                if day==self.selected or day==date.today() or self.hover_name==name:
                    self.rounded(d,rect,(215,233,153) if day==self.selected else (255,230,235),
                                 radius=13)
                self.label(d,x,y,str(num),24,INK,"mm")
                self.add_hit(name,*rect)
        self.label(d,540,715,self.selected.strftime("%d %B %Y"),30,INK,"mm")
        self.label(d,382,759,"Hour",20,MUTED,"mm")
        self.label(d,698,759,"Minute",20,MUTED,"mm")
        for x,key,val in ((382,"h",self.hour),(698,"m",self.minute)):
            self.button(d,key+"-",(x-106,779,x-58,827),"-")
            self.label(d,x,803,f"{val:02}",35,INK,"mm")
            self.button(d,key+"+",(x+58,779,x+106,827),"+")
        for key,label,x in (("today","Today",253),("clear","Clear",402),
                            ("cancel","Cancel",551),("apply","Apply",700)):
            self.button(d,key,(x,861,x+126,913),label,green=key=="apply",size=25)
