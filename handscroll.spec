# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for Hand Scroll Controller.
# Author: Umayr Habib (https://github.com/Umayrhabib343)
#
# Builds the camera-usage description INTO Info.plist before signing, so the
# ad-hoc code signature stays valid and macOS will grant camera access.

from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
# pyautogui drives the scroll on macOS through the pyobjc Quartz/AppKit
# bridge, so those must be bundled explicitly.
hiddenimports = [
    'pyautogui', 'numpy', 'AppKit', 'Quartz', 'Foundation', 'objc', 'Cocoa',
    'AVFoundation', 'CoreMedia',
    'pymsgbox', 'pyscreeze', 'pytweening', 'mouseinfo', 'rumps',
]

for pkg in ('mediapipe', 'cv2', 'pyautogui', 'Quartz', 'rumps'):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

# Plain ad-hoc signing (codesign_identity=None), NO hardened runtime and NO
# entitlements. A self-signed/untrusted cert plus hardened runtime makes macOS
# (a) reject the app under Gatekeeper when launched via LaunchServices and
# (b) refuse to present the camera prompt. A locally-built, non-quarantined
# ad-hoc app launches fine via `open` and CAN show the TCC camera prompt.
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='Hand Scroll Controller',
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    codesign_identity=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    name='Hand Scroll Controller',
)

app = BUNDLE(
    coll,
    name='Hand Scroll Controller.app',
    bundle_identifier='com.handscroll.controller',
    info_plist={
        'NSCameraUsageDescription':
            'Hand Scroll Controller uses your camera to detect hand gestures for scrolling.',
        # NOT a pure LSUIElement agent — such apps cannot present the camera
        # permission prompt. We instead become an "accessory" app at runtime
        # (see main.py), which hides the Dock icon but can still prompt.
        'LSUIElement': False,
        'CFBundleName': 'Hand Scroll Controller',
    },
)
