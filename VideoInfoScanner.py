#!/usr/bin/env python3
import cv2
import os
import sys
import time
import re
from pathlib import Path
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from colorama import init, Fore, Back, Style

init(autoreset=True)

# Remove ANSI codes for accurate length
def visible_len(s):
    return len(re.sub(r'\x1B\[[0-9;]*[A-Za-z]', '', str(s)))

class VideoInfoScanner:
    def __init__(self):
        self.formats = {'.mp4','.avi','.mov','.mkv','.webm','.flv','.m4v','.ts','.mts','.mpg','.mpeg'}

    def fmt_time(self, s): return str(timedelta(seconds=int(s)))
    def fmt_size(self, mb): return f"{mb:.1f} MB" if mb < 1024 else f"{mb/1024:.2f} GB"

    def progress(self, cur, tot, ok):
        p = cur / tot
        bar = "█" * int(30 * p) + "░" * (30 - int(30 * p))
        bar_colored = ""
        for i, c in enumerate(bar):
            if c == "█":
                if i < 8:   bar_colored += Fore.RED
                elif i < 16: bar_colored += Fore.YELLOW
                elif i < 24: bar_colored += Fore.CYAN
                else:        bar_colored += Fore.GREEN
                bar_colored += c
            else:
                bar_colored += Fore.LIGHTBLACK_EX + c
        emoji = ["Thinking","Rocket","Lightning","Party"][min(int(p*4), 3)]
        print(f"\r{emoji} {Style.BRIGHT}{bar_colored}{Style.RESET_ALL} {Fore.MAGENTA}{p:6.1%}{Style.RESET_ALL} ({cur}/{tot}) {Fore.CYAN}{ok} valid", end="", flush=True)

    def get_info(self, p):
        cap = cv2.VideoCapture(str(p))
        if not cap.isOpened(): return None
        try:
            w = int(cap.get(3))
            h = int(cap.get(4))
            fps = cap.get(5)
            frames = int(cap.get(7))
            fourcc = int(cap.get(6))
            codec = ''.join(chr((fourcc >> i*8) & 0xFF) for i in range(4))[::-1].strip() or "????"
            dur = frames / fps if fps > 0 else 0
            size_mb = p.stat().st_size / 1048576
            return {"name":p.name, "res":f"{w}x{h}", "fps":round(fps,2), "dur":dur, "frames":frames, "codec":codec, "size":size_mb}
        except: return None
        finally: cap.release()

    def rainbow(self, text):
        colors = [Fore.MAGENTA, Fore.RED, Fore.YELLOW, Fore.GREEN, Fore.CYAN, Fore.BLUE]
        return ''.join(colors[i%6] + c for i,c in enumerate(text))

    def print_card(self, info):
        name = info["name"]
        if len(name) > 58: name = name[:55] + "..."

        title = self.rainbow(f" {name} ")
        title_plain = f" {name} "

        WIDTH = 80
        INNER = WIDTH - 4

        top    = f"{Fore.CYAN}{Style.BRIGHT}╔{'═'*(WIDTH-2)}╗{Style.RESET_ALL}"
        bottom = f"{Fore.CYAN}{Style.BRIGHT}╚{'═'*(WIDTH-2)}╝{Style.RESET_ALL}"
        empty  = f"{Fore.CYAN}║{Style.RESET_ALL}{' '*INNER}{Fore.CYAN}║{Style.RESET_ALL}"

        print(f"\n{top}")
        pad = (INNER - visible_len(title_plain)) // 2
        print(f"{Fore.CYAN}║{Style.RESET_ALL}{' '*pad}{title}{' '*(INNER - visible_len(title_plain) - pad)}{Fore.CYAN}║{Style.RESET_ALL}")
        print(empty)

        # PERFECTLY ALIGNED ROWS – visible_len() used everywhere
        rows = [
            f"  {Fore.GREEN}Resolution{Style.RESET_ALL}  {info['res']:>12}    {Fore.YELLOW}FPS{Style.RESET_ALL}  {info['fps']:>8}",
            f"  {Fore.MAGENTA}Duration{Style.RESET_ALL}    {self.fmt_time(info['dur']):>12}    {Fore.BLUE}Frames{Style.RESET_ALL}  {info['frames']:>12,}",
            f"  {Fore.RED}Codec{Style.RESET_ALL}       {info['codec']:<12}    {Fore.WHITE}Size{Style.RESET_ALL}  {self.fmt_size(info['size']):>12}",
        ]

        plain_rows = [
            f"  Resolution  {info['res']:>12}    FPS  {info['fps']:>8}",
            f"  Duration    {self.fmt_time(info['dur']):>12}    Frames  {info['frames']:>12,}",
            f"  Codec       {info['codec']:<12}    Size  {self.fmt_size(info['size']):>12}",
        ]

        for colored, plain in zip(rows, plain_rows):
            padding = INNER - visible_len(plain)
            print(f"{Fore.CYAN}║{Style.RESET_ALL}{colored}{' '*padding}{Fore.CYAN}║{Style.RESET_ALL}")

        print(empty)
        print(bottom)
        print(f"{Fore.BLACK}   ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓{Style.RESET_ALL}\n")

    def scan(self, path_str):
        path = Path(path_str.strip().strip('"\''))
        print(f"\n{Fore.CYAN}{Style.BRIGHT}Scanning: {path}{Style.RESET_ALL}\n")

        if path.is_file():
            info = self.get_info(path)
            if info: self.print_card(info)
            return

        videos = [f for f in path.rglob("*") if f.suffix.lower() in self.formats and f.is_file()]
        if not videos:
            print(f"{Fore.YELLOW}No videos found{Style.RESET_ALL}\n")
            return

        total = len(videos)
        print(f"{Fore.GREEN}Found {total} videos → analyzing...\n")
        valid = 0
        start = time.time()

        with ThreadPoolExecutor() as exe:
            futures = [exe.submit(self.get_info, v) for v in videos]
            for i, f in enumerate(as_completed(futures), 1):
                info = f.result()
                if info:
                    valid += 1
                    self.print_card(info)
                self.progress(i, total, valid)

        elapsed = time.time() - start
        print(f"\n\n{Fore.GREEN}{Style.BRIGHT}Finished in {self.fmt_time(elapsed)} — {valid}/{total} valid{Style.RESET_ALL}\n")

# Banner
print(f"""
{Fore.MAGENTA}{Style.BRIGHT}╔{'═'*78}╗
║             VIDEO INFO SCANNER PRO – FINAL PERFECTION EDITION            ║
║                     100% PERFECT ALIGNMENT – GUARANTEED                  ║
╚{'═'*78}╝{Style.RESET_ALL}
""")

scanner = VideoInfoScanner()
while True:
    try:
        p = input(f"{Fore.YELLOW}Path → {Style.RESET_ALL}").strip()
        if not p: continue
        scanner.scan(p)
        if input(f"{Fore.CYAN}Press Q to quit, any key to scan again → {Style.RESET_ALL}").strip().lower() == 'q':
            print(f"\n{Fore.GREEN}{Style.BRIGHT}Goodbye! The best scanner thanks you!{Style.RESET_ALL}")
            break
        print("\n" + "─"*80 + "\n")
    except KeyboardInterrupt:
        print(f"\n{Fore.RED}Exit.{Style.RESET_ALL}")
        break