'''
Build script for MusicDL+ - 打包成 Windows exe
使用 PyInstaller 将 musicdl_player.py 打包为可执行文件
'''

import subprocess
import sys
import os

def check_pyinstaller():
    """检查 PyInstaller 是否已安装"""
    try:
        import PyInstaller
        print(f"✅ PyInstaller {PyInstaller.__version__} 已安装")
        return True
    except ImportError:
        print("❌ PyInstaller 未安装，正在安装...")
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 'pyinstaller'])
        return True

def build_exe():
    """构建 exe 文件"""
    
    script = os.path.join(os.path.dirname(__file__), 'musicdl_entry.py')
    
    if not os.path.exists(script):
        print(f"❌ 找不到 {script}")
        return False
    
    print(f"\n🔨 开始打包: {script}")
    print("   (这可能需要几分钟...)\n")
    
    cmd = [
        sys.executable, '-m', 'PyInstaller',
        '--onefile',           # 单文件
        '--name', 'MusicDL+',  # 输出文件名
        '--clean',             # 清理临时文件
        '--noconfirm',         # 不确认覆盖
        '--hidden-import', 'musicdl',
        '--hidden-import', 'musicdl.modules',
        '--hidden-import', 'click',
        '--hidden-import', 'rich',
        script
    ]
    
    print(f"   命令: {' '.join(cmd)}\n")
    
    try:
        result = subprocess.run(cmd, capture_output=False)
        if result.returncode == 0:
            exe_path = os.path.join(os.path.dirname(__file__), 'dist', 'MusicDL+.exe')
            print(f"\n✅ 打包成功!")
            print(f"   输出: {exe_path}")
            return True
        else:
            print(f"\n❌ 打包失败 (exit code {result.returncode})")
            return False
    except Exception as e:
        print(f"\n❌ 打包出错: {e}")
        return False

if __name__ == '__main__':
    check_pyinstaller()
    build_exe()
