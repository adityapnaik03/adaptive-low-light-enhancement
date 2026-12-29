import os
import glob
import random
import cv2
import numpy as np
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
import torch

from src.homomorphic import homomorphic_filter
from src.model import LightweightUNet
from src.dataset import find_dataset_split
from src.metrics import calculate_psnr, calculate_ssim


class LowLightApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Aditya P Naik (NNM24IS011) - Adaptive Low-Light Image Enhancement System")
        self.root.geometry("1200x760")
        self.root.minsize(1020, 660)
        self.root.configure(bg="#0f172a")

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.load_hybrid_model()

        self.current_img_bgr = None
        self.gt_img_bgr = None
        self.sample_queue = []
        self.last_sample_path = None

        # Header Section
        header_frame = tk.Frame(root, bg="#0f172a")
        header_frame.pack(fill=tk.X, padx=24, pady=(16, 8))

        header = tk.Label(
            header_frame,
            text="Adaptive Low-Light Image Enhancement",
            font=("Segoe UI", 20, "bold"),
            fg="#f8fafc",
            bg="#0f172a",
        )
        header.pack()

        sub_header = tk.Label(
            header_frame,
            text="ADITYA P NAIK (NNM24IS011)  •  NMAMIT, Nitte  •  Homomorphic Filtering + U-Net CNN",
            font=("Segoe UI", 10, "bold"),
            fg="#38bdf8",
            bg="#0f172a",
        )
        sub_header.pack(pady=(2, 0))

        # Button Controls Frame
        btn_frame = tk.Frame(root, bg="#0f172a")
        btn_frame.pack(pady=(8, 12))

        self.btn_browse = self._make_button(
            btn_frame,
            text="📁  Select Low-Light Image",
            bg="#38bdf8",
            hover_bg="#7dd3fc",
            fg="#0f172a",
            command=self.browse_image,
        )
        self.btn_browse.grid(row=0, column=0, padx=8)

        self.btn_sample = self._make_button(
            btn_frame,
            text="🖼️  Load Sample Test Image",
            bg="#34d399",
            hover_bg="#6ee7b7",
            fg="#0f172a",
            command=self.load_sample,
        )
        self.btn_sample.grid(row=0, column=1, padx=8)

        self.btn_enhance = self._make_button(
            btn_frame,
            text="⚡  Enhance Now",
            bg="#fb7185",
            hover_bg="#fda4af",
            fg="#0f172a",
            command=self.process_enhancement,
        )
        self.btn_enhance.grid(row=0, column=2, padx=8)

        # Equal-Width 3-Panel Display Container
        self.display_frame = tk.Frame(root, bg="#0f172a")
        self.display_frame.pack(fill=tk.BOTH, expand=True, padx=24, pady=(4, 14))

        self.display_frame.grid_rowconfigure(0, weight=1)
        for col in range(3):
            self.display_frame.grid_columnconfigure(col, weight=1, uniform="equal_panel")

        self.panel_input, self.lbl_metrics_input = self.create_image_panel(
            self.display_frame, "1. Input (Low-Light)", "#38bdf8", 0
        )
        self.panel_trad, self.lbl_metrics_trad = self.create_image_panel(
            self.display_frame, "2. Traditional (Homomorphic)", "#fbbf24", 1
        )
        self.panel_hybrid, self.lbl_metrics_hybrid = self.create_image_panel(
            self.display_frame, "3. Proposed Hybrid (Filter + CNN)", "#34d399", 2
        )

        # Status Bar
        status_container = tk.Frame(root, bg="#1e293b", highlightbackground="#334155", highlightthickness=1)
        status_container.pack(fill=tk.X, side=tk.BOTTOM)

        self.status_var = tk.StringVar(value="Ready. Click 'Load Sample Test Image' or select an image.")
        self.status_bar = tk.Label(
            status_container,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg="#fde68a",
            bg="#1e293b",
            anchor="w",
            padx=16,
            pady=8,
        )
        self.status_bar.pack(side=tk.LEFT, fill=tk.X, expand=True)

        device_badge = tk.Label(
            status_container,
            text=f"Device: {self.device.type.upper()}",
            font=("Segoe UI", 9, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
            padx=16,
            pady=8,
        )
        device_badge.pack(side=tk.RIGHT)

    def _make_button(self, parent, text, bg, hover_bg, fg, command):
        btn = tk.Button(
            parent,
            text=text,
            font=("Segoe UI", 10, "bold"),
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            relief=tk.FLAT,
            bd=0,
            padx=16,
            pady=9,
            cursor="hand2",
            command=command,
        )
        btn.bind("<Enter>", lambda _e: btn.config(bg=hover_bg))
        btn.bind("<Leave>", lambda _e: btn.config(bg=bg))
        return btn

    def create_image_panel(self, parent, title, accent_color, col):
        card = tk.Frame(
            parent,
            bg="#1e293b",
            highlightbackground="#334155",
            highlightthickness=1,
        )
        card.grid(row=0, column=col, padx=8, pady=4, sticky="nsew")

        # Top colored accent strip
        accent_bar = tk.Frame(card, bg=accent_color, height=4)
        accent_bar.pack(fill=tk.X, side=tk.TOP)

        lbl_title = tk.Label(
            card,
            text=title,
            font=("Segoe UI", 11, "bold"),
            fg="#f1f5f9",
            bg="#1e293b",
        )
        lbl_title.pack(side=tk.TOP, pady=(12, 8))

        # Inner viewport container keeps all 3 image areas identical in size
        viewport = tk.Frame(card, bg="#0b1120", highlightbackground="#334155", highlightthickness=1)
        viewport.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=12, pady=4)
        viewport.pack_propagate(False)

        lbl_img = tk.Label(
            viewport,
            text="No Image Selected",
            font=("Segoe UI", 10),
            fg="#64748b",
            bg="#0b1120",
        )
        lbl_img.pack(fill=tk.BOTH, expand=True)

        lbl_metrics = tk.Label(
            card,
            text="—",
            font=("Segoe UI", 10, "bold"),
            fg="#94a3b8",
            bg="#1e293b",
        )
        lbl_metrics.pack(side=tk.BOTTOM, pady=(8, 12))
        return lbl_img, lbl_metrics

    def load_hybrid_model(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        candidates = [
            os.path.join(base_dir, "checkpoints", "hybrid_best.pth"),
            os.path.join(base_dir, "..", "checkpoints", "hybrid_best.pth"),
            "checkpoints/hybrid_best.pth",
        ]
        ckpt_path = next((p for p in candidates if os.path.exists(p)), None)
        if ckpt_path:
            try:
                self.model = LightweightUNet().to(self.device)
                self.model.load_state_dict(torch.load(ckpt_path, map_location=self.device))
                self.model.eval()
            except Exception as e:
                print(f"Could not load weights: {e}")

    def browse_image(self):
        path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png;*.jpg;*.jpeg;*.bmp")])
        if path:
            self.load_image_file(path)

    def load_sample(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        search_roots = [
            os.path.join(base_dir, "lol_dataset"),
            os.path.join(base_dir, "..", "lol_dataset"),
            "lol_dataset",
        ]
        samples = []
        for root_dir in search_roots:
            eval_dir = find_dataset_split(root_dir, ["eval15"])
            samples = sorted(
                glob.glob(os.path.join(eval_dir, "low", "*.png"))
                + glob.glob(os.path.join(eval_dir, "low", "*.jpg"))
            )
            if samples:
                break
        if not samples:
            messagebox.showwarning("Warning", "Could not locate eval15 test images.")
            return

        # Refill a shuffled queue when empty so every click shows a different image
        if not self.sample_queue:
            self.sample_queue = samples.copy()
            random.shuffle(self.sample_queue)
            if len(self.sample_queue) > 1 and self.sample_queue[-1] == self.last_sample_path:
                self.sample_queue[0], self.sample_queue[-1] = self.sample_queue[-1], self.sample_queue[0]

        chosen = self.sample_queue.pop()
        self.last_sample_path = chosen
        self.load_image_file(chosen)

    def reset_output_panel(self, panel, metrics_label):
        panel.config(image="", text="Click 'Enhance Now'")
        panel.image = None
        metrics_label.config(text="—", fg="#94a3b8")

    def load_image_file(self, path):
        img = cv2.imread(path)
        if img is not None:
            self.current_img_bgr = cv2.resize(img, (256, 256))
            self.display_on_panel(self.current_img_bgr, self.panel_input)
            self.lbl_metrics_input.config(text=f"File: {os.path.basename(path)}", fg="#38bdf8")

            self.reset_output_panel(self.panel_trad, self.lbl_metrics_trad)
            self.reset_output_panel(self.panel_hybrid, self.lbl_metrics_hybrid)

            # Try loading corresponding ground truth if in LOL dataset
            high_path = path.replace("\\low\\", "\\high\\").replace("/low/", "/high/")
            if os.path.exists(high_path):
                self.gt_img_bgr = cv2.resize(cv2.imread(high_path), (256, 256))
            else:
                self.gt_img_bgr = None

            self.status_var.set(f"Loaded sample: {os.path.basename(path)} — click 'Enhance Now' to compare.")
        else:
            messagebox.showerror("Error", "Failed to load selected image.")

    def process_enhancement(self):
        if self.current_img_bgr is None:
            messagebox.showwarning("Warning", "Please select an image first.")
            return

        self.status_var.set("Processing enhancement...")
        self.root.update()

        # 1. Traditional Homomorphic
        trad_bgr = homomorphic_filter(self.current_img_bgr)
        self.display_on_panel(trad_bgr, self.panel_trad)

        # 2. Hybrid Model Prediction
        if self.model is None:
            self.load_hybrid_model()

        if self.model is not None:
            homo_rgb = cv2.cvtColor(trad_bgr, cv2.COLOR_BGR2RGB)
            inp = torch.from_numpy(homo_rgb).permute(2, 0, 1).unsqueeze(0).float().to(self.device) / 255.0
            with torch.no_grad():
                out = self.model(inp)
            out_rgb = out.squeeze().permute(1, 2, 0).cpu().numpy()
            out_bgr = cv2.cvtColor(np.clip(out_rgb * 255, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR)
            self.display_on_panel(out_bgr, self.panel_hybrid)

            # Compute and display real metrics if ground truth is available
            if self.gt_img_bgr is not None:
                gt_rgb = cv2.cvtColor(self.gt_img_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
                p_trad = calculate_psnr(cv2.cvtColor(trad_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0, gt_rgb)
                s_trad = calculate_ssim(cv2.cvtColor(trad_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0, gt_rgb)
                p_hyb = calculate_psnr(out_rgb, gt_rgb)
                s_hyb = calculate_ssim(out_rgb, gt_rgb)

                self.lbl_metrics_trad.config(text=f"PSNR: {p_trad:.2f} dB  |  SSIM: {s_trad:.3f}", fg="#fbbf24")
                self.lbl_metrics_hybrid.config(text=f"PSNR: {p_hyb:.2f} dB  |  SSIM: {s_hyb:.3f}  ★", fg="#34d399")
            else:
                self.lbl_metrics_trad.config(text="Traditional Enhancement", fg="#fbbf24")
                self.lbl_metrics_hybrid.config(text="CNN Detail Refined", fg="#34d399")

            self.status_var.set("Enhancement complete! Hybrid model refines details and suppresses low-light noise.")
        else:
            self.status_var.set("Homomorphic filter applied. (Hybrid checkpoint not found at checkpoints/hybrid_best.pth)")

    def display_on_panel(self, bgr_img, panel):
        rgb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        im_pil = Image.fromarray(rgb).resize((300, 300), Image.Resampling.LANCZOS)
        img_tk = ImageTk.PhotoImage(im_pil)
        panel.config(image=img_tk, text="")
        panel.image = img_tk


if __name__ == "__main__":
    root = tk.Tk()
    app = LowLightApp(root)
    root.mainloop()
