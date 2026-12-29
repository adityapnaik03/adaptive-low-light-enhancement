import os
import sys
import glob
import cv2
import torch
import numpy as np
import matplotlib.pyplot as plt
from src.homomorphic import homomorphic_filter
from src.model import LightweightUNet
from src.dataset import find_dataset_split

def run_demo(low_image_path=None, hybrid_ckpt="checkpoints/hybrid_best.pth", output_path="outputs/visual_comparison.png"):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # If no image path is passed, pick the first image in eval15/low
    if not low_image_path or not os.path.exists(low_image_path):
        eval_dir = find_dataset_split("lol_dataset", ["eval15"])
        low_candidates = glob.glob(os.path.join(eval_dir, "low", "*.png")) + glob.glob(os.path.join(eval_dir, "low", "*.jpg"))
        if low_candidates:
            low_image_path = low_candidates[0]
            print(f"Auto-selected test image: {low_image_path}")
        else:
            print("No test image found.")
            return

    # Derive high ground-truth path
    high_image_path = low_image_path.replace("\\low\\", "\\high\\").replace("/low/", "/high/")

    low_bgr = cv2.imread(low_image_path)
    low_bgr = cv2.resize(low_bgr, (256, 256))
    low_rgb = cv2.cvtColor(low_bgr, cv2.COLOR_BGR2RGB)

    # 1. Traditional Homomorphic
    homo_bgr = homomorphic_filter(low_bgr)
    homo_rgb = cv2.cvtColor(homo_bgr, cv2.COLOR_BGR2RGB)

    # 2. Hybrid Model Prediction
    hybrid_rgb = None
    if os.path.exists(hybrid_ckpt):
        model = LightweightUNet().to(device)
        model.load_state_dict(torch.load(hybrid_ckpt, map_location=device))
        model.eval()

        inp = torch.from_numpy(homo_rgb).permute(2, 0, 1).unsqueeze(0).float().to(device) / 255.0
        with torch.no_grad():
            out = model(inp)
        hybrid_rgb = out.squeeze().permute(1, 2, 0).cpu().numpy()
        hybrid_rgb = np.clip(hybrid_rgb * 255, 0, 255).astype(np.uint8)

    # 3. Ground Truth
    gt_rgb = None
    if os.path.exists(high_image_path):
        gt_bgr = cv2.imread(high_image_path)
        gt_bgr = cv2.resize(gt_bgr, (256, 256))
        gt_rgb = cv2.cvtColor(gt_bgr, cv2.COLOR_BGR2RGB)

    images = [low_rgb, homo_rgb]
    titles = ["Input Low-Light", "Traditional (Homomorphic)"]

    if hybrid_rgb is not None:
        images.append(hybrid_rgb)
        titles.append("Proposed Hybrid (Filter + CNN)")

    if gt_rgb is not None:
        images.append(gt_rgb)
        titles.append("Ground Truth (Normal Light)")

    num_cols = len(images)
    plt.figure(figsize=(4 * num_cols, 4))
    for i, (img, title) in enumerate(zip(images, titles)):
        plt.subplot(1, num_cols, i + 1)
        plt.imshow(img)
        plt.title(title, fontsize=12)
        plt.axis("off")

    plt.tight_layout()
    plt.savefig(output_path, dpi=300, bbox_inches="tight")
    print(f"[✓] Visual comparison plot saved to: {output_path}")
    plt.show()

if __name__ == "__main__":
    img_arg = sys.argv[1] if len(sys.argv) > 1 else None
    run_demo(img_arg)
