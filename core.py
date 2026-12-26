import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import cast, Any

import yt_dlp
from yt_dlp.utils import DownloadError, sanitize_filename

BANNER = "=" * 60
_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


# --- yt-dlp Logger ---

class _Logger:
    def __init__(self, log):
        self._log = log

    def _clean(self, msg):
        # Strip terminal ANSI color codes yt-dlp embeds in error/warning output
        return _ANSI_RE.sub("", msg).strip()

    def debug(self, msg):
        # yt-dlp routes normal progress lines through debug(); drop verbose [debug] lines only
        if not msg.startswith("[debug] "):
            cleaned = self._clean(msg)
            if cleaned:
                self._log(cleaned)

    def info(self, msg):
        cleaned = self._clean(msg)
        if cleaned:
            self._log(cleaned)

    def warning(self, msg):
        cleaned = self._clean(msg)
        if cleaned:
            self._log(f"[WARN] {cleaned}")

    def error(self, msg):
        cleaned = self._clean(msg)
        if cleaned:
            self._log(f"[ERROR] {cleaned}")


# --- Live Chat Parsing ---

def extract_message(runs):
    # YouTube splits chat messages into "runs" of plain text and emoji objects
    parts = []
    for r in runs:
        if "text" in r:
            parts.append(r["text"])
        elif "emoji" in r:
            e = r["emoji"]
            if not e.get("isCustomEmoji") and e.get("emojiId"):
                parts.append(e["emojiId"])
            else:
                # Custom channel emojis have no Unicode codepoint (fall back to their text shortcut)
                parts.append((e.get("shortcuts") or ["[emoji]"])[0])
    return "".join(parts)


def parse_chat(chat_file, output_file):
    count = 0
    renderers = (
        ("liveChatTextMessageRenderer", "text"),
        ("liveChatPaidMessageRenderer", "SUPER CHAT"),
        ("liveChatPaidStickerRenderer", "SUPER STICKER"),
    )

    # .live_chat.json is NDJSON (one JSON object per line)
    with open(chat_file, encoding="utf-8") as f, open(output_file, "w", encoding="utf-8") as out:
        for line in f:
            try:
                actions = json.loads(line).get("replayChatItemAction", {}).get("actions", [])
            except json.JSONDecodeError:
                continue

            for action in actions:
                item = action.get("addChatItemAction", {}).get("item", {})
                for key, kind in renderers:
                    if key not in item:
                        continue
                    r = item[key]
                    ts = r.get("timestampText", {}).get("simpleText", "")
                    author = r.get("authorName", {}).get("simpleText", "Unknown")
                    msg = extract_message(r.get("message", {}).get("runs", []))

                    if kind == "text":
                        out.write(f"[{ts}] {author}: {msg}\n")
                    else:
                        amt = r.get("purchaseAmountText", {}).get("simpleText", "")
                        out.write(f"\n{BANNER}\n[{ts}] ★ {kind} ({amt}) | {author}\n")
                        if msg:
                            out.write(f"Message: {msg}\n")
                        out.write(f"{BANNER}\n\n")
                    count += 1
                    break
    return count


# --- Comment Parsing ---

def parse_comments(comments, output_file):
    # yt-dlp returns comments as a flat list (bucket replies under their parent comment ID)
    top_level = []
    replies = defaultdict(list)

    for c in comments:
        parent = c.get("parent")
        if not parent or parent == "root":
            top_level.append(c)
        else:
            replies[parent].append(c)

    def header(c):
        tags = [
            t
            for k, t in (
                ("is_pinned", "PINNED"),
                ("author_is_uploader", "CREATOR"),
                ("is_favorited", "HEARTED"),
            )
            if c.get(k)
        ]
        tag_s = f" [{' | '.join(tags)}]" if tags else ""
        time_s = f" ({c['_time_text']})" if c.get("_time_text") else ""
        return f"{c.get('author') or 'Unknown'}{tag_s}{time_s} | 👍 {c.get('like_count') or 0}"

    with open(output_file, "w", encoding="utf-8") as out:
        for c in top_level:
            out.write(f"{header(c)}\n{(c.get('text') or '').strip()}\n")
            for r in replies.get(c.get("id", ""), []):
                body = "\n".join(f"      {ln}" for ln in (r.get("text") or "").strip().splitlines())
                out.write(f"    ↳ {header(r)}\n{body}\n")
            out.write("-" * 60 + "\n")
    return len(comments)


# --- Fetch Entry Points ---

def _build_opts(on_log, comment_sort):
    # Wait 5s between retries when network drops
    return cast(Any, {
        "skip_download": True,
        "getcomments": True,
        "windowsfilenames": True,
        "extractor_args": {"youtube": {"comment_sort": [comment_sort]}},
        "logger": _Logger(on_log),
        "retries": 10,
        "extractor_retries": 10,
        "fragment_retries": 10,
        "retry_sleep_functions": {
            "http": lambda n: 5,
            "fragment": lambda n: 5,
            "extractor": lambda n: 5,
        },
    })


def download_and_parse_comments(url, out_dir, comment_sort="new", on_log=print):
    # Comments-only pass (download=False skips writing subtitle/chat files)
    opts = _build_opts(on_log, comment_sort)
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except DownloadError as e:
        on_log(f"[ERROR] {_ANSI_RE.sub('', str(e)).strip()}")
        return None

    if not info:
        return None

    title = sanitize_filename(info.get("title") or "youtube_video")
    comments = info.get("comments")
    if comments:
        out = out_dir / f"{title}_comments_{comment_sort}.txt"
        count = parse_comments(comments, out)
        on_log(f"[DONE] Saved {count} comments ({comment_sort}) to: {out}")
        return out

    on_log(f"[WARN] No comments found ({comment_sort}).")
    return None


def download_and_parse_both(url, out_dir, on_log=print):
    results = {"live_chat": None, "comments_new": None, "comments_top": None}

    # Pass 1: fetch live chat + newest comments together in a self-cleaning temp folder
    with tempfile.TemporaryDirectory() as tmpdir:
        opts = _build_opts(on_log, "new")
        opts.update({
            "writesubtitles": True,
            "subtitleslangs": ["live_chat"],
            "paths": {"home": tmpdir},
            "outtmpl": "%(title)s.%(ext)s",
        })
        try:
            # download=True is required for yt-dlp to write the live_chat subtitle file
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(url, download=True)
        except DownloadError as e:
            on_log(f"[ERROR] {_ANSI_RE.sub('', str(e)).strip()}")
            return results

        if not info:
            return results

        title = sanitize_filename(info.get("title") or "youtube_video")

        chat_files = list(Path(tmpdir).glob("*.live_chat.json"))
        if chat_files:
            out = out_dir / f"{title}_live_chat.txt"
            count = parse_chat(chat_files[0], out)
            on_log(f"[DONE] Saved {count} live chat messages to: {out}")
            results["live_chat"] = out
        else:
            on_log("[WARN] No live chat replay found.")

        comments = info.get("comments")
        if comments:
            out = out_dir / f"{title}_comments_new.txt"
            count = parse_comments(comments, out)
            on_log(f"[DONE] Saved {count} comments (new) to: {out}")
            results["comments_new"] = out
        else:
            on_log("[WARN] No comments found.")

    # Pass 2: fetch YouTube's server-side Top comments only if the video actually has comments
    if results["comments_new"]:
        on_log("[INFO] Fetching Top comments...")
        results["comments_top"] = download_and_parse_comments(
            url, out_dir, comment_sort="top", on_log=on_log
        )

    return results

if __name__ == "__main__":
    url_input = input("Enter YouTube URL: ").strip()
    if not url_input:
        print("No URL provided.")
        sys.exit(1)

    download_and_parse_both(url_input, Path.cwd())