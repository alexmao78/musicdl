#!/usr/bin/env python3
"""
MusicDL+ Lite - 精简版音乐下载 & 在线播放工具
只依赖 requests + rich，无 curl_cffi / av / lxml 等重型库

支持源: QQ音乐 | 网易云 | 酷我 | 咪咕
"""

import os
import re
import sys
import json
import time
import random
import hashlib
import platform
import subprocess
import webbrowser
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlencode

import requests
from rich.console import Console
from rich.table import Table

console = Console()


# ──────────────────────────────────────────────
# 歌曲信息
# ──────────────────────────────────────────────
@dataclass
class Song:
    source: str = ""
    song_name: str = ""
    singers: str = ""
    album: str = ""
    duration_s: int = 0
    file_size_bytes: int = 0
    ext: str = "mp3"
    download_url: str = ""
    quality: str = ""
    _mid: str = ""
    _extra: dict = field(default_factory=dict)

    @property
    def duration(self) -> str:
        if self.duration_s <= 0: return "--:--"
        m, s = divmod(self.duration_s, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

    @property
    def file_size(self) -> str:
        if self.file_size_bytes <= 0: return "--"
        mb = self.file_size_bytes / 1024 / 1024
        return f"{mb:.1f} MB" if mb >= 1 else f"{self.file_size_bytes / 1024:.0f} KB"

    @property
    def valid(self) -> bool:
        return bool(self.download_url and self.download_url.startswith("http"))


# ──────────────────────────────────────────────
# 音乐源基类
# ──────────────────────────────────────────────
class MusicSource:
    name = "Base"
    display_name = "Base"

    def search(self, keyword: str, limit: int = 10) -> list[Song]:
        raise NotImplementedError

    def get_download_url(self, song: Song) -> Optional[str]:
        return None


# ──────────────────────────────────────────────
# QQ 音乐 (u.y.qq.com)
# ──────────────────────────────────────────────
class QQMusicSource(MusicSource):
    name = "QQ"
    display_name = "QQ音乐"

    def search(self, keyword: str, limit: int = 10) -> list[Song]:
        songs = []
        try:
            searchid = hashlib.md5(f"{random.random()}".encode()).hexdigest()
            payload = {
                "comm": {"ct": 24, "cv": 0, "uid": 0},
                "req": {
                    "module": "music.search.SearchCgiService",
                    "method": "DoSearchForQQMusicMobile",
                    "param": {
                        "searchid": searchid,
                        "query": keyword,
                        "search_type": 0,
                        "num_per_page": limit,
                        "page_num": 1,
                        "highlight": 1,
                    },
                },
            }
            resp = requests.post(
                "https://u.y.qq.com/cgi-bin/musicu.fcg",
                data=payload,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
                    "Referer": "https://y.qq.com/",
                    "Origin": "https://y.qq.com/",
                },
                timeout=15,
            )
            data = resp.json()
            body = (
                data.get("data", {})
                .get("music.search.SearchCgiService.DoSearchForQQMusicMobile", {})
                .get("data", {})
            )
            items = (body.get("body") or {}).get("item_song", []) if isinstance(body.get("body"), dict) else body.get("item_song", [])
            for item in items[:limit]:
                mid = item.get("mid") or item.get("songmid", "")
                singers = ", ".join(
                    s.get("name", "") for s in (item.get("singer") or []) if isinstance(s, dict)
                )
                album = (item.get("album") or {}).get("title", "") if isinstance(item.get("album"), dict) else item.get("albumname", "")
                songs.append(Song(
                    source=self.name,
                    song_name=item.get("title") or item.get("songname", ""),
                    singers=singers,
                    album=album,
                    duration_s=int(item.get("interval") or 0),
                    _mid=mid,
                ))
        except Exception as e:
            console.print(f"[dim]QQ音乐搜索失败: {e}[/dim]")
        return songs

    def get_download_url(self, song: Song) -> Optional[str]:
        mid = song._mid
        if not mid:
            return None
        for quality, qname in [(8, "SQ"), (6, "HQ"), (4, "LQ")]:
            try:
                resp = requests.get(
                    "https://api.vkeys.cn/music/tencent/song/link",
                    params={"mid": mid, "quality": quality},
                    headers={"User-Agent": "Mozilla/5.0"},
                    timeout=15,
                )
                url = (resp.json().get("data") or {}).get("url", "")
                if url and url.startswith("http"):
                    song.download_url = url
                    song.quality = qname
                    return url
            except Exception:
                continue
        return None


# ──────────────────────────────────────────────
# 网易云音乐 (music.163.com) - 用 GET 请求
# ──────────────────────────────────────────────
class NeteaseSource(MusicSource):
    name = "Netease"
    display_name = "网易云音乐"

    def search(self, keyword: str, limit: int = 10) -> list[Song]:
        songs = []
        try:
            # 用旧版 API（/api/search/get），返回完整的 artists/album/duration
            resp = requests.get(
                "https://music.163.com/api/search/get",
                params={"s": keyword, "type": 1, "limit": limit, "offset": 0},
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
                    "Referer": "https://music.163.com/",
                },
                timeout=15,
            )
            data = resp.json()
            result = data.get("result") or {}
            # 旧版 API: result 是 dict，含 songs 字段
            if isinstance(result, dict):
                results = result.get("songs", []) or []
            elif isinstance(result, list):
                results = result
            else:
                results = []
            for item in (results or [])[:limit]:
                song_id = str(item.get("id", ""))
                singers = ", ".join(
                    a.get("name", "") for a in (item.get("artists") or []) if isinstance(a, dict)
                )
                album = (item.get("album") or {}).get("name", "") if isinstance(item.get("album"), dict) else ""
                songs.append(Song(
                    source=self.name,
                    song_name=item.get("name", ""),
                    singers=singers,
                    album=album,
                    duration_s=int((item.get("duration") or 0) / 1000),
                    _mid=song_id,
                ))
        except Exception as e:
            console.print(f"[dim]网易云搜索失败: {e}[/dim]")
        return songs

    def get_download_url(self, song: Song) -> Optional[str]:
        song_id = song._mid
        if not song_id:
            return None
        
        # 用 haitangw API 获取网易云下载 URL（按质量优先级）
        for quality, qname in [("lossless", "FLAC"), ("exhigh", "320kbps"), ("standard", "128kbps")]:
            try:
                resp = requests.get(
                    f"https://musicapi.haitangw.net/music/wy.php?id={song_id}&level={quality}&type=json",
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"},
                    timeout=15,
                )
                data = resp.json()
                url = (data.get("data") or {}).get("url", "")
                if url and url.startswith("http"):
                    song.download_url = url
                    song.quality = qname
                    return url
            except Exception:
                continue
        return None


# ──────────────────────────────────────────────
# 酷我音乐 (kuwo.cn)
# ──────────────────────────────────────────────
class KuwoSource(MusicSource):
    name = "Kuwo"
    display_name = "酷我音乐"

    def search(self, keyword: str, limit: int = 10) -> list[Song]:
        songs = []
        try:
            resp = requests.get(
                "http://www.kuwo.cn/search/searchMusicBykeyWord",
                params={
                    "vipver": "1", "client": "kt", "ft": "music",
                    "cluster": "0", "strategy": "2012", "encoding": "utf8",
                    "rformat": "json", "mobi": "1", "issubtitle": "1",
                    "show_copyright_off": "1", "pn": "0", "rn": str(limit),
                    "all": keyword,
                },
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=15,
            )
            data = resp.json()
            for item in (data.get("abslist") or [])[:limit]:
                rid = str(item.get("MUSICRID", "")).replace("MUSIC_", "")
                songs.append(Song(
                    source=self.name,
                    song_name=item.get("NAME", ""),
                    singers=item.get("ARTIST", ""),
                    album=item.get("ALBUM", ""),
                    duration_s=int(item.get("DURATION") or 0),
                    _mid=rid,
                ))
        except Exception as e:
            console.print(f"[dim]酷我搜索失败: {e}[/dim]")
        return songs

    def get_download_url(self, song: Song) -> Optional[str]:
        rid = song._mid
        if not rid:
            return None
        
        # 用第三方 API 获取酷我下载 URL（按质量优先级）
        for api_url, quality_name in [
            (f"http://music.nxinxz.com/kw.php?id={rid}&level=lossless&type=json", "FLAC"),
            (f"http://music.nxinxz.com/kw.php?id={rid}&level=exhigh&type=json", "320kbps"),
            (f"https://musicapi.haitangw.net/music/kw.php?id={rid}&level=lossless&type=json", "FLAC"),
            (f"https://musicapi.haitangw.net/music/kw.php?id={rid}&level=exhigh&type=json", "320kbps"),
        ]:
            try:
                resp = requests.get(
                    api_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"},
                    timeout=15,
                )
                data = resp.json()
                url = (data.get("data") or {}).get("url", "")
                if url and url.startswith("http"):
                    song.download_url = url
                    song.quality = quality_name
                    return url
            except Exception:
                continue
        return None


# ──────────────────────────────────────────────
# 咪咕音乐 (migu.cn) - 带解密
# ──────────────────────────────────────────────
class MiguSource(MusicSource):
    name = "Migu"
    display_name = "咪咕音乐"

    MIGU_KEY = b"Jk8qzuePiJ1qE3mDYhLQ3T73DtDoAhLP"
    MAGIC = b"\xab\xcd\x01"

    def _decrypt(self, content: bytes, headers: dict) -> dict:
        """解密咪咕加密响应"""
        if headers.get("signature") == "1" or content.startswith(self.MAGIC):
            seed = content[3]
            plain = bytes(
                (byte + seed - self.MIGU_KEY[i % len(self.MIGU_KEY)]) & 0xFF
                for i, byte in enumerate(content[4:])
            )
            return json.loads(plain.decode("utf-8"))
        return json.loads(content.decode("utf-8"))

    def search(self, keyword: str, limit: int = 10) -> list[Song]:
        songs = []
        try:
            resp = requests.get(
                "https://c.musicapp.migu.cn/v1.0/content/search_all.do",
                params={
                    "text": keyword, "pageNo": 1, "pageSize": limit,
                    "isCopyright": 1, "sort": 1,
                },
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
                    "Accept": "application/json, text/plain, */*",
                    "Origin": "https://h5.nf.migu.cn",
                    "Referer": "https://h5.nf.migu.cn/",
                },
                timeout=15,
            )
            # 尝试解密
            try:
                data = self._decrypt(resp.content, resp.headers)
            except Exception:
                data = resp.json()

            # 搜索结果在 songResultData.result 里
            items = (data.get("songResultData") or {}).get("result", [])
            for item in items[:limit]:
                content_id = str(item.get("contentId", ""))
                copyright_id = str(item.get("copyrightId", ""))
                singers = ", ".join(
                    s.get("name", "") for s in (item.get("singers") or item.get("singerList") or []) if isinstance(s, dict)
                )
                album = item.get("album") or ""
                if isinstance(album, dict):
                    album = album.get("name", "")
                songs.append(Song(
                    source=self.name,
                    song_name=item.get("name") or item.get("songName", ""),
                    singers=singers,
                    album=album if isinstance(album, str) else "",
                    duration_s=int((item.get("duration") or 0) / 1000),
                    _mid=content_id,
                    _extra={"copyrightId": copyright_id},
                ))
        except Exception as e:
            console.print(f"[dim]咪咕搜索失败: {e}[/dim]")
        return songs

    def get_download_url(self, song: Song) -> Optional[str]:
        content_id = song._mid
        copyright_id = song._extra.get("copyrightId", "")
        if not content_id:
            return None

        # 先搜索拿 rateFormats
        try:
            resp = requests.get(
                "https://c.musicapp.migu.cn/v1.0/content/search_all.do",
                params={
                    "text": song.song_name, "pageNo": 1, "pageSize": 5,
                    "isCopyright": 1, "sort": 1,
                },
                headers={
                    "User-Agent": "Mozilla/5.0",
                    "Accept": "application/json, text/plain, */*",
                    "Origin": "https://h5.nf.migu.cn",
                    "Referer": "https://h5.nf.migu.cn/",
                },
                timeout=15,
            )
            try:
                data = self._decrypt(resp.content, resp.headers)
            except Exception:
                data = resp.json()

            items = (data.get("songResultData") or {}).get("result", [])
            formats = []
            for item in items:
                if str(item.get("contentId", "")) == content_id:
                    formats = (item.get("rateFormats") or []) + (item.get("newRateFormats") or []) + (item.get("audioFormats") or [])
                    copyright_id = str(item.get("copyrightId", "")) or copyright_id
                    break

            # 按文件大小降序排列，优先高质量
            for fmt in sorted(formats, key=lambda x: int(str(x.get("size") or "0").replace(".", "").replace("MB", "") or 0), reverse=True):
                format_type = fmt.get("formatType", "")
                resource_type = fmt.get("resourceType", "")
                if not format_type or not resource_type or format_type == "Z3D":
                    continue

                try:
                    resp = requests.get(
                        "https://c.musicapp.migu.cn/strategy/listen-url/h5/v2.4",
                        params=[
                            ("contentId", content_id),
                            ("copyrightId", copyright_id),
                            ("resourceType", resource_type),
                            ("netType", "01"),
                            ("toneFlag", format_type),
                            ("scene", ""),
                            ("lowerQualityContentId", content_id),
                        ],
                        headers={
                            "User-Agent": "Mozilla/5.0",
                            "Content-Type": "application/json;charset=UTF-8",
                            "birth": "h5page",
                            "signature": "1",
                        },
                        timeout=15,
                    )
                    try:
                        dl_data = self._decrypt(resp.content, resp.headers)
                    except Exception:
                        dl_data = resp.json()

                    url = (dl_data.get("data") or {}).get("url", "")
                    if url and url.startswith("http"):
                        song.download_url = url
                        song.quality = format_type
                        return url
                except Exception:
                    continue
        except Exception:
            pass
        return None


# ──────────────────────────────────────────────
# 播放器
# ──────────────────────────────────────────────
class Player:
    def __init__(self):
        self.backend = self._detect()

    def _detect(self) -> str:
        from shutil import which
        system = platform.system().lower()
        if system == "windows":
            return "ffplay" if which("ffplay") else ("mpg123" if which("mpg123") else "powershell")
        elif system == "darwin":
            return "afplay" if which("afplay") else "ffplay"
        return "ffplay"

    def play(self, url: str, title: str = "") -> bool:
        if not url:
            console.print("  [yellow]没有可用的音频链接[/yellow]")
            return False

        if not sys.stdout.isatty():
            console.print(f"\n  🔊 {title or url[:60]}")
            console.print(f"     [cyan]{url}[/cyan]")
            try:
                webbrowser.open(url)
                console.print("  ✅ 已在浏览器中打开")
            except Exception:
                pass
            return True

        console.print(f"\n  🔊 [bold]{title or url[:50]}[/bold] (Ctrl+C 停止)")
        try:
            if self.backend == "ffplay":
                subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", url])
            elif self.backend == "mpg123":
                subprocess.run(["mpg123", url])
            elif self.backend == "afplay":
                subprocess.run(["afplay", url])
            else:
                self._play_powershell(url)
            return True
        except KeyboardInterrupt:
            console.print("\n  ⏹ 已停止")
            return True
        except Exception as e:
            console.print(f"  ❌ {e}")
            try:
                webbrowser.open(url)
            except Exception:
                pass
            return False

    def _play_powershell(self, url: str):
        script = f'''
$wc = New-Object System.Net.WebClient
$tmp = [System.IO.Path]::GetTempFileName() + ".mp3"
$wc.DownloadFile("{url}", $tmp)
$wmp = New-Object -ComObject WMPlayer.OCX
$wmp.URL = "file:///$tmp"
$wmp.controls.play()
while ($wmp.currentMedia -and $wmp.playState -eq 2) {{ Start-Sleep -Milliseconds 500 }}
Remove-Item $tmp -ErrorAction SilentlyContinue
'''
        subprocess.run(["powershell", "-NoProfile", "-Command", script])


# ──────────────────────────────────────────────
# 主应用
# ──────────────────────────────────────────────
class MusicDLApp:
    SOURCES = [QQMusicSource, NeteaseSource, KuwoSource, MiguSource]

    def __init__(self):
        self.sources = [s() for s in self.SOURCES]
        self.player = Player()

    def search_all(self, keyword: str, limit: int = 10) -> list[Song]:
        from concurrent.futures import ThreadPoolExecutor, as_completed

        console.print(f"\n  🔍 搜索 [bold]{keyword}[/bold] ...")
        all_songs = []

        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {pool.submit(s.search, keyword, limit): s.display_name for s in self.sources}
            results = {}
            for f in as_completed(futures):
                name = futures[f]
                try:
                    songs = f.result()
                    results[name] = songs
                    console.print(f"    [green]✓[/green] {name}: {len(songs)} 首")
                except Exception as e:
                    results[name] = []
                    console.print(f"    [red]✗[/red] {name}: {e}")

        for s in self.sources:
            all_songs.extend(results.get(s.display_name, []))
        return all_songs

    def print_results(self, songs: list[Song]) -> Table:
        table = Table(show_header=True, header_style="bold cyan")
        table.add_column("ID", width=4, style="dim")
        table.add_column("歌手", width=20)
        table.add_column("歌曲名", width=25)
        table.add_column("时长", width=8)
        table.add_column("来源", width=10)
        for i, s in enumerate(songs, 1):
            table.add_row(str(i), s.singers[:20], s.song_name[:25], s.duration, s.source)
        return table

    def select_and_action(self, songs: list[Song], action: str = "play"):
        if not songs:
            console.print("  [yellow]无结果[/yellow]")
            return

        console.print(self.print_results(songs))

        while True:
            choice = input("\n  输入编号 (回车=第一首, q=取消): ").strip().lower()
            if choice == "q":
                return
            if not choice:
                indices = [0]
            elif choice.isdigit():
                n = int(choice) - 1
                indices = [n] if 0 <= n < len(songs) else []
            elif "-" in choice:
                parts = choice.split("-")
                if len(parts) == 2 and all(p.isdigit() for p in parts):
                    indices = list(range(int(parts[0]) - 1, min(int(parts[1]), len(songs))))
                else:
                    indices = []
            else:
                continue
            if not indices:
                console.print("  [red]无效[/red]")
                continue
            break

        for song in [songs[i] for i in indices if 0 <= i < len(songs)]:
            console.print(f"\n  ⏳ [bold]{song.song_name}[/bold] - {song.singers}")
            src = next((s for s in self.sources if s.name == song.source), None)
            url = src.get_download_url(song) if src else None

            if not url:
                console.print("    [yellow]未找到链接[/yellow]")
                continue

            song.download_url = url
            console.print(f"    [green]✓[/green] {song.quality or 'MP3'}")

            if action == "play":
                self.player.play(url, f"{song.song_name} - {song.singers}")
            else:
                self._download(song)

    def _download(self, song: Song):
        save_dir = os.path.join(os.getcwd(), "musicdl_outputs")
        os.makedirs(save_dir, exist_ok=True)
        safe = re.sub(r'[\\/:*?"<>|]', "_", f"{song.singers} - {song.song_name}")
        filepath = os.path.join(save_dir, f"{safe}.{song.ext}")

        try:
            with requests.get(song.download_url, stream=True, timeout=30) as resp:
                resp.raise_for_status()
                with open(filepath, "wb") as f:
                    for chunk in resp.iter_content(8192):
                        if chunk:
                            f.write(chunk)
            size = os.path.getsize(filepath) / 1024 / 1024
            console.print(f"    [green]✅ 已下载[/green] {filepath} ({size:.1f} MB)")
        except Exception as e:
            console.print(f"    [red]❌ 下载失败:[/red] {e}")

    def run_interactive(self):
        console.print()
        console.rule("[bold cyan]🎵 MusicDL+ 增强版[/bold cyan]")
        console.print("  [1] 搜索歌曲")
        console.print("  [2] 在线试听")
        console.print("  [3] 下载歌曲")
        console.print("  [q] 退出")

        while True:
            try:
                choice = input("\n  请选择: ").strip().lower()
                if choice == "q":
                    console.print("\n  👋 再见！\n")
                    break
                if choice in ("1", "2", "3"):
                    keyword = input("  搜索关键词: ").strip()
                    if not keyword:
                        continue
                    songs = self.search_all(keyword)
                    if not songs:
                        console.print("  [yellow]未找到歌曲[/yellow]")
                        continue
                    action = "play" if choice in ("1", "2") else "download"
                    self.select_and_action(songs, action)
            except KeyboardInterrupt:
                console.print("\n\n  👋 再见！\n")
                break


def main():
    import click

    @click.command()
    @click.version_option("1.0.0", message="MusicDL+ v%(version)s")
    @click.option("-k", "--keyword", default=None, help="搜索关键词")
    @click.option("--play/--no-play", default=True, help="播放模式")
    @click.option("-l", "--limit", default=10, help="每源最大结果数")
    def MusicClientCMD(keyword, play, limit):
        """MusicDL+ - 音乐下载 & 在线播放"""
        app = MusicDLApp()

        if keyword is None:
            app.run_interactive()
        else:
            songs = app.search_all(keyword, limit)
            if not songs:
                console.print("  未找到歌曲")
                return

            console.print(app.print_results(songs))

            if play:
                first = songs[0]
                src = next((s for s in app.sources if s.name == first.source), None)
                url = src.get_download_url(first) if src else None
                if url:
                    first.download_url = url
                    app.player.play(url, f"{first.song_name} - {first.singers}")
                else:
                    console.print("  [yellow]未找到播放链接[/yellow]")
            else:
                src = next((s for s in app.sources if s.name == songs[0].source), None)
                url = src.get_download_url(songs[0]) if src else None
                if url:
                    songs[0].download_url = url
                    app._download(songs[0])

    MusicClientCMD()


if __name__ == "__main__":
    main()
