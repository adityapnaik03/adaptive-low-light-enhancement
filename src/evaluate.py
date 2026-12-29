import os
import time
import glob
import cv2
import numpy as np
import torch
from src.homomorphic import homomorphic_filter
from src.model import LightweightUNet
from src.dataset import find_dataset_split
from src.metrics import calculate_psnr, calculate_ssim, calculate_mse, calculate_lpips, calculate_niqe

def evaluate_models(dataset_root="lol_dataset", pure_cnn_weights="checkpoints/pure_cnn_best.pth", hybrid_weights="checkpoints/hybrid_best.pth"):
    eval_split = find_dataset_split(dataset_root, ["eval15"])
    eval_low_dir = os.path.join(eval_split, "low")
    eval_high_dir = os.path.join(eval_split, "high")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    # Load Pure CNN if weights exist
    cnn_model = None
    if os.path.exists(pure_cnn_weights):
        cnn_model = LightweightUNet().to(device)
        cnn_model.load_state_dict(torch.load(pure_cnn_weights, map_location=device))
        cnn_model.eval()

    # Load Proposed Hybrid if weights exist
    hybrid_model = None
    if os.path.exists(hybrid_weights):
        hybrid_model = LightweightUNet().to(device)
        hybrid_model.load_state_dict(torch.load(hybrid_weights, map_location=device))
        hybrid_model.eval()

    image_paths = sorted(glob.glob(os.path.join(eval_low_dir, "*.png")) +
                         glob.glob(os.path.join(eval_low_dir, "*.jpg")))

    if not image_paths:
        print(f"[!] No test images found in {eval_low_dir}.")
        return

    # All 6 Metrics from your Presentation
    metrics_list = ["psnr", "ssim", "mse", "lpips", "niqe", "time"]

    results = {
        "Traditional": {m: [] for m in metrics_list},
        "Pure CNN": {m: [] for m in metrics_list},
        "Proposed Hybrid": {m: [] for m in metrics_list}
    }

    print(f"\n==================================================================")
    print(f"Evaluating All 6 Metrics on {len(image_paths)} Test Images from {eval_low_dir}")
    print(f"==================================================================")

    for low_path in image_paths:
        fname = os.path.basename(low_path)
        high_path = os.path.join(eval_high_dir, fname)

        low_bgr = cv2.imread(low_path)
        high_bgr = cv2.imread(high_path) if os.path.exists(high_path) else None

        if low_bgr is None or high_bgr is None:
            continue

        low_bgr = cv2.resize(low_bgr, (256, 256))
        high_bgr = cv2.resize(high_bgr, (256, 256))
        gt_rgb = cv2.cvtColor(high_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

        # 1. Traditional Method (Homomorphic Filter)
        t0 = time.time()
        trad_bgr = homomorphic_filter(low_bgr)
        trad_time = (time.time() - t0) * 1000
        trad_rgb = cv2.cvtColor(trad_bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0

        results["Traditional"]["psnr"].append(calculate_psnr(trad_rgb, gt_rgb))
        results["Traditional"]["ssim"].append(calculate_ssim(trad_rgb, gt_rgb))
        results["Traditional"]["mse"].append(calculate_mse(trad_rgb, gt_rgb))
        results["Traditional"]["lpips"].append(calculate_lpips(trad_rgb, gt_rgb))
        results["Traditional"]["niqe"].append(calculate_niqe(trad_rgb))
        results["Traditional"]["time"].append(trad_time)

        # 2. Pure CNN Method
        if cnn_model:
            inp = torch.from_numpy(cv2.cvtColor(low_bgr, cv2.COLOR_BGR2RGB)).permute(2, 0, 1).unsqueeze(0).float().to(device) / 255.0
            t0 = time.time()
            with torch.no_grad():
                out = cnn_model(inp)
            cnn_time = (time.time() - t0) * 1000
            out_rgb = out.squeeze().permute(1, 2, 0).cpu().numpy()

            results["Pure CNN"]["psnr"].append(calculate_psnr(out_rgb, gt_rgb))
            results["Pure CNN"]["ssim"].append(calculate_ssim(out_rgb, gt_rgb))
            results["Pure CNN"]["mse"].append(calculate_mse(out_rgb, gt_rgb))
            results["Pure CNN"]["lpips"].append(calculate_lpips(out_rgb, gt_rgb))
            results["Pure CNN"]["niqe"].append(calculate_niqe(out_rgb))
            results["Pure CNN"]["time"].append(cnn_time)

        # 3. Proposed Hybrid Method
        if hybrid_model:
            t0 = time.time()
            homo_bgr = homomorphic_filter(low_bgr)
            inp = torch.from_numpy(cv2.cvtColor(homo_bgr, cv2.COLOR_BGR2RGB)).permute(2, 0, 1).unsqueeze(0).float().to(device) / 255.0
            with torch.no_grad():
                out = hybrid_model(inp)
            hybrid_time = (time.time() - t0) * 1000
            out_rgb = out.squeeze().permute(1, 2, 0).cpu().numpy()

            results["Proposed Hybrid"]["psnr"].append(calculate_psnr(out_rgb, gt_rgb))
            results["Proposed Hybrid"]["ssim"].append(calculate_ssim(out_rgb, gt_rgb))
            results["Proposed Hybrid"]["mse"].append(calculate_mse(out_rgb, gt_rgb))
            results["Proposed Hybrid"]["lpips"].append(calculate_lpips(out_rgb, gt_rgb))
            results["Proposed Hybrid"]["niqe"].append(calculate_niqe(out_rgb))
            results["Proposed Hybrid"]["time"].append(hybrid_time)

    # Print Summary Table Matching PPT
    labels = {
        "psnr": "PSNR (Image quality) ↑",
        "ssim": "SSIM (Structural similarity) ↑",
        "mse": "MSE (Pixel error) ↓",
        "lpips": "LPIPS (Perceptual quality) ↓",
        "niqe": "NIQE (Image naturalness) ↓",
        "time": "Processing Time (ms) ↓"
    }

    print("\n" + "="*80)
    print("                     FINAL COMPARATIVE RESULTS TABLE")
    print("="*80)
    print(f"{'Evaluation Metric':<35} | {'Traditional':<12} | {'Pure CNN':<12} | {'Proposed Hybrid':<12}")
    print("-" * 80)
    for m in metrics_list:
        val_trad = f"{np.mean(results['Traditional'][m]):.4f}" if results["Traditional"][m] else "N/A"
        val_cnn = f"{np.mean(results['Pure CNN'][m]):.4f}" if results["Pure CNN"][m] else "Not Trained"
        val_hyb = f"{np.mean(results['Proposed Hybrid'][m]):.4f}" if results["Proposed Hybrid"][m] else "Not Trained"
        print(f"{labels[m]:<35} | {val_trad:<12} | {val_cnn:<12} | {val_hyb:<12}")
    print("="*80)

if __name__ == "__main__":
    evaluate_models("lol_dataset")
