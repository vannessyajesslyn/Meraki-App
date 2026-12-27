import sys
import subprocess
from pathlib import Path

# ==========================================
# PROJECT SETTINGS
# ==========================================

APP_NAME = "Meraki"
MAIN_FILE = "gl_meraki.py"

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
DIST_DIR = BASE_DIR / "dist"
BUILD_DIR = BASE_DIR / "build"

# ==========================================
# INSTALL PYINSTALLER
# ==========================================

try:
    import PyInstaller
except ImportError:
    print("Installing PyInstaller...")

    subprocess.check_call([
        sys.executable,
        "-m",
        "pip",
        "install",
        "pyinstaller"
    ])

# ==========================================
# BUILD FUNCTION
# ==========================================

def build():

    print("=" * 50)
    print("BUILDING MERAKI APPLICATION")
    print("=" * 50)

    # Check gl_meraki.py
    if not (BASE_DIR / MAIN_FILE).is_file():
        print("ERROR: gl_meraki.py not found!")
        sys.exit(1)

    # Check assets
    if not ASSETS_DIR.is_dir():
        print("ERROR: assets folder not found!")
        sys.exit(1)

    # PyInstaller command
    command = [
        sys.executable,
        "-m",
        "PyInstaller",

        # Build settings
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        "--icon", str(ASSETS_DIR / "meraki.ico"),

        # Application name
        "--name", APP_NAME,

        # Output directories
        "--distpath", str(DIST_DIR),
        "--workpath", str(BUILD_DIR),
        "--specpath", str(BASE_DIR),

        # Include entire assets folder
        "--add-data", f"{ASSETS_DIR};assets",

        # Include project directory
        "--paths", str(BASE_DIR),

        # Python modules
        "--hidden-import", "assignments_page",
        "--hidden-import", "controller",
        "--hidden-import", "homepage",
        "--hidden-import", "page_kit",
        "--hidden-import", "projects_page",
        "--hidden-import", "rewards",
        "--hidden-import", "themes_page",
        "--hidden-import", "themes",
        "--hidden-import", "timer_page",

        # Main application
        str(BASE_DIR / MAIN_FILE)
    ]

    # Start building
    try:
        subprocess.run(
            command,
            cwd=BASE_DIR,
            check=True
        )

        print("\n" + "=" * 50)
        print("BUILD SUCCESSFUL!")
        print("=" * 50)

        exe_path = DIST_DIR / APP_NAME / f"{APP_NAME}.exe"

        print(f"\nApplication: {exe_path}")

        # Automatically open output folder
        if sys.platform == "win32":
            import os
            os.startfile(str(exe_path.parent))

    except subprocess.CalledProcessError:
        print("\nBUILD FAILED!")
        print("Check the terminal for errors.")
        sys.exit(1)


# ==========================================
# RUN
# ==========================================

if __name__ == "__main__":
    build()