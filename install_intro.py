"""Add the opening animation to the existing launcher without replacing it."""
import ast
import shutil
from pathlib import Path

MARKER="# Meraki soft opening intro"
HOOK=("\n"+MARKER+"\n"
      "import homepage as _meraki_intro_homepage\n"
      "from meraki_intro import install as _install_meraki_intro\n"
      "_install_meraki_intro(_meraki_intro_homepage)\n\n")


def patch_launcher(launcher):
    launcher=Path(launcher)
    original=launcher.read_text(encoding="utf-8-sig")
    if MARKER in original:
        print("Meraki opening intro is already installed.")
        return False
    tree=ast.parse(original,filename=str(launcher))
    guard=None
    for node in tree.body:
        if not isinstance(node,ast.If):
            continue
        test=node.test
        if isinstance(test,ast.Compare) and isinstance(test.left,ast.Name) and test.left.id=="__name__" and len(test.ops)==1 and isinstance(test.ops[0],ast.Eq) and len(test.comparators)==1 and isinstance(test.comparators[0],ast.Constant) and test.comparators[0].value=="__main__":
            guard=node
            break
    if guard is None:
        raise RuntimeError("Could not find the launcher entry point; no changes made.")
    lines=original.splitlines(keepends=True)
    lines.insert(guard.lineno-1,HOOK)
    updated="".join(lines)
    compile(updated,str(launcher),"exec")
    backup=launcher.with_name("gl_meraki.py.before_intro")
    if not backup.exists():
        shutil.copy2(launcher,backup)
    temp=launcher.with_suffix(".intro.tmp")
    temp.write_text(updated,encoding="utf-8")
    temp.replace(launcher)
    print("Meraki opening intro installed! Original launcher backed up:",backup.name)
    return True


if __name__=="__main__":
    root=Path(__file__).resolve().parent
    launcher=root/"gl_meraki.py"
    if not launcher.is_file() or not (root/"meraki_intro.py").is_file():
        raise SystemExit("Copy both Python files into the folder beside gl_meraki.py first.")
    try:
        patch_launcher(launcher)
    except (OSError,RuntimeError,SyntaxError) as exc:
        raise SystemExit("Meraki: "+str(exc))
