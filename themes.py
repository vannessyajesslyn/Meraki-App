"""The themes your team can unlock with points, and where their pictures live.

ADD OR CHANGE A THEME HERE. Each theme's pictures go in assets/themes/<id>/,
using the SAME file names as the normal ones in assets/:

    homepage.png  assignments_bg.jpg  projects_bg.jpg  home.png
    tutorial.png  tv_still.jpg  tv_loop.mp4  preview.png (optional, for the shop card)

A theme doesn't need every file: anything missing is taken from assets/ (the
default look). Keep the books, clock, sticky notes and photo-frame wall in the
same places in every homepage picture, because the clickable areas don't move.

    asset(assets_dir, "homepage.png")   ->  the right file for the theme in use
"""
import os

THEMES = [
    # id (= folder name)  shown name    cost   one line for the shop card        card colour if no art yet
    dict(id="default",  name="Cozy Room",  cost=0,   blurb="The original Meraki room.",     color=(255, 209, 220)),
    dict(id="pixel",    name="Pixel Room", cost=150, blurb="Cozy retro room.", color=(60, 64, 110)),
]
BY_ID = {t["id"]: t for t in THEMES}

ACTIVE = {"theme": "default"}           # set by the controller before pages load pictures


def set_active(theme_id):
    ACTIVE["theme"] = theme_id if theme_id in BY_ID else "default"


def theme_dir(assets_dir, theme_id):
    return os.path.join(assets_dir, "themes", theme_id)


def asset(assets_dir, name, theme_id=None):
    """Path of picture `name` for the theme in use, or the default one in assets/."""
    theme_id = theme_id or ACTIVE["theme"]
    if theme_id != "default":
        themed = os.path.join(theme_dir(assets_dir, theme_id), name)
        if os.path.exists(themed):
            return themed
    return os.path.join(assets_dir, name)


def has_art(assets_dir, theme_id):
    """True if this theme's folder has any pictures yet."""
    return theme_id == "default" or os.path.isdir(theme_dir(assets_dir, theme_id))


def preview_path(assets_dir, theme_id):
    """Picture for the shop card: preview.png, else the theme's homepage, else None."""
    for name in ("preview.png", "homepage.png"):
        p = os.path.join(theme_dir(assets_dir, theme_id), name)
        if os.path.exists(p):
            return p
    return os.path.join(assets_dir, "homepage.png") if theme_id == "default" else None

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
