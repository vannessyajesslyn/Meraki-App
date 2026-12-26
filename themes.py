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
    dict(id="night",    name="Night Study", cost=150, blurb="Lamp light and a starry window.", color=(60, 64, 110)),
    dict(id="winter",   name="Snow Day",   cost=300, blurb="Soft blues and falling snow.",   color=(196, 220, 240)),
    dict(id="sakura",   name="Sakura",     cost=500, blurb="Pink blossoms everywhere.",      color=(250, 196, 214)),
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
