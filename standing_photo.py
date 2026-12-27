"""Meraki's perspective-correct standing picture frame.

The Cozy Room uses the desk position below. Its existing photos, photo
picker, slideshow timer, tutorial and save files remain in HomePage.
No background video is edited, so the frame stays in place over every
animated frame. Each room has its own standing frame and independent size.
"""
from functools import wraps

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

# Coordinates are based on the original 1920 x 1080 Cozy Room artwork.
REFERENCE_W, REFERENCE_H = 1920, 1080
# Change this single number to resize the entire frame.
# 1.0 = original size; 1.25 = 25% larger; 1.4 = 40% larger.
FRAME_SCALE = 1.4
# Keep the midpoint of the frame's bottom edge on the desk.
FRAME_ANCHOR = (485, 973)

def _resize_point(x, y):
    ax, ay = FRAME_ANCHOR
    return (ax + (x-ax)*FRAME_SCALE, ay + (y-ay)*FRAME_SCALE)

# TL, TR, BR, BL. Top leans backwards and the top/bottom edges follow the
# desk perspective. This places the photo in front of the lamp, not the laptop.
FACE = ((380, 795), (510, 781), (554, 963), (416, 983))
HIT_BOX = (351, 773, 564, 993)
BOUNDS = (310, 748, 605, 1020)
# The left face and a thin upper face show the actual frame depth.
DEPTH = (-10, -5)
# Rear easel stand, partly hidden behind the picture.
STAND = ((395, 849), (406, 853), (393, 952), (366, 952), (364, 947))
# Canonical front dimensions: photos are cropped without stretching, then
# projected onto the same plane as the frame.
FACE_W, FACE_H = 148, 196
FRAME_COLOR = (209, 176, 182)


def _project(image, size, quad, resample=Image.BICUBIC):
    """Map a rectangular RGBA texture into a true four-corner perspective."""
    w, h = image.size
    source = ((0, 0), (w-1, 0), (w-1, h-1), (0, h-1))
    matrix, values = [], []
    for (x, y), (u, v) in zip(quad, source):
        matrix.append([x, y, 1, 0, 0, 0, -u*x, -u*y])
        values.append(u)
        matrix.append([0, 0, 0, x, y, 1, -v*x, -v*y])
        values.append(v)
    coeffs = tuple(np.linalg.solve(np.asarray(matrix, dtype=float),
                                   np.asarray(values, dtype=float)))
    return image.transform(size, Image.PERSPECTIVE, coeffs,
                           resample, fillcolor=(0, 0, 0, 0))


class DeskFrame:
    def __init__(self, page, font_loader):
        self.page = page
        self.font_loader = font_loader
        room_scale = page.H / REFERENCE_H
        self.scale = room_scale * FRAME_SCALE
        self.ss = 3
        self.k = self.scale * self.ss
        origin_x, origin_y = _resize_point(BOUNDS[0], BOUNDS[1])
        self.origin = (round(origin_x*room_scale), round(origin_y*room_scale))
        self.size = (max(1, round((BOUNDS[2]-BOUNDS[0])*self.scale)),
                     max(1, round((BOUNDS[3]-BOUNDS[1])*self.scale)))
        self.big_size = (self.size[0]*self.ss, self.size[1]*self.ss)
        self.base = self._make_body()

    def local(self, xy):
        return ((xy[0]-BOUNDS[0])*self.k, (xy[1]-BOUNDS[1])*self.k)

    def poly(self, d, points, fill):
        d.polygon([self.local(p) for p in points], fill=fill)

    def line(self, d, points, fill, width=1):
        d.line([self.local(p) for p in points], fill=fill,
               width=max(1, round(width*self.k)), joint="curve")

    def _shadow(self, points, opacity, blur):
        mask = Image.new("L", self.big_size, 0)
        self.poly(ImageDraw.Draw(mask), points, opacity)
        mask = mask.filter(ImageFilter.GaussianBlur(blur*self.k))
        layer = Image.new("RGBA", self.big_size, (61, 45, 53, 255))
        layer.putalpha(mask)
        return layer

    def _make_body(self):
        # Light enters from the upper right of the room. The translucent cast
        # shadow extends left, with a tighter contact shadow at the feet.
        canvas = self._shadow(((336, 954), (394, 944), (546, 957),
                               (566, 978), (443, 1000), (328, 985)), 58, 12)
        canvas.alpha_composite(self._shadow(((365, 947), (398, 946),
                                             (401, 953), (365, 958)), 90, 3))
        canvas.alpha_composite(self._shadow(((402, 977), (556, 957),
                                             (561, 965), (411, 990)), 115, 4))
        d = ImageDraw.Draw(canvas)
        self.poly(d, STAND, (159, 113, 112, 255))
        self.poly(d, ((395, 849), (388, 859), (364, 947), (369, 946),
                      (402, 858)), (186, 142, 137, 255))
        self.poly(d, ((369, 946), (393, 946), (393, 952), (366, 952)),
                  (128, 91, 91, 255))
        tl, tr, br, bl = FACE
        back_tl = (tl[0]+DEPTH[0], tl[1]+DEPTH[1])
        back_tr = (tr[0]+DEPTH[0], tr[1]+DEPTH[1])
        back_bl = (bl[0]+DEPTH[0], bl[1]+DEPTH[1])
        # Visible depth on the left, with a pale pink top surface.
        self.poly(d, (back_tl, tl, bl, back_bl), (177, 140, 151, 255))
        self.poly(d, (back_tl, back_tr, tr, tl), (233, 207, 205, 255))
        self.line(d, (back_tl, back_bl), (191, 157, 164, 255), 1.1)
        self.line(d, (back_tl, back_tr), (243, 221, 215, 255), 1.1)
        return canvas

    def _face_texture(self, photo):
        w, h = max(1, round(FACE_W*self.k)), max(1, round(FACE_H*self.k))
        # A subtle warm-to-cool gradient keeps the wood from looking flat.
        gradient = Image.linear_gradient("L").rotate(90, expand=True).resize((w, h))
        face = ImageOps.colorize(gradient, (193, 155, 164), (227, 198, 200)).convert("RGBA")
        d = ImageDraw.Draw(face)
        k = self.k

        def coords(points):
            return [(round(x*k), round(y*k)) for x, y in points]

        def polygon(points, fill):
            d.polygon(coords(points), fill=fill)

        fw, fh = FACE_W, FACE_H
        # Tiny beveled edges give the painted wooden profile real thickness.
        polygon(((0,0),(fw,0),(fw-2,2),(2,2)), (240,217,215,255))
        polygon(((0,0),(2,2),(2,fh-2),(0,fh)), (196,158,168,255))
        polygon(((0,fh),(2,fh-2),(fw-2,fh-2),(fw,fh)), (163,128,140,255))
        polygon(((fw,0),(fw,fh),(fw-2,fh-2),(fw-2,2)), (235,207,210,255))
        # Recessed inner bevel: the top and left are shaded, the opposite
        # edges are lit, with a narrow cream mat between wood and photo.
        b = 13
        inner = 17
        polygon(((b,b),(fw-b,b),(fw-inner,inner),(inner,inner)),
                (155,124,137,255))
        polygon(((b,b),(inner,inner),(inner,fh-inner),(b,fh-b)),
                (171,137,148,255))
        polygon(((b,fh-b),(inner,fh-inner),(fw-inner,fh-inner),(fw-b,fh-b)),
                (241,218,216,255))
        polygon(((fw-b,b),(fw-b,fh-b),(fw-inner,fh-inner),(fw-inner,inner)),
                (219,187,194,255))
        d.rectangle((round(inner*k),round(inner*k),round((fw-inner)*k),
                     round((fh-inner)*k)), fill=(247,237,228,255))
        m = 21
        x0,y0,x1,y1 = (round(m*k),round(m*k),round((fw-m)*k),round((fh-m)*k))
        pw,ph = max(1,x1-x0),max(1,y1-y0)
        if photo is None:
            paper = ImageOps.colorize(Image.linear_gradient("L").resize((pw,ph)),
                                      (255,246,243),(249,228,232)).convert("RGBA")
            face.paste(paper,(x0,y0))
            d = ImageDraw.Draw(face)
            cx, cy = fw/2, m + (fh-2*m)*0.40
            r = 12
            rose = (154,85,109,255)
            d.ellipse((round((cx-r)*k),round((cy-r)*k),round((cx+r)*k),round((cy+r)*k)),
                      outline=rose,width=max(1,round(1.8*k)))
            d.line(coords(((cx-5.5,cy),(cx+5.5,cy))),fill=rose,width=max(1,round(1.9*k)))
            d.line(coords(((cx,cy-5.5),(cx,cy+5.5))),fill=rose,width=max(1,round(1.9*k)))
            f = self.font_loader(13*k,True)
            d.text((cx*k,(cy+34)*k),"add your",font=f,fill=(104,62,77,255),anchor="mm")
            d.text((cx*k,(cy+51)*k),"photo",font=f,fill=(104,62,77,255),anchor="mm")
        else:
            fitted = ImageOps.fit(photo.convert("RGB"),(pw,ph),Image.LANCZOS)
            face.paste(fitted,(x0,y0))
        # A gentle glass edge and a small inner shadow, not a tint over the photo.
        d = ImageDraw.Draw(face)
        d.line((x0,y0,x1,y0),fill=(155,132,133,255),width=max(1,round(0.8*k)))
        d.line((x1,y0,x1,y1),fill=(255,246,237,255),width=max(1,round(0.7*k)))
        return face

    def sprite(self, index):
        key = ("desk_frame", index)
        if key in self.page._frame_cache:
            return self.page._frame_cache[key]
        photo = None if index is None else self.page.photos[index]
        body = self.base.copy()
        face = _project(self._face_texture(photo),self.big_size,
                        [self.local(p) for p in FACE])
        body.alpha_composite(face)
        out = body.resize(self.size,Image.LANCZOS)
        self.page._frame_cache[key] = out
        return out

    def draw(self, scene, fade_seconds, easing):
        page = self.page
        if page.photo_fade is not None and len(page.photos)>1:
            a = self.sprite(page.photo_index)
            b = self.sprite((page.photo_index+1)%len(page.photos))
            sprite = Image.blend(a,b,easing(page.photo_fade/fade_seconds))
        else:
            sprite = self.sprite(page.photo_index if page.photos else None)
        scene.paste(sprite,self.origin,sprite.getchannel("A"))

    def hover(self, scene):
        # Trace the actual tilted frame rather than highlighting an oversized
        # axis-aligned rectangle over the table.
        over = Image.new("RGBA",self.size,(0,0,0,0))
        d = ImageDraw.Draw(over)
        pts = [((x-BOUNDS[0])*self.scale,(y-BOUNDS[1])*self.scale) for x,y in FACE]
        d.line(pts+[pts[0]],fill=(255,211,224,235),
               width=max(2,round(2.8*self.scale)),joint="curve")
        scene.paste(over,self.origin,over.getchannel("A"))


# ===== Pixel Room configuration (native 1920 x 1080 artwork) =====
# This is independent of the Cozy Room's FRAME_SCALE.
PIXEL_FRAME_SCALE = 1.4
PIXEL_FRAME_ANCHOR = (390, 1008)
PIXEL_UNIT = 6
# A straight, front-facing frame. Depth is shown by the wood side and stand,
# not by warping the picture plane.
PIXEL_FACE = ((306, 780), (474, 780), (474, 1008), (306, 1008))
# Open the entire inner rectangle, right up to the wooden rim.
PIXEL_OPENING = (324, 798, 456, 990)
PIXEL_HIT_BOX = (276, 768, 484, 1018)
PIXEL_BOUNDS = (240, 738, 540, 1044)
PIXEL_DEPTH = (-12, -6)

_BITMAP = {
    "A": ("010","101","111","101","101"),
    "D": ("110","101","101","101","110"),
    "P": ("110","101","110","100","100"),
    "I": ("111","010","010","010","111"),
    "C": ("011","100","100","100","011"),
}

def _pixel_text(d, text, center_x, y, color):
    x = round(center_x - (4*len(text)-2)/2)
    for ch in text:
        for row, bits in enumerate(_BITMAP.get(ch, ("000",)*5)):
            for col, bit in enumerate(bits):
                if bit == "1":
                    d.point((x+col, y+row), fill=color)
        x += 4


def _pixel_resize_point(x, y):
    ax, ay = PIXEL_FRAME_ANCHOR
    return (ax+(x-ax)*PIXEL_FRAME_SCALE, ay+(y-ay)*PIXEL_FRAME_SCALE)


class PixelDeskFrame(DeskFrame):
    """Pixel-art wood surround with a separate, sharp, undistorted photograph.

    Only the wood, stand, shadow and empty-state label use the room's
    low-resolution pixel grid. A chosen photo is fitted at actual display
    resolution AFTER scaling the pixel surround.
    """
    def __init__(self, page, font_loader):
        self.page = page
        self.font_loader = font_loader
        room_scale = page.H / REFERENCE_H
        self.scale = room_scale * PIXEL_FRAME_SCALE
        self.k = 1 / PIXEL_UNIT
        ox, oy = _pixel_resize_point(PIXEL_BOUNDS[0], PIXEL_BOUNDS[1])
        self.origin = (round(ox*room_scale), round(oy*room_scale))
        bw = PIXEL_BOUNDS[2] - PIXEL_BOUNDS[0]
        bh = PIXEL_BOUNDS[3] - PIXEL_BOUNDS[1]
        self.big_size = (round(bw*self.k), round(bh*self.k))
        self.size = (max(1, round(bw*self.scale)),
                     max(1, round(bh*self.scale)))
        self.base = self._make_body()
        self.frame_surface = self.base.resize(self.size, Image.Resampling.NEAREST)
        # Map the opening into the finished sprite rather than rendering a
        # photo on the tiny pixel grid. These are half-open rectangle edges.
        x0,y0,x1,y1 = PIXEL_OPENING
        self.photo_box = (
            round((x0-PIXEL_BOUNDS[0])*self.size[0]/bw),
            round((y0-PIXEL_BOUNDS[1])*self.size[1]/bh),
            round((x1-PIXEL_BOUNDS[0])*self.size[0]/bw),
            round((y1-PIXEL_BOUNDS[1])*self.size[1]/bh),
        )

    def local(self, xy):
        return ((xy[0]-PIXEL_BOUNDS[0])*self.k,
                (xy[1]-PIXEL_BOUNDS[1])*self.k)

    def _make_body(self):
        body = Image.new("RGBA", self.big_size, (0,0,0,0))
        # Discrete cast shadow clusters: match the low-resolution room art.
        for points, color in (
            (((270,978),(330,966),(474,978),(516,1002),(504,1026),(312,1020),(270,1002)),(49,42,33,37)),
            (((276,984),(330,978),(474,984),(504,1002),(498,1014),(312,1014),(276,1002)),(50,41,31,54)),
            (((276,984),(312,984),(318,996),(276,996)),(48,36,30,92)),
            (((300,1002),(474,1002),(486,1014),(300,1014)),(46,35,28,110)),
        ):
            layer = Image.new("RGBA", self.big_size, (0,0,0,0))
            self.poly(ImageDraw.Draw(layer), points, color)
            body.alpha_composite(layer)
        d = ImageDraw.Draw(body)

        # A small easel leg behind the straight frame, with a highlighted edge.
        self.poly(d, ((306,852),(318,858),(312,984),(276,990),(276,978)),
                  (115,82,59,255))
        self.poly(d, ((306,852),(300,858),(276,978),(282,984),(312,858)),
                  (164,121,81,255))
        self.poly(d, ((276,984),(312,984),(312,990),(276,990)),
                  (83,61,43,255))

        # Side surfaces add real visual depth without distorting the photo.
        tl,tr,br,bl = PIXEL_FACE
        depth = PIXEL_DEPTH
        btl = (tl[0]+depth[0],tl[1]+depth[1])
        btr = (tr[0]+depth[0],tr[1]+depth[1])
        bbl = (bl[0]+depth[0],bl[1]+depth[1])
        self.poly(d, (btl,tl,bl,bbl), (150,105,74,255))
        self.poly(d, (btl,btr,tr,tl), (215,173,119,255))
        self.line(d, (btl,bbl), (179,132,85,255))

        # Clean rectangular front. Every bevel is one or two pixel blocks.
        x0,y0 = map(round,self.local(tl))
        x1,y1 = map(round,self.local(br))
        x1 -= 1
        y1 -= 1
        d.rectangle((x0,y0,x1,y1), fill=(178,126,91,255))
        d.line((x0,y0,x1,y0), fill=(229,188,139,255))
        d.line((x0,y0,x0,y1-1), fill=(209,160,109,255))
        d.line((x0+1,y1,x1,y1), fill=(112,75,55,255))
        d.line((x1,y0+1,x1,y1), fill=(115,78,58,255))
        d.rectangle((x0+2,y0+2,x1-2,y1-2), fill=(134,91,64,255))
        d.rectangle((x0+3,y0+3,x1-3,y1-3), fill=(232,210,166,255))
        d.line((x0+3,y1-3,x1-3,y1-3), fill=(199,172,130,255))
        d.line((x1-3,y0+3,x1-3,y1-3), fill=(200,174,131,255))

        px0,py0 = map(round,self.local(PIXEL_OPENING[:2]))
        px1,py1 = map(round,self.local(PIXEL_OPENING[2:]))
        d.rectangle((px0,py0,px1-1,py1-1), fill=(221,210,174,255))
        return body

    def sprite(self, index):
        key = ("pixel_desk_frame", index)
        if key in self.page._frame_cache:
            return self.page._frame_cache[key]
        photo = None if index is None else self.page.photos[index]
        if photo is None:
            body = self.base.copy()
            d = ImageDraw.Draw(body)
            ink = (106,79,59,255)
            px0,py0 = map(round,self.local(PIXEL_OPENING[:2]))
            px1,py1 = map(round,self.local(PIXEL_OPENING[2:]))
            cx = (px0+px1-1)//2
            d.line((cx-2,py0+9,cx+2,py0+9), fill=ink)
            d.line((cx,py0+7,cx,py0+11), fill=ink)
            _pixel_text(d,"ADD",cx,py0+15,ink)
            _pixel_text(d,"PIC",cx,py0+22,ink)
            out = body.resize(self.size, Image.Resampling.NEAREST)
        else:
            out = self.frame_surface.copy()
            x0,y0,x1,y1 = self.photo_box
            pw, ph = x1-x0, y1-y0
            if pw > 0 and ph > 0:
                # Fill the entire opening, preserving the photo's aspect ratio.
                # Center-crop extra image area when the proportions differ.
                # The photo is never stretched, warped or pixelated.
                fitted = ImageOps.fit(photo.convert("RGB"), (pw,ph),
                                      Image.Resampling.LANCZOS, centering=(0.5,0.5))
                out.paste(fitted, (x0,y0))
        self.page._frame_cache[key] = out
        return out

    def hover(self, scene):
        over = Image.new("RGBA", self.big_size, (0,0,0,0))
        pts = [self.local(p) for p in PIXEL_FACE]
        ImageDraw.Draw(over).line(pts+[pts[0]], fill=(246,214,159,235), width=1)
        over = over.resize(self.size, Image.Resampling.NEAREST)
        scene.paste(over, self.origin, over.getchannel("A"))


def install(homepage):
    """Install the right frame for the active Cozy or Pixel Room theme."""
    import themes
    cls = homepage.HomePage
    if getattr(cls,"_desk_frame_installed",False):
        return
    original_init = cls.__init__
    original_draw = cls._draw_frame
    original_hover = cls._draw_hover

    @wraps(original_init)
    def init(page,*args,**kwargs):
        original_init(page,*args,**kwargs)
        page._desk_frame = None
        active = getattr(themes,"ACTIVE",{}).get("theme","default")
        if active == "default":
            page._desk_frame = DeskFrame(page,homepage.load_font)
            box,resize,scale=HIT_BOX,_resize_point,FRAME_SCALE
        elif active == "pixel" or getattr(themes,"_pixel_room",lambda key:False)(active):
            page._desk_frame = PixelDeskFrame(page,homepage.load_font)
            box,resize,scale=PIXEL_HIT_BOX,_pixel_resize_point,PIXEL_FRAME_SCALE
        else:
            return
        # HomePage hit tests and tutorial use 877-high base coordinates.
        # The old hanging hotspot is fully replaced in both rooms.
        s = homepage.BASE_H / REFERENCE_H
        x0,y0,x1,y1=box
        x0,y0=resize(x0,y0)
        x1,y1=resize(x1,y1)
        homepage.HOTSPOTS["photo"]=[(x0*s,y0*s,x1*s,y1*s,8*s*scale)]

    @wraps(original_draw)
    def draw(page,scene):
        if getattr(page,"_desk_frame",None) is not None:
            return page._desk_frame.draw(scene,homepage.PHOTO_FADE,homepage.ease_in_out)
        return original_draw(page,scene)

    @wraps(original_hover)
    def hover(page,frame,name):
        if name=="photo" and getattr(page,"_desk_frame",None) is not None:
            return page._desk_frame.hover(frame)
        return original_hover(page,frame,name)

    cls.__init__=init
    cls._draw_frame=draw
    cls._draw_hover=hover
    cls._desk_frame_installed=True
