"""Meraki's square Themes shop: live controls on the supplied pastel artwork.

Only the popup presentation is changed. Theme definitions, points balance,
purchase rules, unlock history and theme switching remain in the existing
themes.py, rewards.py and controller.py.
"""
import os
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont, ImageOps

import themes
from homepage import BASE_H, load_font
from page_kit import PageBase, fit_text

BOARD = 960
INK = (69,78,74)
BLUE = (80,145,172)
MUTED = (117,147,157)
GREEN = (78,125,85)
RADIO_YELLOW = (253,250,172)
# All boxes are in the artwork's original 960 x 960 coordinate system.
COZY_THUMB = (56,329,416,575)
PIXEL_THUMB = (55,649,416,897)
COZY_BUTTON = (436,497,653,567)
PIXEL_BUTTON = (435,819,653,889)
RADIO_POINTS = (797,575,894,632)
PIXEL_COST = (443,748,661,781)
ART_CLOSE = (845,71,920,151)


@lru_cache(maxsize=96)
def _font(path,size):
    try:
        return ImageFont.truetype(path,max(8,round(size)))
    except OSError:
        return load_font(size,True)


@lru_cache(maxsize=16)
def _button_skin(w,h,hot,muted):
    """Cache the original design's silver-blue pill style."""
    if muted:
        colors=((205,219,224),(249,252,251),(221,232,233))
    elif hot:
        colors=((174,209,225),(230,248,255),(202,233,245))
    else:
        colors=((195,211,220),(250,253,252),(225,238,242))
    ramp=Image.linear_gradient("L").resize((w,h),Image.Resampling.BILINEAR)
    skin=ImageOps.colorize(ramp,colors[0],colors[1],colors[2])
    mask=Image.new("L",(w,h),0)
    ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),radius=h//2,fill=255)
    return skin,mask


class ThemesPage(PageBase):
    TITLE = "Themes"
    BACKGROUND = "themes_board.webp"
    TOAST = ((255,247,250),(227,167,189),(100,72,95))

    def __init__(self,assets_dir,scale):
        self.assets_dir=assets_dir
        self.font_path=os.path.join(assets_dir,"Winkle-Regular.ttf")
        if not os.path.isfile(self.font_path):
            self.font_path=os.path.join(assets_dir,"fonts","Winkle-Regular.ttf")
        # Scale the square artwork to the same popup sizing as the other boards.
        super().__init__(assets_dir,scale*BASE_H/BOARD)
        self.W=self.H=max(1,round(BOARD*self.S))
        self.pending_theme=None
        self._thumbs={}
        self._status_last=None
        self.cozy=themes.BY_ID.get("default") or themes.THEMES[0]
        self.pixel=themes.BY_ID.get("pixel") or next(
            (t for t in themes.THEMES if t["name"].lower()=="pixel room"),None)

    def _load_background(self,assets_dir):
        size=max(1,round(BOARD*self.S*2))
        with Image.open(os.path.join(assets_dir,self.BACKGROUND)) as source:
            self._art=ImageOps.fit(source.convert("RGB"),(BOARD,BOARD),Image.Resampling.LANCZOS)
        # Preserve the original fabric title, artwork, cards and radio.
        return self._art.resize((size,size),Image.Resampling.LANCZOS)

    def font(self,size):
        return _font(self.font_path,round(size*self.u))

    def label(self,d,text,x,y,size,color=INK,max_w=None):
        f=self.font(size)
        # Adjust font size for large point balances instead of clipping.
        if max_w is not None:
            while size>12 and f.getlength(str(text))>max_w*self.u:
                size-=1
                f=self.font(size)
            text=fit_text(str(text),f,max_w*self.u)
        d.text((x*self.u,y*self.u),str(text),font=f,fill=color,anchor="mm")

    def _balance(self):
        return self.rewards.balance() if self.rewards is not None else 0

    def _owned(self,t):
        return self.rewards.owns(t["id"]) if self.rewards is not None else t["cost"]==0

    def _active(self,t):
        return (self.rewards.theme if self.rewards is not None else "default")==t["id"]

    def _status(self):
        r=self.rewards
        return (self._balance(), r.theme if r else "default",
                tuple((t["id"],self._owned(t),t["cost"]) for t in (self.cozy,self.pixel) if t is not None))

    def needs_redraw(self):
        # A focus session can award points even while this popup is open.
        return self._status()!=self._status_last or super().needs_redraw()

    def render(self):
        if self._status()!=self._status_last:
            self.dirty=True
        return super().render()

    def scroll(self,steps):
        # Both current rooms are fully visible in the supplied artwork.
        return

    # ---------------- preserve the original shop actions ----------------
    def click(self,x,y):
        action=super().click(x,y)
        if self.pending_theme is not None:
            theme_id,self.pending_theme=self.pending_theme,None
            return f"theme:{theme_id}"
        return action

    def on_click(self,name):
        r=self.rewards
        if r is None:
            return
        if name.startswith("buy_"):
            t=themes.BY_ID.get(name[4:])
            if t is None:
                return
            if r.owns(t["id"]):
                return
            if r.buy(t["id"],t["cost"]):
                self.show_toast(f"Unlocked {t['name']}! Press Use to try it.",3.0)
            else:
                short=max(0,t["cost"]-r.balance())
                self.show_toast(f"You need {short} more points.",3.0)
        elif name.startswith("use_"):
            theme_id=name[4:]
            if theme_id in themes.BY_ID and r.owns(theme_id) and r.theme!=theme_id:
                self.pending_theme=theme_id

    # ---------------- live controls on original artwork ----------------
    def _render_page(self):
        self.dirty=False
        self._hits=[]
        self.canvas=self.bg.copy()
        d=ImageDraw.Draw(self.canvas)
        self._draw_thumb(self.cozy,COZY_THUMB)
        self._draw_theme_button(d,self.cozy,COZY_BUTTON)
        if self.pixel is not None:
            self._draw_thumb(self.pixel,PIXEL_THUMB)
            self._draw_theme_button(d,self.pixel,PIXEL_BUTTON)
            self._draw_cost(d,self.pixel)
        self._draw_balance(d)
        # The decorative yellow X in the supplied artwork is also a working
        # close button. The ordinary popup title-bar X remains available.
        self.add_hit("home",*ART_CLOSE)
        self._status_last=self._status()
        return self.canvas.resize((self.W,self.H),Image.Resampling.LANCZOS)

    def _draw_balance(self,d):
        # The original radio, star and "you have..." text stay in place.
        # Hide just the sample ### digits, then display the spendable balance.
        d.rectangle(self.box(*RADIO_POINTS),fill=RADIO_YELLOW)
        self.label(d,str(self._balance()),(RADIO_POINTS[0]+RADIO_POINTS[2])/2,
                   601,44,(70,75,65),max_w=RADIO_POINTS[2]-RADIO_POINTS[0]-5)

    def _draw_cost(self,d,t):
        # Cover the baked-in price with a color-matched strip sampled from the
        # adjacent green gradient, then render live ownership/price text.
        x0,y0,x1,y1=PIXEL_COST
        sw,sh=round((x1-x0)*self.u),round((y1-y0)*self.u)
        strip=self._art.crop((439,y0,443,y1)).resize((sw,sh),Image.Resampling.BILINEAR)
        self.canvas.paste(strip,(round(x0*self.u),round(y0*self.u)))
        text="Unlocked" if self._owned(t) else f"Points needed: {t['cost']} pts"
        self.label(d,text,545,764,22,GREEN,max_w=210)

    def _draw_theme_button(self,d,t,rect):
        owned,active=self._owned(t),self._active(t)
        if active:
            label,name,muted="In Use",None,False
        elif owned:
            label,name,muted="Use",f"use_{t['id']}",False
        else:
            affordable=self._balance()>=t["cost"]
            label,name,muted="Unlock",f"buy_{t['id']}",not affordable
        x0,y0,x1,y1=rect
        w,h=max(1,round((x1-x0)*self.u)),max(1,round((y1-y0)*self.u))
        hot=name is not None and self.hover_name==name
        skin,mask=_button_skin(w,h,hot,muted)
        self.canvas.paste(skin,(round(x0*self.u),round(y0*self.u)),mask)
        d.rounded_rectangle(self.box(*rect),radius=(y1-y0)/2*self.u,
                            outline=(153,177,184),width=max(1,round(2*self.u)))
        inset=5
        d.rounded_rectangle(self.box(x0+inset,y0+inset,x1-inset,y1-inset),
                            radius=(y1-y0-2*inset)/2*self.u,outline=(235,246,248),
                            width=max(1,round(self.u)))
        self.label(d,label,(x0+x1)/2,(y0+y1)/2-1,46,
                   MUTED if muted else BLUE,max_w=x1-x0-25)
        if name is not None:
            self.add_hit(name,*rect)

    def _draw_thumb(self,t,rect):
        owned=self._owned(t)
        key=(t["id"],owned,rect)
        x0,y0,x1,y1=rect
        if key not in self._thumbs:
            w,h=max(1,round((x1-x0)*self.u)),max(1,round((y1-y0)*self.u))
            path=themes.preview_path(self.assets_dir,t["id"])
            if path and os.path.isfile(path):
                with Image.open(path) as src:
                    # A crop is required for the reference's round rectangle;
                    # ImageOps.fit preserves the room's aspect ratio.
                    im=ImageOps.fit(src.convert("RGB"),(w,h),Image.Resampling.LANCZOS,
                                    centering=(.5,.5))
            else:
                im=Image.new("RGB",(w,h),t.get("color",(216,224,236)))
            if not owned:
                im=Image.blend(im,Image.new("RGB",(w,h),(30,34,31)),.45)
                self._draw_padlock(im)
            mask=Image.new("L",(w,h),0)
            ImageDraw.Draw(mask).rounded_rectangle((0,0,w-1,h-1),
                            radius=round(60*self.u),fill=255)
            self._thumbs[key]=(im,mask)
        im,mask=self._thumbs[key]
        self.canvas.paste(im,(round(x0*self.u),round(y0*self.u)),mask)

    def _draw_padlock(self,im):
        # Recreate the large white lock from the supplied design, but only
        # while a room is locked. Unlocked previews are clear and unaltered.
        u=self.u
        cx=im.width/2
        cy=im.height/2
        d=ImageDraw.Draw(im)
        white=(255,254,250)
        def box(a,b,c,e):
            return (cx+a*u,cy+b*u,cx+c*u,cy+e*u)
        d.arc(box(-58,-92,58,24),180,360,fill=white,width=max(1,round(20*u)))
        d.rectangle(box(-58,-35,-38,-4),fill=white)
        d.rectangle(box(38,-35,58,-4),fill=white)
        d.rounded_rectangle(box(-73,-21,73,94),radius=round(16*u),fill=white)
        shade=(70,74,66)
        d.ellipse(box(-13,9,13,35),fill=shade)
        d.polygon([(cx-6*u,cy+25*u),(cx+6*u,cy+25*u),
                   (cx+12*u,cy+60*u),(cx-12*u,cy+60*u)],fill=shade)
