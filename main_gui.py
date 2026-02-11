import customtkinter as ctk
from tkinterdnd2 import DND_FILES, TkinterDnD
from PIL import Image, ImageTk
import os
import threading
import io
import fitz
from pdf_processor import PDFProcessor
from locales import LOCALES
from tkinter import filedialog, messagebox
from config_manager import ConfigManager

# 强制执行黑白直角美学规范
THEME = {
    "bg": "#000000",
    "fg": "#FFFFFF",
    "border": "#333333",
    "hover": "#222222",
    "accent": "#FFFFFF",
    "corner": 0,
    "font_main": ("Yu Gothic UI", 12),
    "font_head": ("Yu Gothic UI Semilight", 22),
    "font_tech": ("Consolas", 11),
    "font_btn": ("Yu Gothic UI", 11, "bold"),
    "font_small": ("Yu Gothic UI", 9)
}

class Tk(ctk.CTk, TkinterDnD.DnDWrapper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.TkdndVersion = TkinterDnD._require(self)

class Darkroom(ctk.CTkToplevel):
    """沉浸式图像工作站 (暗房模式) - 保持专业全英文界面"""
    def __init__(self, parent, img_info, mode="extract", callback=None):
        super().__init__(parent)
        self.en = LOCALES.get("en", {}) # 防御性获取
        self.title(self.en.get("darkroom", "DARKROOM"))
        self.geometry("900x650")
        self.configure(fg_color=THEME["bg"])
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.transient(parent)
        self.grab_set()

        self.parent = parent
        self.img_info = img_info
        self.mode = mode # "extract" or "replace"
        self.callback = callback
        self.current_rotation = img_info.get("suggested_rotation", 0)
        self.raw_pil_img = self._get_raw_pil()
        
        self._setup_ui()
        self.update_idletasks() # 强制刷新布局以获取真实的 Canvas 尺寸
        self._update_preview()

    def _get_raw_pil(self):
        # 核心修复：如果是替换模式且已经有新图路径，优先加载新图
        if self.mode == "replace" and self.img_info.get("temp_new_path"):
            try:
                return Image.open(self.img_info["temp_new_path"])
            except Exception as e:
                print(f"[pdf6pro] Failed to load new image: {e}")
                # 失败了再回退到原始逻辑
        
        pix = fitz.Pixmap(self.parent.processor.doc, self.img_info["xref"])
        if pix.colorspace.n - pix.alpha < 3:
            img_data = pix.tobytes("ppm")
        else:
            pix = fitz.Pixmap(fitz.csRGB, pix)
            img_data = pix.tobytes("ppm")
        return Image.open(io.BytesIO(img_data))

    def _setup_ui(self):
        # 左侧预览区 - 增加暗房网格背景感
        self.preview_frame = ctk.CTkFrame(self, fg_color="#111111", border_width=1, border_color=THEME["border"], corner_radius=0)
        self.preview_frame.pack(side="left", fill="both", expand=True, padx=20, pady=20)
        
        # 模拟极简网格背景 (棋盘格)
        self.canvas = ctk.CTkCanvas(self.preview_frame, bg="#111111", highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self._draw_grid())

        self.preview_label = ctk.CTkLabel(self.canvas, text="", corner_radius=0)

        # 右侧控制面板
        self.ctrl_frame = ctk.CTkFrame(self, width=280, fg_color=THEME["bg"], corner_radius=0)
        self.ctrl_frame.pack(side="right", fill="y", padx=(0, 20), pady=20)
        self.ctrl_frame.pack_propagate(False)

        ctk.CTkLabel(self.ctrl_frame, text=self.en.get("label_img_control", "IMAGE CONTROL"), font=THEME["font_head"], text_color=THEME["fg"]).pack(pady=(0, 30))

        # 旋转控制
        rot_frame = ctk.CTkFrame(self.ctrl_frame, fg_color="transparent")
        rot_frame.pack(fill="x", pady=10)
        
        self.rot_label = ctk.CTkLabel(rot_frame, text=self.en.get("current_rot", "CURRENT: {}°").format(self.current_rotation), font=THEME["font_tech"], text_color="#888888")
        self.rot_label.pack(anchor="w")
        
        btn_rot = ctk.CTkButton(rot_frame, text=self.en.get("btn_rotate", "ROTATE 90°"), corner_radius=0, border_width=1, 
                               fg_color="transparent", border_color=THEME["border"], hover_color=THEME["hover"],
                               font=THEME["font_btn"],
                               command=self._rotate_action)
        btn_rot.pack(fill="x", pady=(5, 10))

        # 换图控制 (仅替换模式)
        if self.mode == "replace":
            btn_change = ctk.CTkButton(rot_frame, text=self.en.get("btn_change_img", "CHANGE IMAGE"), corner_radius=0, border_width=1, 
                                     fg_color="transparent", border_color=THEME["border"], hover_color=THEME["hover"],
                                     font=THEME["font_btn"],
                                     command=self._change_image_action)
            btn_change.pack(fill="x", pady=(0, 10))

        # 命名控制 (仅提取模式)
        if self.mode == "extract":
            ctk.CTkLabel(self.ctrl_frame, text=self.en.get("label_filename", "FILENAME"), font=THEME["font_main"]).pack(anchor="w", pady=(20, 0))
            self.name_entry = ctk.CTkEntry(self.ctrl_frame, corner_radius=0, border_width=1, font=THEME["font_main"],
                                         fg_color=THEME["bg"], border_color=THEME["border"], text_color=THEME["fg"])
            self.name_entry.pack(fill="x", pady=5)
            suggested = os.path.splitext(self.parent.processor._generate_safe_filename(self.parent.current_pdf, self.img_info["page"], self.img_info["xref"], self.img_info["ext"]))[0]
            self.name_entry.insert(0, suggested)

        # 底部确认
        btn_text = self.en.get("btn_confirm_ext", "CONFIRM") if self.mode == "extract" else self.en.get("btn_confirm_rep", "CONFIRM")
        self.confirm_btn = ctk.CTkButton(self.ctrl_frame, text=btn_text, corner_radius=0, 
                                        fg_color=THEME["fg"], text_color=THEME["bg"], hover_color="#CCCCCC",
                                        font=THEME["font_btn"], height=40,
                                        command=self._confirm_action)
        self.confirm_btn.pack(side="bottom", fill="x", pady=10)

    def _rotate_action(self):
        self.current_rotation = (self.current_rotation + 90) % 360
        self.rot_label.configure(text=self.en.get("current_rot", "CURRENT: {}°").format(self.current_rotation))
        self._update_preview()

    def _change_image_action(self):
        """在暗房内直接更换源图片"""
        new_img = filedialog.askopenfilename(filetypes=[("Image Files", "*.jpg *.png *.jpeg *.bmp")])
        if new_img:
            self.img_info["temp_new_path"] = new_img
            self.raw_pil_img = self._get_raw_pil()
            self._update_preview()

    def _draw_grid(self):
        """在预览区绘制极简网格背景 (棋盘格)"""
        self.canvas.delete("grid")
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        step = 20
        for y in range(0, h, step):
            for x in range(0, w, step):
                # 棋盘格逻辑：坐标之和的奇偶决定颜色
                if ((x // step) + (y // step)) % 2 == 0:
                    color = "#161616"
                else:
                    color = "#111111"
                self.canvas.create_rectangle(x, y, x+step, y+step, fill=color, outline="", tags="grid")
        self.canvas.tag_lower("grid")

    def _update_preview(self):
        # 旋转并缩放
        rot_map = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
        display_img = self.raw_pil_img
        if self.current_rotation % 360 != 0:
            display_img = display_img.transpose(rot_map.get(self.current_rotation % 360))
        
        # 适应预览框大小
        w, h = display_img.size
        container_w = self.canvas.winfo_width()
        container_h = self.canvas.winfo_height()
        
        # 防御性逻辑：如果尺寸异常（如 < 10px），使用合理的默认比例
        if container_w < 10 or container_h < 10:
            container_w = 600
            container_h = 600
        
        ratio = min(container_w/w, container_h/h) * 0.9 # 留一点边距
        new_size = (int(w*ratio), int(h*ratio))
        
        tk_img = ctk.CTkImage(light_image=display_img, dark_image=display_img, size=new_size)
        self.preview_label.configure(image=tk_img)
        
        # 在 Canvas 中心放置 Label
        self.canvas.delete("preview")
        self.canvas.create_window(container_w/2, container_h/2, window=self.preview_label, tags="preview")

    def _confirm_action(self):
        if self.mode == "extract":
            custom_name = self.name_entry.get()
            self.callback(self.img_info["xref"], self.current_rotation, custom_name)
        else:
            self.callback(self.img_info["xref"], self.current_rotation)
        self.destroy()

class Pdf6ProApp(Tk):
    def __init__(self):
        super().__init__()

        # 初始化配置管家
        self.config = ConfigManager()
        self.current_lang = self.config.get("language", "en")
        
        self.t = LOCALES.get(self.current_lang, {})
        self.translatable_widgets = [] # 存储 (widget, key, type)

        self.title(self.t.get("app_title", "pdf6pro"))
        
        ui_cfg = self.config.get("ui_settings", {})
        win_size = ui_cfg.get("window_size", [1000, 750])
        self.geometry(f"{win_size[0]}x{win_size[1]}")
        
        self.configure(fg_color=THEME["bg"])
        ctk.set_appearance_mode(self.config.get("appearance", "dark"))

        self.processor = PDFProcessor(
            output_dir=self.config.get("output_dir", "output"),
            image_quality=self.config.get("image_quality", 100)
        )
        self.current_pdf = None

        self._setup_ui()
        
        # 记忆功能：加载上次打开的文件
        if ui_cfg.get("remember_last_pdf", True):
            last_path = ui_cfg.get("last_pdf_path")
            if last_path and os.path.exists(last_path):
                self.after(200, lambda: self._load_pdf(last_path))

    def _register_widget(self, widget, key, attr="text"):
        """注册需要翻译的组件"""
        self.translatable_widgets.append((widget, key, attr))
        # 初始化设置
        if key in self.t:
            widget.configure(**{attr: self.t[key]})

    def _update_ui_text(self):
        """刷新所有注册组件的文本"""
        self.t = LOCALES[self.current_lang]
        self.title(self.t["app_title"])
        for widget, key, attr in self.translatable_widgets:
            try:
                if attr == "meta_update":
                    img_info = key
                    info_text = (self.t["meta_xref"].format(img_info['xref'], img_info['page']) + "\n" +
                                self.t["meta_size"].format(img_info['width'], img_info['height'], img_info['ext'].upper()) + "\n" +
                                self.t["meta_rot"].format(img_info['suggested_rotation']))
                    widget.configure(text=info_text)
                elif key in self.t:
                    widget.configure(**{attr: self.t[key]})
            except:
                continue
        # 特殊处理非注册但动态的文本
        if self.current_pdf:
            self.status_bar.configure(text=self.t["status_loaded"].format(len(self.processor.images_info)))
        else:
            self.status_bar.configure(text=self.t["status_ready"])

    def _toggle_language(self):
        self.current_lang = "zh" if self.current_lang == "en" else "en"
        self.config.set("language", self.current_lang) # 即时持久化
        self._update_ui_text()

    def _setup_ui(self):
        # 顶部拖拽区 (锋利直角)
        self.drop_frame = ctk.CTkFrame(self, height=180, corner_radius=0, border_width=1, border_color=THEME["border"], fg_color=THEME["bg"])
        self.drop_frame.pack(fill="x", padx=40, pady=40)
        self.drop_frame.pack_propagate(False)

        self.drop_label = ctk.CTkLabel(self.drop_frame, text="", 
                                      font=THEME["font_head"], text_color=THEME["fg"])
        self.drop_label.pack(expand=True)
        self._register_widget(self.drop_label, "drop_hint")

        # 注册拖拽
        self.drop_frame.drop_target_register(DND_FILES)
        self.drop_frame.dnd_bind('<<Drop>>', self._handle_drop)
        self.drop_label.bind("<Button-1>", lambda e: self._open_file_dialog())

        # 图片列表区
        self.scroll_frame = ctk.CTkScrollableFrame(self, label_text="", 
                                                 label_font=THEME["font_main"],
                                                 corner_radius=0, fg_color=THEME["bg"],
                                                 scrollbar_button_color=THEME["border"],
                                                 scrollbar_button_hover_color=THEME["hover"])
        self.scroll_frame.pack(fill="both", expand=True, padx=40, pady=(0, 40))
        # ctk scrollable frame 的 label 比较特殊，它是内部的一个 label 属性
        self._register_widget(self.scroll_frame._label, "assets_label")

        # 状态栏容器 (为了放置切换按钮)
        self.status_frame = ctk.CTkFrame(self, height=30, fg_color=THEME["bg"], corner_radius=0)
        self.status_frame.pack(fill="x", side="bottom")

        # 状态文本 (左侧)
        self.status_bar = ctk.CTkLabel(self.status_frame, text="", font=THEME["font_small"], 
                                      anchor="w", padx=40, fg_color=THEME["bg"], text_color="#666666")
        self.status_bar.pack(side="left", fill="x", expand=True)
        self._register_widget(self.status_bar, "status_ready")

        # 语言切换按钮 (右侧，极简风格)
        self.lang_btn = ctk.CTkButton(self.status_frame, text="ZH / EN", width=60, height=20,
                                     font=THEME["font_small"], corner_radius=0, border_width=1,
                                     fg_color="transparent", border_color=THEME["border"],
                                     hover_color=THEME["hover"], command=self._toggle_language)
        self.lang_btn.pack(side="right", padx=40, pady=5)


    def _handle_drop(self, event):
        file_path = event.data.strip('{}')
        if file_path.lower().endswith('.pdf'):
            self._load_pdf(file_path)
        else:
            messagebox.showwarning(self.t["warn_title"], self.t["err_invalid_format"])

    def _open_file_dialog(self):
        file_path = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
        if file_path:
            self._load_pdf(file_path)

    def _load_pdf(self, path):
        self.status_bar.configure(text=self.t["status_analyzing"].format(os.path.basename(path)))
        for child in self.scroll_frame.winfo_children():
            child.destroy()

        try:
            images = self.processor.load_pdf(path)
            self.current_pdf = path
            
            if not images:
                self.status_bar.configure(text=self.t["status_no_images"])
                return

            # 保存最后一次打开的路径
            ui_cfg = self.config.get("ui_settings", {})
            ui_cfg["last_pdf_path"] = path
            self.config.set("ui_settings", ui_cfg)

            for img in images:
                self._add_image_row(img)
            
            self.status_bar.configure(text=self.t["status_loaded"].format(len(images)))
        except Exception as e:
            messagebox.showerror(self.t["err_critical"], str(e))
            self.status_bar.configure(text=self.t["status_failed"])

    def _add_image_row(self, img_info):
        row = ctk.CTkFrame(self.scroll_frame, corner_radius=0, border_width=1, border_color=THEME["border"], fg_color=THEME["bg"])
        row.pack(fill="x", pady=10, padx=10)

        # 预览
        try:
            pix = fitz.Pixmap(self.processor.doc, img_info["xref"])
            if pix.colorspace.n - pix.alpha < 3:
                img_data = pix.tobytes("ppm")
            else:
                pix = fitz.Pixmap(fitz.csRGB, pix)
                img_data = pix.tobytes("ppm")
            
            pil_img = Image.open(io.BytesIO(img_data))
            if img_info["suggested_rotation"] != 0:
                rot_map = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
                pil_img = pil_img.transpose(rot_map.get(img_info["suggested_rotation"]))
            
            pil_img.thumbnail((120, 120))
            tk_img = ctk.CTkImage(light_image=pil_img, dark_image=pil_img, size=(120, 120))
            
            img_label = ctk.CTkLabel(row, image=tk_img, text="", corner_radius=0)
            img_label.pack(side="left", padx=15, pady=15)
        except:
            error_label = ctk.CTkLabel(row, text="PREVIEW\nUNAVAILABLE", width=120, font=THEME["font_tech"])
            error_label.pack(side="left", padx=15)

        # 详细元数据
        info_text = (self.t["meta_xref"].format(img_info['xref'], img_info['page']) + "\n" +
                    self.t["meta_size"].format(img_info['width'], img_info['height'], img_info['ext'].upper()) + "\n" +
                    self.t["meta_rot"].format(img_info['suggested_rotation']))
        
        info_label = ctk.CTkLabel(row, text=info_text, justify="left", font=THEME["font_tech"], text_color=THEME["fg"])
        info_label.pack(side="left", padx=20)
        # 记录元数据 label，切换语言时需要重新构造 text (因为它带变量)
        self.translatable_widgets.append((info_label, img_info, "meta_update"))

        # 操作按钮
        btn_frame = ctk.CTkFrame(row, fg_color="transparent")
        btn_frame.pack(side="right", padx=20)

        ext_btn = ctk.CTkButton(btn_frame, text="", width=110, height=32, corner_radius=0, border_width=1,
                               fg_color="transparent", border_color=THEME["border"], hover_color=THEME["hover"],
                               font=THEME["font_btn"],
                               command=lambda: self._open_darkroom(img_info, "extract"))
        ext_btn.pack(side="left", padx=5)
        self._register_widget(ext_btn, "btn_extract")

        rep_btn = ctk.CTkButton(btn_frame, text="", width=110, height=32, corner_radius=0, 
                               fg_color=THEME["fg"], text_color=THEME["bg"], hover_color="#CCCCCC",
                               font=THEME["font_btn"],
                               command=lambda: self._open_darkroom(img_info, "replace"))
        rep_btn.pack(side="left", padx=5)
        self._register_widget(rep_btn, "btn_replace")

    def _open_darkroom(self, img_info, mode):
        if mode == "extract":
            Darkroom(self, img_info, mode="extract", callback=self._final_extract)
        else:
            # 先选文件，再进暗房
            new_img = filedialog.askopenfilename(filetypes=[("Image Files", "*.jpg *.png *.jpeg *.bmp")])
            if new_img:
                img_info["temp_new_path"] = new_img
                Darkroom(self, img_info, mode="replace", callback=self._final_replace)

    def _final_extract(self, xref, rotation, custom_name):
        try:
            save_path = self.processor.extract_image(xref, None, rotation, custom_name)
            self.status_bar.configure(text=self.t["status_exported"].format(os.path.basename(save_path)))
            messagebox.showinfo(self.t["success_title"], self.t["success_exported"].format(save_path))
        except Exception as e:
            messagebox.showerror(self.t["err_title"], str(e))

    def _final_replace(self, xref, rotation):
        try:
            img_info = next(img for img in self.processor.images_info if img["xref"] == xref)
            new_img_path = img_info["temp_new_path"]
            
            # 改进：防止 MOD_MOD_ 嵌套，保持文件名优雅
            base_name = os.path.basename(self.current_pdf)
            if not base_name.startswith("MOD_"):
                base_name = f"MOD_{base_name}"
            
            output_path = os.path.join(self.processor.output_dir, base_name)
            success = self.processor.replace_image_atomic(xref, new_img_path, output_path, rotation)
            if success:
                # 处理器内部已经完成了物理覆盖和重载，UI 只需要同步刷新
                messagebox.showinfo(self.t["success_title"], self.t["success_replaced"].format(output_path))
                self.status_bar.configure(text=self.t["status_replacement_done"])
                
                # 关键：手动更新当前路径并触发 UI 全量刷新
                self.current_pdf = output_path
                self._load_pdf(output_path)
                
                if hasattr(self, 'darkroom') and self.darkroom:
                    self.darkroom.destroy()
            else:
                messagebox.showerror(self.t["err_title"], self.t["err_engine"])
        except Exception as e:
            messagebox.showerror(self.t["err_title"], str(e))

if __name__ == "__main__":
    try:
        app = Pdf6ProApp()
        app.mainloop()
    except KeyboardInterrupt:
        print("\n[pdf6pro] System terminated by user.")
        # 可以在这里添加任何需要的静默退出清理逻辑
    except Exception as e:
        print(f"\n[pdf6pro] Unexpected crash: {e}")
