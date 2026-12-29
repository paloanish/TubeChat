import threading
from contextlib import contextmanager
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageDraw

from core import download_and_parse_both, download_and_parse_comments
from emoji_renderer import EMOJI_RE, get_emoji_photo
from parsers import (
    CHAT_RE,
    SUPER_RE,
    build_comment_display,
    format_chats_for_display,
    parse_comment_threads,
)

LINES_PER_PAGE = 500
COMMENT_SORT_MAP = {"Newest": "new", "Top": "top"}
COMMENT_SORT_LABELS = {"new": "Newest", "top": "Top"}


def create_live_chats_icon():
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse((50, 50, 78, 78), fill="#FFFFFF")
    draw.arc((30, 30, 98, 98), start=315, end=45, fill="#FFFFFF", width=11)
    draw.arc((30, 30, 98, 98), start=135, end=225, fill="#FFFFFF", width=11)
    draw.arc((8, 8, 120, 120), start=315, end=45, fill="#FFFFFF", width=11)
    draw.arc((8, 8, 120, 120), start=135, end=225, fill="#FFFFFF", width=11)
    return img


def create_comments_icon():
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle((6, 16, 122, 100), radius=20, outline="#FFFFFF", width=11)
    draw.rectangle((28, 88, 58, 106), fill=(0, 0, 0, 0))
    draw.line([(28, 94), (28, 122), (58, 94)], fill="#FFFFFF", width=11, joint="curve")
    draw.rounded_rectangle((30, 42, 98, 53), radius=5, fill="#FFFFFF")
    draw.rounded_rectangle((30, 65, 78, 76), radius=5, fill="#FFFFFF")
    return img


def create_logs_icon():
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    outline = [(22, 10), (78, 10), (106, 38), (106, 118), (22, 118), (22, 10)]
    draw.line(outline, fill="#FFFFFF", width=11, joint="curve")
    draw.line([(76, 10), (76, 40), (106, 40)], fill="#FFFFFF", width=9, joint="curve")
    draw.rounded_rectangle((38, 56, 90, 66), radius=5, fill="#FFFFFF")
    draw.rounded_rectangle((38, 76, 90, 86), radius=5, fill="#FFFFFF")
    draw.rounded_rectangle((38, 96, 72, 106), radius=5, fill="#FFFFFF")
    return img


def create_open_file_icon():
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    folder = [(12, 20), (52, 20), (64, 34), (116, 34), (116, 100), (12, 100), (12, 20)]
    draw.line(folder, fill="#FFFFFF", width=11, joint="curve")
    draw.line([(12, 48), (116, 48)], fill="#FFFFFF", width=9)
    return img


class ChatsPanel(ctk.CTkFrame):
    def __init__(
        self,
        master,
        placeholder,
        mode="logs",
        lines_per_page=LINES_PER_PAGE,
        sort_var=None,
        on_sort_change=None,
        **kwargs,
    ):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.mode = mode
        self.lines_per_page = lines_per_page
        self.lines = []
        self.line_meta = []
        self._comment_threads = []
        self._expanded_threads = set()
        self._page_emoji_shifts = {}
        self.current_page = 1
        self.total_pages = 1
        self.matches = []
        self.match_index = -1

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.search_entry = ctk.CTkEntry(self, placeholder_text=f"Enter Text to Search in {placeholder}...")
        self.search_entry.grid(row=0, column=0, padx=(10, 5), pady=(10, 5), sticky="ew")
        self.search_entry.bind("<Return>", lambda _e: self.on_search())

        self.search_btn = ctk.CTkButton(self, text="Search", width=90, command=self.on_search)
        self.search_btn.grid(row=0, column=1, padx=(5, 10), pady=(10, 5), sticky="ew")

        self.search_options_frame = ctk.CTkFrame(self, fg_color="transparent")
        if sort_var is not None and on_sort_change is not None:
            self.search_options_frame.grid(row=1, column=0, padx=(10, 5), pady=(0, 8), sticky="ew")
            self.sort_menu = ctk.CTkOptionMenu(
                self,
                values=["Newest", "Top"],
                variable=sort_var,
                width=90,
                anchor="center",
                command=on_sort_change,
            )
            self.sort_menu.grid(row=1, column=1, padx=(5, 10), pady=(0, 8), sticky="ew")
        else:
            self.search_options_frame.grid(row=1, column=0, columnspan=2, padx=10, pady=(0, 8), sticky="ew")
            self.sort_menu = None

        self.case_checkbox = ctk.CTkCheckBox(self.search_options_frame, text="Match Case")
        self.case_checkbox.pack(side="left", padx=(0, 10), pady=5)

        self.prev_search_btn = ctk.CTkButton(self.search_options_frame, text="Previous", width=90, command=self.on_prev_search)
        self.prev_search_btn.pack(side="left", padx=10, pady=5)

        self.next_search_btn = ctk.CTkButton(self.search_options_frame, text="Next", width=90, command=self.on_next_search)
        self.next_search_btn.pack(side="left", padx=(0, 10), pady=5)

        self.status_label = ctk.CTkLabel(self.search_options_frame, text="No Results Found", font=("", 14), text_color="gray70")
        self.status_label.pack(side="left", padx=10, pady=5)

        base_font = ("Consolas", 12) if mode == "logs" else ("Segoe UI", 13)
        self.textbox = ctk.CTkTextbox(
            self,
            state="disabled",
            wrap="word",
            font=base_font,
            fg_color="gray10",
            text_color="#F1F1F1",
        )
        self.textbox.grid(row=2, column=0, columnspan=2, padx=10, pady=(0, 10), sticky="nsew")
        self._configure_text_tags()

        self.page_options_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.page_options_frame.grid(row=3, column=0, columnspan=2, padx=10, pady=(0, 10), sticky="ew")

        self.prev_page_btn = ctk.CTkButton(self.page_options_frame, text="Previous Page", width=140, command=self.on_prev_page)
        self.prev_page_btn.pack(side="left")

        self.next_page_btn = ctk.CTkButton(self.page_options_frame, text="Next Page", width=140, command=self.on_next_page)
        self.next_page_btn.pack(side="right")

        self.page_center_frame = ctk.CTkFrame(self.page_options_frame, fg_color="transparent")
        self.page_center_frame.pack(side="left", expand=True)

        self.page_num_entry = ctk.CTkEntry(self.page_center_frame, height=10, width=40, justify="center")
        self.page_num_entry.insert(0, "1")
        self.page_num_entry.pack(side="left", padx=(0, 6))
        self.page_num_entry.bind("<Return>", lambda _e: self.on_jump_page())

        self.total_pages_label = ctk.CTkLabel(self.page_center_frame, text=" / 1", font=("", 16), text_color="gray70")
        self.total_pages_label.pack(side="left")

        self._update_page_controls()

    @contextmanager
    def _editable(self):
        self.textbox.configure(state="normal")
        try:
            yield
        finally:
            self.textbox.configure(state="disabled")

    def _configure_text_tags(self):
        tb = self.textbox._textbox

        tb.tag_configure("comment_header", lmargin1=10, lmargin2=10, spacing1=10, spacing3=2)
        tb.tag_configure("comment_body", lmargin1=10, lmargin2=10, foreground="#E8E8E8", font=("Segoe UI", 12), spacing3=2)
        tb.tag_configure("comment_footer", lmargin1=10, lmargin2=10, foreground="#AAAAAA", font=("Segoe UI", 10), spacing1=3, spacing3=14)
        tb.tag_configure("reply_indent", lmargin1=42, lmargin2=42)
        tb.tag_configure("reply_toggle", lmargin1=42, lmargin2=42, foreground="#3EA6FF", font=("Segoe UI", 10, "bold"), spacing1=0, spacing3=12)
        tb.tag_bind("reply_toggle", "<Enter>", lambda _e: tb.configure(cursor="hand2"))
        tb.tag_bind("reply_toggle", "<Leave>", lambda _e: tb.configure(cursor=""))
        tb.tag_bind("reply_toggle", "<Button-1>", self._on_toggle_replies)

        tb.tag_configure("author", foreground="#F1F1F1", font=("Segoe UI", 11, "bold"))
        tb.tag_configure("timestamp", foreground="#AAAAAA", font=("Segoe UI", 10))
        tb.tag_configure("badge_creator", foreground="#FFD166", font=("Segoe UI", 9, "bold"))
        tb.tag_configure("badge_pinned", foreground="#3EA6FF", font=("Segoe UI", 9, "bold"))
        tb.tag_configure("badge_hearted", foreground="#FF4E45", font=("Segoe UI", 9, "bold"))

        tb.tag_configure("chat_line", lmargin1="8p", lmargin2="64p", tabs=("64p",), rmargin="8p", spacing1=3, spacing3=3)
        tb.tag_configure("chat_ts", foreground="#888888", font=("Consolas", 10))
        tb.tag_configure("chat_author", foreground="#AAAAAA", font=("Segoe UI", 11, "bold"))
        tb.tag_configure("chat_msg", foreground="#F1F1F1", font=("Segoe UI", 11))
        tb.tag_configure("super_header", background="#1A365D", foreground="#FFD166", font=("Segoe UI", 11, "bold"), lmargin1="8p", lmargin2="64p", tabs=("64p",), rmargin="8p", spacing1=6, spacing3=4)
        tb.tag_configure("super_ts", foreground="#9CC2FF", font=("Consolas", 10))
        tb.tag_configure("super_body", background="#152B49", foreground="#FFFFFF", font=("Segoe UI", 11), lmargin1="64p", lmargin2="64p", rmargin="8p", spacing1=4, spacing3=6)

        tb.tag_configure("log_error", foreground="#FF6B6B")
        tb.tag_configure("log_warn", foreground="#FBBF24")
        tb.tag_configure("log_done", foreground="#4ADE80")
        tb.tag_configure("log_info", foreground="#60A5FA")
        tb.tag_configure("plain", lmargin1=10, lmargin2=10, foreground="#AAAAAA")

        tb.tag_configure("search_match", background="#5C4D00", foreground="#FFFFFF")
        tb.tag_configure("search_active", background="#D97706", foreground="#000000")
        tb.tag_raise("search_match")
        tb.tag_raise("search_active")

    def _apply_line_tags(self, local_line, line_text, meta):
        tb = self.textbox._textbox
        start_idx = f"{local_line}.0"
        end_idx = f"{local_line}.end"
        kind = meta.get("kind", "plain")

        if self.mode == "logs":
            if line_text.startswith("[ERROR]"):
                tb.tag_add("log_error", start_idx, end_idx)
            elif line_text.startswith("[WARN]"):
                tb.tag_add("log_warn", start_idx, end_idx)
            elif line_text.startswith("[DONE]"):
                tb.tag_add("log_done", start_idx, end_idx)
            elif line_text.startswith("[INFO]"):
                tb.tag_add("log_info", start_idx, end_idx)
            return

        # +1c includes the newline so Super Chat backgrounds fill full width
        if kind in ("super_header", "super_body"):
            tb.tag_add(kind, start_idx, f"{local_line}.end+1c")
        elif kind in ("comment_header", "comment_body", "comment_footer", "reply_toggle", "chat_line", "plain"):
            tb.tag_add(kind, start_idx, end_idx)

        if meta.get("reply"):
            tb.tag_add("reply_indent", start_idx, end_idx)

        for col_start, col_end, tag in meta.get("spans", []):
            tb.tag_add(tag, f"{local_line}.{col_start}", f"{local_line}.{col_end}")

    def _set_content(self, lines, line_meta=None):
        self.lines = lines
        self.line_meta = line_meta if line_meta is not None else [{"kind": "plain"} for _ in lines]
        self.matches.clear()
        self.match_index = -1
        self.status_label.configure(text="No Results Found")
        self.render_page(1)

    def load_lines(self, lines, line_meta=None):
        self._comment_threads = []
        self._expanded_threads.clear()
        self._set_content(lines, line_meta)

    def load_comment_threads(self, threads):
        self._comment_threads = threads
        self._expanded_threads.clear()
        lines, meta = build_comment_display(threads, self._expanded_threads)
        self._set_content(lines, meta)

    def _on_toggle_replies(self, event):
        tb = self.textbox._textbox
        index = tb.index(f"@{event.x},{event.y}")
        local_line = int(index.split(".")[0])
        global_idx = (self.current_page - 1) * self.lines_per_page + (local_line - 1)

        if global_idx < 0 or global_idx >= len(self.line_meta):
            return "break"

        meta = self.line_meta[global_idx]
        if meta.get("kind") != "reply_toggle":
            return "break"

        thread_id = meta["thread_id"]
        if thread_id in self._expanded_threads:
            self._expanded_threads.remove(thread_id)
        else:
            self._expanded_threads.add(thread_id)

        top_visible = tb.index("@0,0")
        self.lines, self.line_meta = build_comment_display(self._comment_threads, self._expanded_threads)
        self.matches.clear()
        self.match_index = -1
        self.status_label.configure(text="No Results Found")
        self.render_page(self.current_page)
        tb.yview(top_visible)
        return "break"

    def _replace_line_emojis(self, local_line, line_text, meta):
        if self.mode == "logs" or line_text.isascii():
            return

        kind = meta.get("kind", "plain")
        size = 14 if kind == "comment_footer" else 16
        bg_map = {"super_header": "#1A365D", "super_body": "#152B49"}
        bg_color = bg_map.get(kind)

        replacements = []
        shifts = []

        for match in EMOJI_RE.finditer(line_text):
            photo = get_emoji_photo(match.group(0), size=size, bg_color=bg_color)
            if photo is not None:
                start, end = match.span()
                replacements.append((start, end, photo))
                if end - start > 1:
                    shifts.append((start, end))

        if not replacements:
            return

        if shifts:
            self._page_emoji_shifts[local_line] = shifts

        tb = self.textbox._textbox
        # Right-to-left keeps earlier column offsets valid
        # re-apply tags as deleting col 0 drops Tk paragraph margins
        for start, end, photo in reversed(replacements):
            existing_tags = tb.tag_names(f"{local_line}.{start}")
            tb.delete(f"{local_line}.{start}", f"{local_line}.{end}")
            tb.image_create(f"{local_line}.{start}", image=photo, align="baseline")
            for tag in existing_tags:
                tb.tag_add(tag, f"{local_line}.{start}", f"{local_line}.{start + 1}")

    def _to_tk_col(self, local_line, py_col):
        # Multi-codepoint emojis shrink to 1 Tk column once replaced with an image
        shifts = self._page_emoji_shifts.get(local_line)
        if not shifts:
            return py_col

        delta = 0
        for start, end in shifts:
            if py_col >= end:
                delta += (end - start) - 1
            elif py_col > start:
                delta += py_col - start
        return py_col - delta

    def append_line(self, line):
        was_on_last_page = self.current_page == self.total_pages
        self.lines.append(line)
        self.line_meta.append({"kind": "plain"})
        new_total = max(1, (len(self.lines) + self.lines_per_page - 1) // self.lines_per_page)

        if new_total != self.total_pages:
            self.total_pages = new_total
            if was_on_last_page:
                self.render_page(self.total_pages)
                self.textbox.see("end")
                return
            self._update_page_controls()
            return

        if was_on_last_page:
            with self._editable():
                is_first_on_page = (len(self.lines) - 1) % self.lines_per_page == 0
                prefix = "" if is_first_on_page else "\n"
                self.textbox.insert("end", prefix + line)
                local_line = ((len(self.lines) - 1) % self.lines_per_page) + 1
                self._apply_line_tags(local_line, line, self.line_meta[-1])
                self.textbox.see("end")

    def render_page(self, page):
        self.total_pages = max(1, (len(self.lines) + self.lines_per_page - 1) // self.lines_per_page)
        self.current_page = max(1, min(page, self.total_pages))

        start = (self.current_page - 1) * self.lines_per_page
        end = start + self.lines_per_page
        page_lines = self.lines[start:end]
        page_meta = self.line_meta[start:end]

        self._page_emoji_shifts.clear()

        # Tk can't tag its final newline, so append one for trailing Super Chats
        trailing_nl = "\n" if page_meta and page_meta[-1].get("kind") in ("super_header", "super_body") else ""

        with self._editable():
            self.textbox.delete("1.0", "end")
            self.textbox.insert("1.0", "\n".join(page_lines) + trailing_nl)
            for idx, (text, meta) in enumerate(zip(page_lines, page_meta), start=1):
                self._apply_line_tags(idx, text, meta)
                self._replace_line_emojis(idx, text, meta)
            self._apply_search_highlights()

        self._update_page_controls()

    def _update_page_controls(self):
        self.page_num_entry.delete(0, "end")
        self.page_num_entry.insert(0, str(self.current_page))
        self.total_pages_label.configure(text=f" / {self.total_pages}")

        prev_state = "normal" if self.current_page > 1 else "disabled"
        next_state = "normal" if self.current_page < self.total_pages else "disabled"
        self.prev_page_btn.configure(state=prev_state)
        self.next_page_btn.configure(state=next_state)

    def _apply_search_highlights(self):
        self.textbox.tag_remove("search_match", "1.0", "end")
        self.textbox.tag_remove("search_active", "1.0", "end")

        if not self.matches:
            return

        start = (self.current_page - 1) * self.lines_per_page
        end = start + self.lines_per_page

        for idx, (line_idx, col_start, col_end) in enumerate(self.matches):
            if line_idx < start:
                continue
            if line_idx >= end:
                break
            local_line = (line_idx - start) + 1
            tag = "search_active" if idx == self.match_index else "search_match"
            tk_start = self._to_tk_col(local_line, col_start)
            tk_end = self._to_tk_col(local_line, col_end)
            self.textbox.tag_add(tag, f"{local_line}.{tk_start}", f"{local_line}.{tk_end}")

    def _jump_to_match(self, index):
        if not self.matches:
            return

        self.match_index = index % len(self.matches)
        line_idx, col_start, _ = self.matches[self.match_index]
        target_page = (line_idx // self.lines_per_page) + 1

        if target_page != self.current_page:
            self.render_page(target_page)
        else:
            with self._editable():
                self._apply_search_highlights()

        local_line = (line_idx - (self.current_page - 1) * self.lines_per_page) + 1
        tk_col = self._to_tk_col(local_line, col_start)
        self.textbox.see(f"{local_line}.{tk_col}")
        self.status_label.configure(text=f"{self.match_index + 1} / {len(self.matches)}")

    def on_search(self):
        query = self.search_entry.get()
        self.matches.clear()
        self.match_index = -1

        if not query:
            self.status_label.configure(text="No Results Found")
            with self._editable():
                self._apply_search_highlights()
            return

        match_case = bool(self.case_checkbox.get())
        search_term = query if match_case else query.lower()
        term_len = len(search_term)

        for line_idx, line in enumerate(self.lines):
            line_text = line if match_case else line.lower()
            pos = line_text.find(search_term)
            while pos != -1:
                self.matches.append((line_idx, pos, pos + term_len))
                pos = line_text.find(search_term, pos + term_len)

        if not self.matches:
            self.status_label.configure(text="No Results Found")
            with self._editable():
                self._apply_search_highlights()
            return

        self._jump_to_match(0)

    def on_prev_search(self):
        self._jump_to_match(self.match_index - 1)

    def on_next_search(self):
        self._jump_to_match(self.match_index + 1)

    def on_prev_page(self):
        if self.current_page > 1:
            self.render_page(self.current_page - 1)

    def on_next_page(self):
        if self.current_page < self.total_pages:
            self.render_page(self.current_page + 1)

    def on_jump_page(self):
        raw = self.page_num_entry.get().strip()
        if raw.isdigit():
            self.render_page(int(raw))
        else:
            self._update_page_controls()


class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("TubeChat")
        self.minsize(900, 700)
        self.active_panel = "logs"
        self._is_running = False
        self._last_url = ""
        self._last_out_dir = None
        self._cached_comment_threads = {}

        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)

        self.live_chats_icon = ctk.CTkImage(create_live_chats_icon(), size=(28, 28))
        self.comments_icon = ctk.CTkImage(create_comments_icon(), size=(28, 28))
        self.logs_icon = ctk.CTkImage(create_logs_icon(), size=(28, 28))
        self.open_file_icon = ctk.CTkImage(create_open_file_icon(), size=(20, 20))

        self.url_frame = ctk.CTkFrame(self, corner_radius=0)
        self.url_frame.grid(row=0, column=0, padx=10, pady=(10, 5), columnspan=2, sticky="nsew")
        self.url_frame.grid_columnconfigure(1, weight=1)

        self.dir_label = ctk.CTkLabel(self.url_frame, text="Output Folder")
        self.dir_label.grid(row=0, column=0, padx=(10, 5), sticky="ew")

        self.dir_var = ctk.StringVar(value=str(Path.cwd()))
        self.dir_entry = ctk.CTkEntry(self.url_frame, width=500, textvariable=self.dir_var)
        self.dir_entry.grid(row=0, column=1, padx=5, pady=10, sticky="ew")

        self.browse_btn = ctk.CTkButton(self.url_frame, text="Browse", width=90, command=self.browse_directory)
        self.browse_btn.grid(row=0, column=2, padx=(5, 10), pady=10)

        self.url_label = ctk.CTkLabel(self.url_frame, text="YouTube URL")
        self.url_label.grid(row=1, column=0, padx=(10, 5), pady=10, sticky="ew")

        self.url_entry = ctk.CTkEntry(self.url_frame, width=500, placeholder_text="https://www.youtube.com/watch?v=...")
        self.url_entry.grid(row=1, column=1, padx=5, pady=10, sticky="ew")

        self.download_btn = ctk.CTkButton(self.url_frame, text="Fetch", width=90, command=self.download_chats)
        self.download_btn.grid(row=1, column=2, padx=(5, 10), pady=10)


        self.options_frame = ctk.CTkFrame(self, corner_radius=0)
        self.options_frame.grid(row=1, column=0, padx=(10, 5), pady=(5, 10), sticky="nsew")
        self.options_frame.grid_rowconfigure(3, weight=1)

        self.live_chats_btn = ctk.CTkButton(
            self.options_frame, border_spacing=10, text="Live Chats",
            fg_color="transparent", text_color="gray90", hover_color="gray30",
            image=self.live_chats_icon, anchor="w", command=lambda: self.select_panel_by_name("live_chats"),
        )
        self.live_chats_btn.grid(row=0, column=0, sticky="ew")

        self.comments_btn = ctk.CTkButton(
            self.options_frame, border_spacing=10, text="Comments",
            fg_color="transparent", text_color="gray90", hover_color="gray30",
            image=self.comments_icon, anchor="w", command=lambda: self.select_panel_by_name("comments"),
        )
        self.comments_btn.grid(row=1, column=0, sticky="ew")

        self.logs_btn = ctk.CTkButton(
            self.options_frame, border_spacing=10, text="Logs",
            fg_color="transparent", text_color="gray90", hover_color="gray30",
            image=self.logs_icon, anchor="w", command=lambda: self.select_panel_by_name("logs"),
        )
        self.logs_btn.grid(row=2, column=0, sticky="ew")

        self.nav_buttons = {
            "live_chats": self.live_chats_btn,
            "comments": self.comments_btn,
            "logs": self.logs_btn,
        }

        self.open_file_btn = ctk.CTkButton(
            self.options_frame,
            text="Open File",
            image=self.open_file_icon,
            compound="left",
            height=36,
            command=self.open_existing_file,
        )
        self.open_file_btn.grid(row=4, column=0, padx=10, pady=10, sticky="ew")


        self.chats_frame = ctk.CTkFrame(self, corner_radius=0)
        self.chats_frame.grid(row=1, column=1, padx=(5, 10), pady=(5, 10), sticky="nsew")
        self.chats_frame.grid_columnconfigure(0, weight=1)
        self.chats_frame.grid_rowconfigure(0, weight=1)

        self.comment_sort_var = ctk.StringVar(value="Newest")
        self.panels = {
            "live_chats": ChatsPanel(self.chats_frame, "Live Chats", mode="live_chats"),
            "comments": ChatsPanel(
                self.chats_frame,
                "Comments",
                mode="comments",
                sort_var=self.comment_sort_var,
                on_sort_change=self.on_comment_sort_change,
            ),
            "logs": ChatsPanel(self.chats_frame, "Logs", mode="logs"),
        }
        self.comment_sort_menu = self.panels["comments"].sort_menu

        for panel in self.panels.values():
            panel.grid(row=0, column=0, sticky="nsew")
            panel.grid_remove()

        self.select_panel_by_name("logs")

    def switch_panel(self, key):
        self.active_panel = key
        for name, panel in self.panels.items():
            if name == key:
                panel.grid()
            else:
                panel.grid_remove()

    def browse_directory(self):
        selected = filedialog.askdirectory(initialdir=self.dir_var.get())
        if selected:
            self.dir_var.set(selected)

    def select_panel_by_name(self, name):
        for key, btn in self.nav_buttons.items():
            if key == name:
                btn.configure(fg_color="gray25")
            else:
                btn.configure(fg_color="transparent")
        self.switch_panel(name)

    def log(self, message):
        self.after(0, lambda: self.panels["logs"].append_line(message))

    def set_running(self, running):
        def _update():
            self._is_running = running
            state = "disabled" if running else "normal"
            self.download_btn.configure(state=state, text="Fetching..." if running else "Fetch")
            self.url_entry.configure(state=state)
            self.dir_entry.configure(state=state)
            self.browse_btn.configure(state=state)
            self.open_file_btn.configure(state=state)
            if self.comment_sort_menu is not None:
                self.comment_sort_menu.configure(state=state)

        self.after(0, _update)

    def on_comment_sort_change(self, choice):
        if self._is_running:
            return

        sort_key = COMMENT_SORT_MAP.get(choice, "new")

        if sort_key in self._cached_comment_threads:
            self.panels["comments"].load_comment_threads(self._cached_comment_threads[sort_key])
            self.log(f"[INFO] Switched comments to {choice}.")
            return

        if not self._last_url or not self._last_out_dir:
            return

        self.panels["comments"].load_lines([f"Fetching {choice} comments..."])
        self.set_running(True)
        self.log(f"[INFO] Fetching {choice} comments for: {self._last_url}")

        threading.Thread(
            target=self._comments_sort_worker,
            args=(self._last_url, self._last_out_dir, sort_key),
            daemon=True,
        ).start()

    def _comments_sort_worker(self, url, out_dir, sort_key):
        try:
            comments_file = download_and_parse_comments(url, out_dir, comment_sort=sort_key, on_log=self.log)
            raw_comments = self._read_lines(
                comments_file,
                "No comments found for this video.",
            )
            comment_threads = parse_comment_threads(raw_comments) if comments_file else None

            def _apply():
                if comment_threads is not None:
                    self._cached_comment_threads[sort_key] = comment_threads
                    self.panels["comments"].load_comment_threads(comment_threads)
                else:
                    self.panels["comments"].load_lines(raw_comments, None)

            self.after(0, _apply)
        except Exception as e:
            self.log(f"[ERROR] {e}")
        finally:
            self.set_running(False)

    def open_existing_file(self):
        selected = filedialog.askopenfilename(
            title="Open Saved File",
            initialdir=self.dir_var.get() or str(Path.cwd()),
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")],
        )
        if not selected:
            return

        file_path = Path(selected)
        self.set_running(True)
        self.log(f"[INFO] Opening file: {file_path}")
        threading.Thread(
            target=self._open_file_worker,
            args=(file_path,),
            daemon=True,
        ).start()

    def _detect_file_kind(self, file_path, raw_lines):
        name = file_path.name.lower()
        if name.endswith("_live_chat.txt"):
            return "live_chats"
        if name.endswith(("_comments_new.txt", "_comments_top.txt")):
            return "comments"

        for line in raw_lines[:30]:
            if CHAT_RE.match(line) or SUPER_RE.match(line):
                return "live_chats"
            if " | 👍 " in line or line == "-" * 60:
                return "comments"
        return "live_chats"

    def _extract_video_prefix(self, file_path):
        for suffix in ("_live_chat.txt", "_comments_new.txt", "_comments_top.txt"):
            if file_path.name.endswith(suffix):
                return file_path.name[: -len(suffix)]
        return None

    def _open_file_worker(self, file_path):
        try:
            raw_lines = self._read_lines(file_path, "File is empty.")
            kind = self._detect_file_kind(file_path, raw_lines)
            prefix = self._extract_video_prefix(file_path)

            chat_lines = None
            chat_meta = None
            cached_threads = {}
            selected_sort_label = self.comment_sort_var.get()
            active_threads = None

            if kind == "live_chats":
                chat_lines, chat_meta = format_chats_for_display(raw_lines)
            else:
                active_threads = parse_comment_threads(raw_lines)
                if file_path.name.endswith("_comments_top.txt"):
                    cached_threads["top"] = active_threads
                    selected_sort_label = "Top"
                else:
                    cached_threads["new"] = active_threads
                    selected_sort_label = "Newest"

            if prefix:
                if chat_lines is None:
                    chat_companion = file_path.with_name(f"{prefix}_live_chat.txt")
                    if chat_companion.exists():
                        l_raw = self._read_lines(chat_companion, "No live chat replay found.")
                        chat_lines, chat_meta = format_chats_for_display(l_raw)
                        self.log(f"[INFO] Also loaded matching live chat: {chat_companion}")

                for sort_key, suffix in (("new", "_comments_new.txt"), ("top", "_comments_top.txt")):
                    if sort_key in cached_threads:
                        continue
                    c_path = file_path.with_name(f"{prefix}{suffix}")
                    if c_path.exists():
                        c_raw = self._read_lines(c_path, "No comments found.")
                        cached_threads[sort_key] = parse_comment_threads(c_raw)
                        self.log(f"[INFO] Also loaded matching comments ({sort_key}): {c_path}")

                if active_threads is None:
                    if "new" in cached_threads:
                        active_threads = cached_threads["new"]
                        selected_sort_label = "Newest"
                    elif "top" in cached_threads:
                        active_threads = cached_threads["top"]
                        selected_sort_label = "Top"

            def _apply():
                self._last_url = ""
                self._last_out_dir = None
                self._cached_comment_threads = cached_threads
                self.comment_sort_var.set(selected_sort_label)
                if chat_lines is not None:
                    self.panels["live_chats"].load_lines(chat_lines, chat_meta)
                if active_threads is not None:
                    self.panels["comments"].load_comment_threads(active_threads)
                self.select_panel_by_name(kind)

            self.after(0, _apply)
            self.log(f"[DONE] Loaded {file_path.name} into {kind}.")
        except Exception as e:
            self.log(f"[ERROR] Failed to open file: {e}")
        finally:
            self.set_running(False)

    def download_chats(self):
        url = self.url_entry.get().strip()
        out_dir = Path(self.dir_var.get().strip() or Path.cwd())

        if not url:
            self.select_panel_by_name("logs")
            self.log("[ERROR] No URL provided.")
            return

        if not out_dir.exists():
            self.select_panel_by_name("logs")
            self.log(f"[ERROR] Output directory does not exist: {out_dir}")
            return

        self._last_url = url
        self._last_out_dir = out_dir
        self._cached_comment_threads.clear()

        self.select_panel_by_name("logs")
        self.panels["live_chats"].load_lines(["Fetching..."])
        self.panels["comments"].load_lines(["Fetching..."])
        self.set_running(True)
        self.log(f"[INFO] Fetching live chat & comments (Newest + Top) for: {url}")

        threading.Thread(
            target=self._worker,
            args=(url, out_dir),
            daemon=True,
        ).start()

    def _read_lines(self, file_path, empty_msg):
        if not file_path or not file_path.exists():
            return [empty_msg]
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()

    def _worker(self, url, out_dir):
        try:
            results = download_and_parse_both(url, out_dir, on_log=self.log)
            raw_chats = self._read_lines(
                results["live_chat"],
                "No live chat replay found for this video.",
            )

            if results["live_chat"]:
                chat_lines, chat_meta = format_chats_for_display(raw_chats)
            else:
                chat_lines, chat_meta = raw_chats, None

            cached_threads = {}
            for sort_key, res_key in (("new", "comments_new"), ("top", "comments_top")):
                path = results.get(res_key)
                if path:
                    raw = self._read_lines(path, "No comments found for this video.")
                    cached_threads[sort_key] = parse_comment_threads(raw)

            def _apply_results():
                self.panels["live_chats"].load_lines(chat_lines, chat_meta)
                self._cached_comment_threads = cached_threads

                preferred = COMMENT_SORT_MAP.get(self.comment_sort_var.get(), "new")
                if preferred in cached_threads:
                    self.panels["comments"].load_comment_threads(cached_threads[preferred])
                elif cached_threads:
                    fallback_key = next(iter(cached_threads))
                    self.comment_sort_var.set(COMMENT_SORT_LABELS[fallback_key])
                    self.panels["comments"].load_comment_threads(cached_threads[fallback_key])
                else:
                    self.panels["comments"].load_lines(["No comments found for this video."], None)

            self.after(0, _apply_results)
        except Exception as e:
            self.log(f"[ERROR] {e}")
        finally:
            self.set_running(False)


if __name__ == "__main__":
    app = App()
    app.mainloop()