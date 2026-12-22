# used by build.bat
a = Analysis(['app.py'], datas=[('anchor.png', '.'), ('icon.ico', '.'), ('on.ico', '.'), ('off.ico', '.'), ('models', 'models'), ('font', 'font')], excludes=['unittest', 'pydoc'])
a.binaries = [b for b in a.binaries if 'videoio_ffmpeg' not in b[0]]    # video codecs, not used
# no UPX: packed programs set off virus scanners. No uac_admin: it never needs administrator rights
exe = EXE(PYZ(a.pure), a.scripts, a.binaries, a.datas, name='PriceOverlay', icon='icon.ico', console=False, upx=False)
