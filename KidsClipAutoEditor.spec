# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = [('config/*', 'config'), ('gui/*', 'gui'), ('core/*', 'core'), ('utils/*', 'utils')]
binaries = []
hiddenimports = ['customtkinter', 'librosa', 'sklearn', 'sklearn.cluster', 'sklearn.utils._cython_blas', 'sklearn.neighbors.typedefs', 'sklearn.neighbors._partition_nodes', 'sklearn.tree._utils', 'scipy.ndimage', 'scipy.spatial.distance', 'soundfile', 'moviepy', 'moviepy.video.fx', 'cv2', 'PIL', 'numpy', 'ffmpeg', 'google.generativeai', 'google.ai.generativelanguage', 'google.auth', 'google_auth_oauthlib', 'googleapiclient', 'googleapiclient.discovery', 'googleapiclient.http']
tmp_ret = collect_all('customtkinter')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('librosa')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('soundfile')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('moviepy')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('google.generativeai')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['matplotlib', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6', 'torch', 'tensorflow', 'pandas', 'jupyter', 'notebook', 'IPython', 'sphinx', 'docutils', 'pytest', 'sqlalchemy', 'flask', 'django', 'lxml', 'paramiko'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='KidsClipAutoEditor',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets\\icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='KidsClipAutoEditor',
)
