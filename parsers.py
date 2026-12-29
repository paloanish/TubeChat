import re

CHAT_RE = re.compile(r"^\[([^\]]*)\]\s+([^:]+):\s*(.*)$")
SUPER_RE = re.compile(r"^\[([^\]]*)\]\s+★\s+(SUPER CHAT|SUPER STICKER)\s+\(([^)]*)\)\s+\|\s+(.*)$")


def _parse_comment_header_line(raw):
    left, likes = raw.rsplit(" | 👍 ", 1)

    # Track depth backwards to handle nested "(1 hour ago (edited))"
    time_text = ""
    if left.endswith(")"):
        depth = 0
        for i in range(len(left) - 1, -1, -1):
            if left[i] == ")":
                depth += 1
            elif left[i] == "(":
                depth -= 1
                if depth == 0:
                    if i > 0 and left[i - 1] == " ":
                        time_text = left[i + 1 : -1]
                        left = left[: i - 1]
                    break

    badges = []
    if left.endswith("]") and " [" in left:
        idx = left.rfind(" [")
        badges = [b.strip() for b in left[idx + 2 : -1].split("|")]
        left = left[:idx]

    return left, badges, time_text, likes.strip()


def _build_header_spans(author, badges, time_text):
    parts = []
    spans = []
    pos = 0

    parts.append(author)
    spans.append((pos, pos + len(author), "author"))
    pos += len(author)

    badge_tags = {
        "CREATOR": "badge_creator",
        "PINNED": "badge_pinned",
        "HEARTED": "badge_hearted",
    }
    for badge in badges:
        parts.append("  ")
        pos += 2
        label = f" {badge} "
        parts.append(label)
        spans.append((pos, pos + len(label), badge_tags.get(badge, "badge_creator")))
        pos += len(label)

    if time_text:
        parts.append("   ")
        pos += 3
        parts.append(time_text)
        spans.append((pos, pos + len(time_text), "timestamp"))

    return "".join(parts), spans


def parse_comment_threads(raw_lines):
    threads = []
    current_thread = None
    current_reply = None

    expect_top_header = True
    pending_likes = None
    in_reply = False

    def flush_likes():
        nonlocal pending_likes
        if pending_likes is not None:
            entry = (f"👍 {pending_likes}", {"kind": "comment_footer", "reply": in_reply})
            if in_reply and current_reply is not None:
                current_reply.append(entry)
            elif current_thread is not None:
                current_thread["top"].append(entry)
            pending_likes = None

    def flush_reply():
        nonlocal current_reply
        if current_reply is not None and current_thread is not None:
            current_thread["replies"].append(current_reply)
            current_reply = None

    def flush_thread():
        nonlocal current_thread
        flush_likes()
        flush_reply()
        if current_thread is not None:
            threads.append(current_thread)
            current_thread = None

    for line in raw_lines:
        if line == "-" * 60:
            flush_thread()
            in_reply = False
            expect_top_header = True
            continue

        if line.startswith("    ↳ ") and " | 👍 " in line:
            flush_likes()
            flush_reply()
            if current_thread is None:
                current_thread = {"id": len(threads), "top": [], "replies": []}
            in_reply = True
            expect_top_header = False
            author, badges, time_text, likes = _parse_comment_header_line(line[6:])
            text, spans = _build_header_spans(author, badges, time_text)
            current_reply = [(text, {"kind": "comment_header", "reply": True, "spans": spans})]
            pending_likes = likes
            continue

        if expect_top_header and " | 👍 " in line:
            flush_thread()
            in_reply = False
            expect_top_header = False
            author, badges, time_text, likes = _parse_comment_header_line(line)
            text, spans = _build_header_spans(author, badges, time_text)
            current_thread = {
                "id": len(threads),
                "top": [(text, {"kind": "comment_header", "reply": False, "spans": spans})],
                "replies": [],
            }
            pending_likes = likes
            continue

        body = line[6:] if in_reply and line.startswith("      ") else line
        entry = (body, {"kind": "comment_body", "reply": in_reply})
        if in_reply and current_reply is not None:
            current_reply.append(entry)
        else:
            if current_thread is None:
                current_thread = {"id": len(threads), "top": [], "replies": []}
            current_thread["top"].append(entry)

    flush_thread()
    return threads


def build_comment_display(threads, expanded_ids):
    display_lines = []
    line_meta = []

    for thread in threads:
        for text, meta in thread["top"]:
            display_lines.append(text)
            line_meta.append(meta)

        replies = thread["replies"]
        reply_count = len(replies)

        if reply_count > 0:
            is_expanded = thread["id"] in expanded_ids
            noun = "reply" if reply_count == 1 else "replies"
            label = f"▾  Hide {reply_count} {noun}" if is_expanded else f"▸  Show {reply_count} {noun}"
            display_lines.append(label)
            line_meta.append({"kind": "reply_toggle", "reply": True, "thread_id": thread["id"]})
            if is_expanded:
                for reply_items in replies:
                    for text, meta in reply_items:
                        display_lines.append(text)
                        line_meta.append(meta)

    return display_lines, line_meta


def format_chats_for_display(raw_lines):
    display_lines = []
    line_meta = []
    in_super = False

    for line in raw_lines:
        if line == "=" * 60:
            in_super = not in_super
            continue
        if not line.strip():
            continue

        if in_super:
            super_match = SUPER_RE.match(line)
            if super_match:
                ts, kind, amount, author = super_match.groups()
                spans = []
                parts = []
                pos = 0
                if ts:
                    parts.append(ts)
                    spans.append((pos, pos + len(ts), "super_ts"))
                    pos += len(ts)
                parts.append("\t")
                pos += 1
                parts.append(f"★ {kind}  {amount}   •   {author}".strip())

                display_lines.append("".join(parts))
                line_meta.append({"kind": "super_header", "spans": spans})
            else:
                display_lines.append(line[9:] if line.startswith("Message: ") else line)
                line_meta.append({"kind": "super_body"})
            continue

        chat_match = CHAT_RE.match(line)
        if chat_match:
            ts, author, msg = chat_match.groups()
            spans = []
            parts = []
            pos = 0

            # Tab aligns authors on a fixed column stop
            if ts:
                parts.append(ts)
                spans.append((pos, pos + len(ts), "chat_ts"))
                pos += len(ts)
            parts.append("\t")
            pos += 1

            parts.append(author)
            spans.append((pos, pos + len(author), "chat_author"))
            pos += len(author)

            parts.append("  ")
            pos += 2
            parts.append(msg)
            spans.append((pos, pos + len(msg), "chat_msg"))

            display_lines.append("".join(parts))
            line_meta.append({"kind": "chat_line", "spans": spans})
        else:
            display_lines.append(line)
            line_meta.append({"kind": "plain"})

    return display_lines, line_meta