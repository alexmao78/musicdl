"""Build MusicDL+ Lite exe - 精简版，只依赖 requests + rich"""
import subprocess, sys, os

def main():
    try:
        import PyInstaller
        print(f"PyInstaller {PyInstaller.__version__}")
    except ImportError:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])

    script = os.path.join(r"E:\群晖docker", "musicdl_lite.py")
    print(f"\nBuilding {script}...")

    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onedir',
        '--name', 'MusicDL+',
        '--clean',
        '--noconfirm',
        '--collect-all', 'rich',
        '--collect-all', 'requests',
        script
    ]

    result = subprocess.run(cmd, cwd=r"E:\群晖docker")

    if result.returncode == 0:
        exe = os.path.join(r"E:\群晖docker", "dist", "MusicDL+", "MusicDL+.exe")
        if os.path.exists(exe):
            size_mb = sum(os.path.getsize(os.path.join(dp, f))
                          for dp, dn, fn in os.walk(r"E:\群晖docker\dist\MusicDL+")
                          for f in fn) / 1024 / 1024
            print(f"\n✅ Success! {exe}")
            print(f"   Total size: {size_mb:.1f} MB")
        else:
            print(f"\n❌ EXE not found")
    else:
        print(f"\n❌ Build failed")

if __name__ == '__main__':
    main()
