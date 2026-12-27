from pathlib import Path
import shutil
r=Path(__file__).resolve().parent
h=r/'homepage.py'; t=r/'themes.py'
s=h.read_text(encoding='utf-8-sig'); u=t.read_text(encoding='utf-8-sig')
if '# Pixel integration' in s: raise SystemExit('Already installed')
if 'def preview_path(' not in u or 'def has_art(' not in u: raise SystemExit('Different themes.py; no changes')
a=s.index('        bg_path = os.path.join(assets_dir, "background_1.png")'); b=s.index('        with Image.open(bg_path)',a)
s=s[:a]+'''        # Pixel integration
        global SCREEN_CENTER
        import themes
        if not hasattr(HomePage, '_cozy_layout'):
            HomePage._cozy_layout = HOTSPOTS.copy(), SCREEN_CENTER
        original, SCREEN_CENTER = HomePage._cozy_layout
        HOTSPOTS.update(original)
        pixel = themes._pixel_room(themes.ACTIVE['theme'])
        if pixel:
            HOTSPOTS.update(timer=[(1220,580,1425,793,12)],
                            projects=[(992,222,1530,367,8)],
                            assignments=[(842,0,1279,221,8),(1290,80,1550,221,8)])
            SCREEN_CENTER = (961,483)
        bg_path = themes._room_file(assets_dir,pixel,False)
'''+s[b:]; a=s.index('        self.video_path = os.path.join('); b=s.index('        if ENABLE_VIDEO:',a);s=s[:a]+'''        self.video_path = themes._room_file(assets_dir,pixel,True)

'''+s[b:];u+='''
import os
_previous_art, _previous_preview = has_art, preview_path

def _pixel_room(key):
    return key == 'pixel' or BY_ID.get(key,{}).get('name','').lower() == 'pixel room'

def _room_file(folder,pixel,video):
    n = '2' if pixel else '1'
    names = ['moving_background_'+n+'.mp4','moving_bg_'+n+'.mp4'] if video else ['background_'+n+'.png','background_'+n+'.jpg','background_'+n+'.webp']
    return next((os.path.join(folder,x) for x in names if os.path.isfile(os.path.join(folder,x))),os.path.join(folder,names[0]))

def has_art(assets_dir,theme_id):
    if _pixel_room(theme_id): return os.path.isfile(_room_file(assets_dir,True,False))
    return _previous_art(assets_dir,theme_id)

def preview_path(assets_dir,theme_id):
    if theme_id=='default' or _pixel_room(theme_id):
        p=_room_file(assets_dir,_pixel_room(theme_id),False)
        if os.path.isfile(p): return p
    return _previous_preview(assets_dir,theme_id)
'''
for p,x in [(h,s),(t,u)]: compile(x,str(p),'exec');shutil.copy2(p,str(p)+'.before_pixel')
for p,x in [(h,s),(t,u)]:p.write_text(x,encoding='utf-8')
print('Pixel layout installed')
