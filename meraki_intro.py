"""Meraki's dreamy, silent sunrise opening animation.

This replaces only the intro drawing, leaving the room video, photo frame,
login, account data, tutorial and ordinary HomePage rendering unchanged.
"""
from pathlib import Path
import math
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

# Edit this number to change the length of the intro in seconds.
INTRO_DURATION = 2.8
FADE_OUT_TIME = 0.75
REFERENCE_W, REFERENCE_H = 1920, 1080
ROSE_INK = (62, 81, 125)
LIGHT_ROSE = (95, 109, 146)
GOLD = (240, 194, 95)
PALE_GOLD = (255, 242, 177)
SKY_STAR = (119, 162, 215)


def _smooth(x):
    x = min(1.0,max(0.0,x))
    return x*x*(3.0-2.0*x)


def _out_cubic(x):
    x = min(1.0,max(0.0,x))
    return 1-(1-x)**3


def _gradient(size, colors):
    """Build one cached, soft vertical color wash."""
    w,h=size
    grad=Image.linear_gradient("L").resize((w,h),Image.Resampling.BILINEAR)
    return ImageOps.colorize(grad,colors[0],colors[1],colors[2])


def _alpha_paste(scene,sprite,cx,cy,opacity=1):
    if opacity<=0:
        return
    alpha=sprite.getchannel("A")
    if opacity<1:
        alpha=alpha.point(lambda v: round(v*opacity))
    pos=(round(cx-sprite.width/2),round(cy-sprite.height/2))
    scene.paste(sprite.convert("RGB"),pos,alpha)


class Opening:
    def __init__(self,page,homepage):
        self.size=(page.W,page.H)
        self.s=min(page.W/REFERENCE_W,page.H/REFERENCE_H)
        self.cx=page.W/2
        self.cy=page.H/2
        self.hp=homepage
        self.base=self._background()
        self.clouds=self._make_clouds()
        self.mark=self._make_mark(getattr(page,"assets_dir",
                              Path(__file__).resolve().parent/"assets"))
        self.wordmark=self._make_text("Meraki",84,ROSE_INK,spacing=4)
        self.skip=self._make_text("Click anywhere to skip",24,LIGHT_ROSE)
        self.sparkles=self._make_sparkles()

    def _n(self,value):
        return max(1,round(value*self.s))

    def _background(self):
        w,h=self.size
        # Airy blue sky, soft golden sunlight and lilac-pink at the horizon.
        # Every glow is made once at quarter resolution and then cached.
        inner=(max(1,w//4),max(1,h//4))
        wash=_gradient(inner,((170,205,244),(247,220,238),(218,235,250)))
        dw,dh=inner
        def glow(cx,cy,rx,ry,color,opacity):
            mask=Image.new("L",inner,0)
            d=ImageDraw.Draw(mask)
            d.ellipse(((cx-rx)*dw,(cy-ry)*dh,(cx+rx)*dw,(cy+ry)*dh),
                      fill=round(255*opacity))
            mask=mask.filter(ImageFilter.GaussianBlur(max(1,round(min(dw,dh)*.16))))
            wash.paste(color,(0,0),mask)
        glow(.77,.18,.42,.38,(255,239,164),.88)
        glow(.48,.43,.25,.27,(255,253,226),.95)
        glow(.04,.18,.30,.45,(179,211,249),.82)
        glow(.94,.83,.34,.29,(199,222,251),.72)
        glow(.19,.85,.30,.18,(252,213,228),.60)
        return wash.resize((w,h),Image.Resampling.BILINEAR)

    def _cloud_sprite(self,seed,tint,shadow):
        """A soft cloud bank, cached once at half resolution."""
        width,height=self._n(680),self._n(290)
        low=(max(2,width//2),max(2,height//2))
        w,h=low
        mask=Image.new("L",low,0)
        d=ImageDraw.Draw(mask)
        # Puffs with deliberately varied sizes and overlapping edges.
        for i,(x,y,rx,ry) in enumerate((
            (.08,.62,.16,.25),(.26,.49,.20,.36),(.46,.55,.20,.31),
            (.64,.37,.22,.34),(.82,.52,.19,.30),(.96,.67,.15,.24),
            (.48,.72,.55,.24))):
            offset=.025*math.sin(seed*1.7+i*2.1)
            d.ellipse(((x-rx)*w,(y+offset-ry)*h,(x+rx)*w,(y+offset+ry)*h),fill=255)
        # Slight feathering gives the clouds a soft, non-cartoon edge.
        mask=mask.filter(ImageFilter.GaussianBlur(max(1,round(h*.028))))
        pixels=_gradient(low,(tint,shadow,tint)).convert("RGBA")
        # Fade downwards to blend into the horizon without a hard bottom.
        transition=Image.linear_gradient("L").resize(low).point(
            lambda a: round(255*_smooth(a/255/.08)*(1-_smooth((a/255-.70)/.30))))
        side_fade=Image.linear_gradient("L").rotate(90).resize(low).point(
            lambda a: round(255*_smooth(min(a/255,(255-a)/255)/.22)))
        # Feather every sprite edge: drifting clouds never reveal a hard
        # rectangular cutoff, including when zooming or resizing the window.
        mask=ImageChops.multiply(ImageChops.multiply(mask,transition),side_fade)
        pixels.putalpha(mask)
        return pixels.resize((width,height),Image.Resampling.BILINEAR)

    def _make_clouds(self):
        # Clouds frame the logo without obscuring the mark or skip control.
        specs=(
            (-730,-376,1.0,(255,252,244),(218,235,250),.45,17),
            (790,-332,1.12,(255,253,229),(249,230,190),.45,-13),
            (-722,235,1.25,(255,248,247),(223,230,250),.82,23),
            (736,196,1.25,(255,251,232),(222,235,255),.80,-21),
            (-970,418,1.32,(255,251,248),(236,223,240),.72,15),
            (940,420,1.34,(255,253,242),(208,226,251),.72,-13),
        )
        result=[]
        for i,(x,y,scale,white,shadow,alpha,drift) in enumerate(specs):
            sprite=self._cloud_sprite(i+1,white,shadow)
            if scale!=1:
                sprite=sprite.resize((round(sprite.width*scale),round(sprite.height*scale)),
                                     Image.Resampling.BILINEAR)
            # Cache RGB and final opacity mask, avoiding conversion per frame.
            mask=sprite.getchannel("A").point(lambda v: round(v*alpha))
            result.append((sprite.convert("RGB"),mask,x*self.s,y*self.s,drift*self.s))
        return result

    def _make_mark(self,assets):
        # The original transparent Meraki logo is used at its natural aspect.
        # A medallion adds enough contrast for the light cream lettering.
        diameter=self._n(334)
        pad=self._n(45)
        size=(diameter+2*pad,diameter+2*pad)
        box=(pad,pad,pad+diameter-1,pad+diameter-1)
        canvas=Image.new("RGBA",size,(0,0,0,0))
        mask=Image.new("L",size,0)
        ImageDraw.Draw(mask).ellipse((box[0],box[1]+self._n(8),
                                      box[2],box[3]+self._n(8)),fill=100)
        mask=mask.filter(ImageFilter.GaussianBlur(self._n(20)))
        shadow=Image.new("RGBA",size,(92,121,170,0))
        shadow.putalpha(mask)
        canvas.alpha_composite(shadow)
        circle_mask=Image.new("L",(diameter,diameter),0)
        ImageDraw.Draw(circle_mask).ellipse((0,0,diameter-1,diameter-1),fill=255)
        disc=_gradient((diameter,diameter),
                       ((155,194,228),(107,128,180),(135,165,208))).convert("RGBA")
        disc.putalpha(circle_mask)
        d=ImageDraw.Draw(disc)
        # Fine, warm gold outer edge and faint inner edge.
        d.ellipse((self._n(2),self._n(2),diameter-self._n(2)-1,diameter-self._n(2)-1),
                  outline=(255,241,182,255),width=self._n(4))
        inset=self._n(11)
        d.ellipse((inset,inset,diameter-inset-1,diameter-inset-1),
                  outline=(220,233,249,255),width=self._n(1))
        try:
            with Image.open(Path(assets)/"meraki.png") as src:
                logo=src.convert("RGBA")
            # Transparent padding can be asymmetric.
            bbox=logo.getchannel("A").getbbox()
            if bbox:
                logo=logo.crop(bbox)
            logo.thumbnail((self._n(244),self._n(244)),Image.Resampling.LANCZOS)
            disc.alpha_composite(logo,((diameter-logo.width)//2,(diameter-logo.height)//2))
        except (OSError,ValueError):
            # The intro remains usable if the logo asset is missing.
            f=self.hp.load_font(self._n(172),True)
            d.text((diameter/2,diameter/2),"M",font=f,fill=(255,247,230),anchor="mm")
        canvas.alpha_composite(disc,(pad,pad))
        return canvas

    def _make_text(self,text,base_size,color,spacing=0):
        # Transparent text sprite so only its opacity and position change.
        f=self.hp.load_font(self._n(base_size))
        gap=spacing*self.s
        width=round(sum(f.getlength(c) for c in text)+gap*max(0,len(text)-1))
        if spacing==0:
            width=round(f.getlength(text))
        ascent,descent=f.getmetrics()
        pad=self._n(12)
        layer=Image.new("RGBA",(max(1,width+2*pad),ascent+descent+2*pad),(0,0,0,0))
        d=ImageDraw.Draw(layer)
        if spacing:
            x=pad
            for ch in text:
                d.text((round(x),pad),ch,font=f,fill=color+(255,))
                x+=f.getlength(ch)+gap
        else:
            d.text((pad,pad),text,font=f,fill=color+(255,))
        bbox=layer.getbbox()
        return layer.crop(bbox) if bbox else layer

    def _make_sparkles(self):
        sprites=[]
        # Little golden stars, alternating with soft blue glints in the sky.
        specs=((-255,-92,21,.15,GOLD),(244,66,25,.30,GOLD),
               (-210,111,8,.52,SKY_STAR),(206,-139,11,.22,PALE_GOLD),
               (-490,-205,8,.40,PALE_GOLD),(488,-153,11,.53,GOLD),
               (-380,145,7,.65,SKY_STAR),(455,164,6,.70,PALE_GOLD),
               (-130,-235,7,.45,GOLD),(150,231,6,.72,SKY_STAR),
               (-405,14,4,.81,PALE_GOLD),(360,-10,5,.60,SKY_STAR))
        for dx,dy,r,delay,color in specs:
            n=self._n(r*2+14)
            im=Image.new("RGBA",(n,n),(0,0,0,0))
            c=n/2
            rr=self._n(r)
            k=rr*.27
            # Tiny glow surrounded by a clean, four-pointed sparkle.
            glow=Image.new("L",(n,n),0)
            ImageDraw.Draw(glow).ellipse((c-rr*.85,c-rr*.85,c+rr*.85,c+rr*.85),fill=90)
            glow=glow.filter(ImageFilter.GaussianBlur(self._n(3)))
            layer=Image.new("RGBA",(n,n),color+(0,))
            layer.putalpha(glow)
            im.alpha_composite(layer)
            ImageDraw.Draw(im).polygon(
                [(c,c-rr),(c+k,c-k),(c+rr,c),(c+k,c+k),
                 (c,c+rr),(c-k,c+k),(c-rr,c),(c-k,c-k)],
                fill=color+(255,))
            sprites.append((im,dx*self.s,dy*self.s,delay))
        return sprites

    def render(self,page,t):
        dur=max(.8,float(INTRO_DURATION))
        # Position and relative timing calibrated for 2.8 seconds, but also
        # follow the configured duration rather than the frame rate.
        q=max(0,min(1,t/dur))
        fade_start=max(.1,1-min(FADE_OUT_TIME,dur*.4)/dur)
        if q>=1:
            return page._scene(1.0)

        frame=self.base.copy()
        # Cached clouds drift only a few pixels during the opening.
        for sprite,mask,dx,dy,drift in self.clouds:
            pos=(round(self.cx+dx+drift*q-sprite.width/2),
                 round(self.cy+dy-sprite.height/2))
            frame.paste(sprite,pos,mask)
        rise=_out_cubic(q/.25)
        opacity=_smooth(q/.22)
        # Scale from 94% to 100%, a subtle lift without stretching.
        factor=.94+.06*rise
        mark=self.mark
        if factor<.999:
            mark=mark.resize((max(1,round(mark.width*factor)),
                              max(1,round(mark.height*factor))),Image.Resampling.LANCZOS)
        mark_y=self.cy-107*self.s+18*self.s*(1-rise)
        _alpha_paste(frame,mark,self.cx,mark_y,opacity)

        for sprite,dx,dy,delay in self.sparkles:
            start=delay/2.8
            a=_smooth((q-start)/.13)
            # Gentle asynchronous shimmer, with no rapid flashing.
            shine=.76+.24*(.5+.5*math.sin(q*4.8+delay*6))
            _alpha_paste(frame,sprite,self.cx+dx,mark_y+dy,a*shine)

        text_in=_smooth((q-.13)/.21)
        _alpha_paste(frame,self.wordmark,self.cx,self.cy+129*self.s+11*self.s*(1-text_in),text_in)
        _alpha_paste(frame,self.skip,self.cx,self.cy+443*self.s,.86*_smooth(q/.22))
        if q>fade_start:
            # Fully render the live room only during the final crossfade.
            # All original icons and the installed photo frame transition in.
            scene=page._scene(1.0)
            frame=Image.blend(frame,scene,_smooth((q-fade_start)/(1-fade_start)))
        return frame


def install(homepage):
    """Replace the existing startup intro, never the rest of HomePage."""
    cls=homepage.HomePage
    if getattr(cls,"_pretty_intro_installed",False):
        return
    if not hasattr(cls,"_scene") or not hasattr(cls,"_render_intro"):
        raise RuntimeError("This intro requires Meraki's existing HomePage.")
    homepage.INTRO_END=max(.8,float(INTRO_DURATION))
    # Preserve the original first-launch tutorial delay.
    homepage.T_AUTO_TUTORIAL=homepage.INTRO_END+.6

    def _render_intro(page):
        opening=getattr(page,"_meraki_opening",None)
        if opening is None or opening.size!=(page.W,page.H):
            opening=page._meraki_opening=Opening(page,homepage)
        return opening.render(page,page.t)

    cls._render_intro=_render_intro
    cls._pretty_intro_installed=True
