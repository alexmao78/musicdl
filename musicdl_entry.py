#!/usr/bin/env python3
'''
MusicDL+ - 音乐下载 & 在线播放工具
基于 CharlesPikachu/musicdl 增强版

功能:
  • 搜索网易云、QQ音乐、酷狗等数十个平台
  • 在线试听（无需下载直接播放）
  • 下载到本地（支持无损 FLAC/WAV）
  • 歌单批量下载/播放

用法:
  python musicdl_entry.py              # 交互式菜单
  python musicdl_entry.py -k "周杰伦"   # 搜索并播放
  python musicdl_entry.py -k "歌名" --no-play  # 只下载不播放
'''

import sys
import os

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def main():
    try:
        from musicdl_player import main as player_main
        player_main()
    except ImportError as e:
        print(f"❌ 导入失败: {e}")
        print("\n请确保 musicdl 包已正确安装:")
        print("   pip install musicdl")
        print("\n或者检查项目结构是否正确。")
        sys.exit(1)


if __name__ == '__main__':
    main()
