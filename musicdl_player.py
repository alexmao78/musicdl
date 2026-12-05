'''
Function:
    MusicDL with Online Playback - 增强版音乐下载器（支持在线试听）
Author:
    Based on CharlesPikachu/musicdl, enhanced with playback features
'''
import sys
import os
import webbrowser
import subprocess
import platform
from threading import Thread

# Import musicdl core
try:
    from musicdl.modules.common.musicclient import BaseMusicClient
    from musicdl.modules.utils.songsinfo import SongInfo
except ImportError:
    try:
        from .modules.common.musicclient import BaseMusicClient
        from .modules.utils.songsinfo import SongInfo
    except ImportError:
        BaseMusicClient = None
        SongInfo = None


class MusicPlayer:
    """在线音乐播放器 - 支持多种播放后端"""
    
    def __init__(self):
        self.current_player = None
        self.is_playing = False
        self.backend = self._detect_backend()
    
    def _detect_backend(self) -> str:
        """检测可用的播放后端"""
        system = platform.system().lower()
        
        # Windows
        if system == 'windows':
            # 尝试使用 ffplay (ffmpeg)
            if self._find_executable('ffplay'):
                return 'ffplay'
            # 尝试使用 mpg123
            if self._find_executable('mpg123'):
                return 'mpg123'
            # 使用 Windows Media Player / PowerShell
            return 'powershell'
        
        # macOS
        elif system == 'darwin':
            if self._find_executable('afplay'):
                return 'afplay'
            if self._find_executable('ffplay'):
                return 'ffplay'
            return 'afplay'
        
        # Linux
        else:
            if self._find_executable('ffplay'):
                return 'ffplay'
            if self._find_executable('mpg123'):
                return 'mpg123'
            if self._find_executable('play'):  # sox
                return 'sox'
            return 'ffplay'
    
    def _find_executable(self, name: str) -> bool:
        """查找可执行文件"""
        from shutil import which
        return which(name) is not None
    
    def play_url(self, url: str, title: str = "") -> bool:
        """播放在线音频 URL"""
        if not url:
            print("  没有可用的音频链接")
            return False
        
        print(f"\n  🔊 正在播放: {title or url[:50]}...")
        print(f"     (按 Ctrl+C 停止)\n")
        
        try:
            if self.backend == 'ffplay':
                return self._play_ffplay(url)
            elif self.backend == 'mpg123':
                return self._play_mpg123(url)
            elif self.backend == 'afplay':
                return self._play_afplay(url)
            elif self.backend == 'powershell':
                return self._play_powershell(url)
            else:
                # 后备方案：用浏览器打开
                webbrowser.open(url)
                print("  已在浏览器中打开")
                return True
        except KeyboardInterrupt:
            print("\n  ⏹ 已停止播放")
            return True
        except Exception as e:
            print(f"  ❌ 播放失败: {e}")
            # 尝试用浏览器打开
            try:
                webbrowser.open(url)
                print("  已用浏览器打开")
                return True
            except:
                return False
    
    def _play_ffplay(self, url: str) -> bool:
        """使用 ffplay 播放"""
        self.is_playing = True
        try:
            subprocess.run(
                ['ffplay', '-nodisp', '-autoexit', '-loglevel', 'quiet', url],
                check=False
            )
        finally:
            self.is_playing = False
        return True
    
    def _play_mpg123(self, url: str) -> bool:
        """使用 mpg123 播放"""
        self.is_playing = True
        try:
            subprocess.run(
                ['mpg123', url],
                check=False
            )
        finally:
            self.is_playing = False
        return True
    
    def _play_afplay(self, url: str) -> bool:
        """使用 afplay (macOS) 播放"""
        self.is_playing = True
        try:
            subprocess.run(
                ['afplay', url],
                check=False
            )
        finally:
            self.is_playing = False
        return True
    
    def _play_powershell(self, url: str) -> bool:
        """使用 PowerShell 播放 (Windows)"""
        self.is_playing = True
        script = f'''
$audioPlayer = New-Object System.Media.SoundPlayer
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try {{
    $webClient = New-Object System.Net.WebClient
    $tempFile = [System.IO.Path]::Combine([System.IO.Path]::GetTempPath(), "musicdl_temp.mp3")
    $webClient.DownloadFile("{url}", $tempFile)
    
    # 使用 Windows Media Player COM 对象
    $wmp = New-Object -ComObject WMPlayer.OCX
    $wmp.URL = "file:///$tempFile"
    $wmp.controls.play()
    
    # 等待播放结束或用户中断
    while ($wmp.currentMedia && $wmp.playState -eq 2) {{
        Start-Sleep -Milliseconds 500
    }}
    
    Remove-Item $tempFile -ErrorAction SilentlyContinue
}} catch {{
    Write-Host "播放错误: ${{_}}.Exception.Message"
}}
'''
        try:
            subprocess.run(
                ['powershell', '-NoProfile', '-Command', script],
                check=False
            )
        finally:
            self.is_playing = False
        return True
    
    def stop(self):
        """停止播放"""
        self.is_playing = False


def play_song_interactive(song_info, player: MusicPlayer):
    """交互式播放歌曲 - 选择音源后播放"""
    print(f"\n{'='*50}")
    print(f"  🎵 {song_info.song_name} - {song_info.singers}")
    print(f"  专辑: {song_info.album}")
    print(f"  时长: {song_info.duration}")
    print(f"{'='*50}\n")
    
    # 获取可用的播放链接
    urls = []
    try:
        if hasattr(song_info, 'play_urls') and song_info.play_urls:
            urls = list(song_info.play_urls.values()) if isinstance(song_info.play_urls, dict) else list(song_info.play_urls)
        elif hasattr(song_info, 'url') and song_info.url:
            urls = [song_info.url]
        elif hasattr(song_info, 'parse') :
            # 尝试解析播放链接
            parse_result = song_info.parse() if callable(song_info.parse) else None
            if parse_result and hasattr(parse_result, 'url'):
                urls = [parse_result.url]
    except Exception as e:
        print(f"  获取播放链接失败: {e}")
    
    if not urls:
        print("  ⚠️  未找到在线播放链接，尝试下载后播放...")
        return False
    
    # 显示可用音源
    print("  可用音源:")
    for i, url in enumerate(urls[:5], 1):
        source_name = "未知"
        try:
            if hasattr(song_info, 'source'):
                source_name = song_info.source.replace('MusicClient', '')
        except:
            pass
        print(f"    {i}. {source_name}")
    
    if len(urls) > 1:
        choice = input(f"\n  选择音源 (1-{min(len(urls),5)}, 默认1): ").strip()
        if choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(urls):
                url = urls[idx]
            else:
                url = urls[0]
        else:
            url = urls[0]
    else:
        url = urls[0]
    
    # 播放
    return player.play_url(url, title=f"{song_info.song_name} - {song_info.singers}")


def enhanced_cmdui(music_client, player: MusicPlayer = None):
    """增强版命令行界面 - 支持在线播放和下载"""
    
    if player is None:
        player = MusicPlayer()
    
    from rich.console import Console
    console = Console()
    
    while True:
        music_client.printbasicinfo()
        
        # 显示增强版菜单
        print("\n" + "="*50)
        print("  🎵 MusicDL+ 增强版")
        print("="*50)
        print("  [1] 搜索歌曲")
        print("  [2] 在线试听 (播放)")
        print("  [3] 下载歌曲")
        print("  [4] 下载歌单")
        print("  [r] 重新开始")
        print("  [q] 退出")
        print("="*50)
        
        choice = input("\n  请选择 (1-4): ").strip().lower()
        
        if choice == 'q':
            print("\n  再见！👋\n")
            break
        
        elif choice == 'r':
            continue
        
        elif choice in ('1', '2', '3'):
            keyword = input("  请输入搜索关键词: ").strip()
            if not keyword:
                continue
            
            # 搜索
            search_results = music_client.search(keyword=keyword)
            
            # 显示搜索结果
            selected_song_infos = music_client.printandselectsearchresults(search_results=search_results)
            
            if not selected_song_infos:
                print("  未选择歌曲")
                continue
            
            # 根据选择执行操作
            if choice == '1':
                # 搜索后显示选项
                print("\n  [p] 在线播放  [d] 下载  [q] 取消")
                action = input("  请选择: ").strip().lower()
                
                if action == 'p':
                    for song_info in selected_song_infos:
                        play_song_interactive(song_info, player)
                elif action == 'd':
                    # 处理剧集
                    final_song_infos = []
                    for song_info in selected_song_infos:
                        if hasattr(song_info, 'episodes') and song_info.episodes:
                            final_song_infos.extend(
                                music_client.printandselectsearchresults({song_info.source: song_info.episodes})
                            )
                        else:
                            final_song_infos.append(song_info)
                    music_client.download(final_song_infos)
                elif action == 'q':
                    continue
            
            elif choice == '2':
                # 直接播放选中的歌曲
                for song_info in selected_song_infos:
                    play_song_interactive(song_info, player)
            
            elif choice == '3':
                # 直接下载
                final_song_infos = []
                for song_info in selected_song_infos:
                    if hasattr(song_info, 'episodes') and song_info.episodes:
                        final_song_infos.extend(
                            music_client.printandselectsearchresults({song_info.source: song_info.episodes})
                        )
                    else:
                        final_song_infos.append(song_info)
                music_client.download(final_song_infos)
        
        elif choice == '4':
            playlist_url = input("  请输入歌单 URL: ").strip()
            if not playlist_url:
                continue
            
            song_infos = music_client.parseplaylist(playlist_url)
            if not song_infos:
                print("  未解析到歌曲")
                continue
            
            print(f"\n  找到 {len(song_infos)} 首歌曲")
            print("  [p] 播放全部  [d] 下载全部  [q] 取消")
            action = input("  请选择: ").strip().lower()
            
            if action == 'p':
                for i, song_info in enumerate(song_infos, 1):
                    print(f"\n  [{i}/{len(song_infos)}]", end="")
                    play_song_interactive(song_info, player)
            elif action == 'd':
                music_client.download(song_infos)
        
        else:
            print("  无效选择")


def main():
    """主入口 - 增强版"""
    import click
    
    @click.command()
    @click.version_option('1.0.0')
    @click.option('-k', '--keyword', default=None, help='搜索关键词')
    @click.option('-p', '--playlist-url', default=None, help='歌单 URL')
    @click.option('-m', '--music-sources', default=None, help='音乐源 (逗号分隔)')
    @click.option('--play/--no-play', default=True, help='启用在线播放功能')
    def MusicClientCMD(keyword, playlist_url, music_sources, play):
        """MusicDL+ - 支持在线播放和下载的音乐工具"""
        
        from musicdl import MusicClient, DEFAULT_MUSIC_SOURCES
        
        # 初始化播放器
        player = MusicPlayer() if play else None
        
        # 解析音乐源
        if music_sources:
            sources = [ms.strip() for ms in music_sources.replace(' ', '').split(',') if ms.strip()]
        else:
            sources = DEFAULT_MUSIC_SOURCES
        
        # 创建音乐客户端
        music_client = MusicClient(music_sources=sources)
        
        # 根据参数执行
        if keyword is None and playlist_url is None:
            # 交互式界面
            enhanced_cmdui(music_client, player)
        
        elif playlist_url:
            print(music_client)
            song_infos = music_client.parseplaylist(playlist_url)
            if play:
                for song_info in song_infos:
                    play_song_interactive(song_info, player)
            else:
                music_client.download(song_infos)
        
        elif keyword:
            print(music_client)
            search_results = music_client.search(keyword=keyword)
            selected = music_client.printandselectsearchresults(search_results=search_results)
            
            if play:
                for song_info in selected:
                    play_song_interactive(song_info, player)
            else:
                final = []
                for si in selected:
                    if hasattr(si, 'episodes') and si.episodes:
                        final.extend(music_client.printandselectsearchresults({si.source: si.episodes}))
                    else:
                        final.append(si)
                music_client.download(final)
    
    MusicClientCMD()


if __name__ == '__main__':
    main()
