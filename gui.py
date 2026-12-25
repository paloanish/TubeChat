from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import Image, ImageDraw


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

class ChatsPanel(ctk.CTkFrame):
    def __init__(self, master, placeholder, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self.search_entry = ctk.CTkEntry(self, placeholder_text=f"Enter Text to Search in {placeholder}...")
        self.search_entry.grid(row=0, column=0, padx=(10, 5), pady=(10, 5), sticky="ew")

        self.search_btn = ctk.CTkButton(self, text="Search", width=90, command=self.on_search)
        self.search_btn.grid(row=0, column=1, padx=(5, 10), pady=(10, 5), sticky="ew")

        self.search_options_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.search_options_frame.grid(row=1, column=0, columnspan=2, padx=10, pady=(0, 8), sticky="ew")

        self.case_checkbox = ctk.CTkCheckBox(self.search_options_frame, text="Match Case")
        self.case_checkbox.pack(side="left", padx=(0, 10), pady=5)

        self.prev_search_btn = ctk.CTkButton(self.search_options_frame, text="Previous", width=90, command=self.on_prev_search)
        self.prev_search_btn.pack(side="left", padx=10, pady=5)

        self.next_search_btn = ctk.CTkButton(self.search_options_frame, text="Next", width=90, command=self.on_next_search)
        self.next_search_btn.pack(side="left", padx=(0, 10), pady=5)

        self.status_label = ctk.CTkLabel(self.search_options_frame, text="No Results Found", font=("", 14), text_color="gray70")
        self.status_label.pack(side="left", padx=10, pady=5)

        self.textbox = ctk.CTkTextbox(self, state="disabled", font=("Consolas", 12))
        self.textbox.grid(row=2, column=0, columnspan=2, padx=10, pady=(0, 10), sticky="nsew")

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

    def on_search(self):
        pass

    def on_prev_search(self):
        pass

    def on_next_search(self):
        pass

    def on_prev_page(self):
        pass

    def on_next_page(self):
        pass

    def on_jump_page(self):
        pass

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("TubeChat")
        self.minsize(900, 700)

        self.grid_rowconfigure(0, weight=0)
        self.grid_rowconfigure(1, weight=1)

        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)

        self.live_chats_icon = ctk.CTkImage(create_live_chats_icon(), size=(28, 28))
        self.comments_icon = ctk.CTkImage(create_comments_icon(), size=(28, 28))
        self.logs_icon = ctk.CTkImage(create_logs_icon(), size=(28, 28))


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

        self.download_btn = ctk.CTkButton(self.url_frame, text="Download", width=90, command=self.download_chats)
        self.download_btn.grid(row=1, column=2, padx=(5, 10), pady=10)


        self.options_frame = ctk.CTkFrame(self, corner_radius=0)
        self.options_frame.grid(row=1, column=0, padx=(10, 5), pady=(5, 10), sticky="nsew")

        self.live_chats_btn = ctk.CTkButton(self.options_frame, border_spacing=10, text="Live Chats",
                                            fg_color="transparent", text_color="gray90", hover_color="gray30",
                                            image=self.live_chats_icon, anchor="w", command=lambda: self.select_panel_by_name("live_chats"))
        self.live_chats_btn.grid(row=0, column=0, sticky="ew")

        self.comments_btn = ctk.CTkButton(self.options_frame, border_spacing=10, text="Comments",
                                            fg_color="transparent", text_color="gray90", hover_color="gray30",
                                            image=self.comments_icon, anchor="w", command=lambda: self.select_panel_by_name("comments"))
        self.comments_btn.grid(row=1, column=0, sticky="ew")

        self.logs_btn = ctk.CTkButton(self.options_frame, border_spacing=10, text="Logs",
                                        fg_color="transparent", text_color="gray90", hover_color="gray30",
                                        image=self.logs_icon, anchor="w", command=lambda: self.select_panel_by_name("logs"))
        self.logs_btn.grid(row=2, column=0, sticky="ew")


        self.chats_frame = ctk.CTkFrame(self, corner_radius=0)
        self.chats_frame.grid(row=1, column=1, padx=(5, 10), pady=(5, 10), sticky="nsew")
        self.chats_frame.grid_columnconfigure(0, weight=1)
        self.chats_frame.grid_rowconfigure(0, weight=1)

        self.panels = {
            "live_chats": ChatsPanel(self.chats_frame, "Live Chats"),
            "comments": ChatsPanel(self.chats_frame, "Comments"),
            "logs": ChatsPanel(self.chats_frame, "Logs"),
        }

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
            def reset_all_btns():
                self.live_chats_btn.configure(fg_color="transparent")
                self.comments_btn.configure(fg_color="transparent")
                self.logs_btn.configure(fg_color="transparent")

            match name:
                case "live_chats":
                    reset_all_btns()
                    self.live_chats_btn.configure(fg_color="gray25")
                    self.switch_panel("live_chats")
                case "comments":
                    reset_all_btns()
                    self.comments_btn.configure(fg_color="gray25")
                    self.switch_panel("comments")
                case "logs":
                    reset_all_btns()
                    self.logs_btn.configure(fg_color="gray25")
                    self.switch_panel("logs")

    def download_chats(self):
        pass

if __name__ == "__main__":
    app = App()
    app.mainloop()