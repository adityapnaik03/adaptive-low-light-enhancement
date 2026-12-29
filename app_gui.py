import os
import glob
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
        self.root.geometry("1150x740")
        self.root.configure(bg="#1e1e2e")

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.model = None
        self.load_hybrid_model()

        # UI Header
        header = tk.Label(root, text="Adaptive Low-Light Image Enhancement", font=("Arial", 18, "bold"), fg="#cdd6f4", bg="#1e1e2e")
        header.pack(pady=(10, 2))

        sub_header = tk.Label(root, text="Student: ADITYA P NAIK (NNM24IS011) | NMAMIT, Nitte", font=("Arial", 11, "bold"), fg="#89b4fa", bg="#1e1e2e")
        sub_header.pack(pady=(0, 10))

        # Button Controls Frame
        btn_frame = tk.Frame(root, bg="#1e1e2e")
        btn_frame.pack(pady=5)

        self.btn_browse = tk.Button(btn_frame, text="📁 Select Low-Light Image", font=("Arial", 11, "bold"), bg="#89b4fa", fg="#11111b", padx=12, pady=6, cursor="hand2", command=self.browse_image)
        self.btn_browse.grid(row=0, column=0, padx=10)

        self.btn_sample = tk.Button(btn_frame, text="🖼️ Load Sample Test Image", font=("Arial", 11), bg="#a6e3a1", fg="#11111b", padx=12, pady=6, cursor="hand2", command=self.load_sample)
        self.btn_sample.grid(row=0, column=1, padx=10)

        self.btn_enhance = tk.Button(btn_frame, text="⚡ Enhance Now", font=("Arial", 11, "bold"), bg="#f38ba8", fg="#11111b", padx=15, pady=6, cursor="hand2", command=self.process_enhancement)
        self.btn_enhance.grid(row=0, column=2, padx=10)

        # Image Display Frame
        self.display_frame = tk.Frame(root, bg="#181825", bd=2, relief=tk.GROOVE)
        self.display_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        self.display_frame.grid_rowconfigure(0, weight=1)
        self.display_frame.grid_columnconfigure(0, weight=1)
        self.display_frame.grid_columnconfigure(1, weight=1)
        self.display_frame.grid_columnconfigure(2, weight=1)

        self.panel_input, self.lbl_metrics_input = self.create_image_panel(self.display_frame, "1. Input (Low-Light)", 0)
        self.panel_trad, self.lbl_metrics_trad = self.create_image_panel(self.display_frame, "2. Traditional (Homomorphic)", 1)
        self.panel_hybrid, self.lbl_metrics_hybrid = self.create_image_panel(self.display_frame, "3. Proposed Hybrid (Filter + CNN)", 2)

        # Status Bar
        self.status_var = tk.StringVar(value="Ready. Click 'Load Sample Test Image' or select an image.")
        self.status_bar = tk.Label(root, textvariable=self.status_var, font=("Arial", 10), fg="#f9e2af", bg="#11111b", anchor="w", padx=15, pady=8)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)

        self.current_img_bgr = None
        self.gt_img_bgr = None

    def create_image_panel(self, parent, title, col):
        frame = tk.Frame(parent, bg="#181825")
        frame.grid(row=0, column=col, padx=10, pady=10, sticky="nsew")

        lbl_title = tk.Label(frame, text=title, font=("Arial", 12, "bold"), fg="#cdd6f4", bg="#181825")
        lbl_title.pack(side=tk.TOP, pady=4)

        lbl_img = tk.Label(frame, text="No Image Selected", font=("Arial", 10), fg="#6c7086", bg="#313244")
        lbl_img.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=5, pady=5)

        lbl_metrics = tk.Label(frame, text="", font=("Arial", 10, "bold"), fg="#a6e3a1", bg="#181825")
        lbl_metrics.pack(side=tk.BOTTOM, pady=6)
        return lbl_img, lbl_metrics

    def load_hybrid_model(self):
        ckpt_path = "checkpoints/hybrid_best.pth"
        if os.path.exists(ckpt_path):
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
        eval_dir = find_dataset_split("lol_dataset", ["eval15"])
        samples = sorted(glob.glob(os.path.join(eval_dir, "low", "*.png")) + glob.glob(os.path.join(eval_dir, "low", "*.jpg")))
        if samples:
            self.load_image_file(samples[0])
        else:
            messagebox.showwarning("Warning", "Could not locate eval15 test images.")

    def load_image_file(self, path):
        img = cv2.imread(path)
        if img is not None:
            self.current_img_bgr = cv2.resize(img, (256, 256))
            self.display_on_panel(self.current_img_bgr, self.panel_input)
            self.lbl_metrics_input.config(text="Status: Raw Low-Light")
            self.lbl_metrics_trad.config(text="")
            self.lbl_metrics_hybrid.config(text="")

            # Try loading corresponding ground truth if in LOL dataset
            high_path = path.replace("\\low\\", "\\high\\").replace("/low/", "/high/")
            if os.path.exists(high_path):
                self.gt_img_bgr = cv2.resize(cv2.imread(high_path), (256, 256))
            else:
                self.gt_img_bgr = None

            self.status_var.set(f"Loaded: {os.path.basename(path)}. Click '⚡ Enhance Now'.")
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

                self.lbl_metrics_trad.config(text=f"PSNR: {p_trad:.2f} dB | SSIM: {s_trad:.3f}", fg="#f38ba8")
                self.lbl_metrics_hybrid.config(text=f"PSNR: {p_hyb:.2f} dB | SSIM: {s_hyb:.3f} ★", fg="#a6e3a1")
            else:
                self.lbl_metrics_trad.config(text="Traditional Enhancement", fg="#f9e2af")
                self.lbl_metrics_hybrid.config(text="CNN Detail Refined", fg="#a6e3a1")

            self.status_var.set("Enhancement complete! Notice how the Hybrid model restores natural skin color and eliminates grain.")

    def display_on_panel(self, bgr_img, panel):
        rgb = cv2.cvtColor(bgr_img, cv2.COLOR_BGR2RGB)
        im_pil = Image.fromarray(rgb).resize((290, 290), Image.Resampling.LANCZOS)
        img_tk = ImageTk.PhotoImage(im_pil)
        panel.config(image=img_tk, text="")
        panel.image = img_tk

if __name__ == "__main__":
    root = tk.Tk()
    app = LowLightApp(root)
    root.mainloop()
