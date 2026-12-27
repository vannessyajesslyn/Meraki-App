"""Install the Cozy Room desk frame without replacing other project code."""
import ast
import shutil
from pathlib import Path

MARKER = "# Meraki standing desk frame"
HOOK = (
    "\n" + MARKER + "\n"
    "import homepage as _meraki_desk_homepage\n"
    "from standing_photo import install as _install_meraki_desk_frame\n"
    "_install_meraki_desk_frame(_meraki_desk_homepage)\n\n"
)


def patch_launcher(launcher):
    launcher = Path(launcher)
    original = launcher.read_text(encoding="utf-8-sig")
    if MARKER in original:
        print("Standing desk frame is already installed.")
        return False
    tree = ast.parse(original, filename=str(launcher))
    guard = None
    for node in tree.body:
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if (isinstance(test,ast.Compare) and isinstance(test.left,ast.Name)
                and test.left.id=="__name__" and len(test.comparators)==1
                and isinstance(test.ops[0],ast.Eq)
                and isinstance(test.comparators[0],ast.Constant)
                and test.comparators[0].value=="__main__"):
            guard = node
            break
    if guard is None:
        raise RuntimeError("Could not find the app's main guard. Nothing was changed.")
    # Insert after the existing home and Pixel Room monkeypatches have loaded.
    lines = original.splitlines(keepends=True)
    lines.insert(guard.lineno-1, HOOK)
    updated = "".join(lines)
    compile(updated, str(launcher), "exec")
    backup = launcher.with_name("gl_meraki.py.before_desk_frame")
    if not backup.exists():
        shutil.copy2(launcher,backup)
    temp = launcher.with_suffix(".desk-frame.tmp")
    temp.write_text(updated,encoding="utf-8")
    temp.replace(launcher)
    print("Standing desk frame installed! Backup:",backup.name)
    return True


if __name__ == "__main__":
    root=Path(__file__).resolve().parent
    launcher=root/"gl_meraki.py"
    helper=root/"standing_photo.py"
    if not launcher.is_file() or not helper.is_file():
        raise SystemExit("Copy both files into the folder that contains gl_meraki.py first.")
    try:
        patch_launcher(launcher)
    except (OSError,SyntaxError,RuntimeError) as exc:
        raise SystemExit(f"Meraki: {exc}")
