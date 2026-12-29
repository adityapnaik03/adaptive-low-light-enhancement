import os
import glob
import cv2
import torch
from torch.utils.data import Dataset
from src.homomorphic import homomorphic_filter

def find_dataset_split(root_dir, split_names):
    """
    Finds split directory matching any of the split_names (e.g. ['our485', 'our_485'])
    """
    if isinstance(split_names, str):
        split_names = [split_names]

    # Check direct match
    for s in split_names:
        p = os.path.join(root_dir, s)
        if os.path.exists(p):
            return p

    # Walk directory
    for r, dirs, _ in os.walk(root_dir):
        for s in split_names:
            if s in dirs:
                return os.path.join(r, s)

    # Check in current working directory
    for s in split_names:
        for r, dirs, _ in os.walk("."):
            if s in dirs:
                return os.path.join(r, s)

    return os.path.join(root_dir, split_names[0])

class LOLDataset(Dataset):
    """
    Dataset loader for LOL (Low-Light) paired images.
    Supports:
      - Pure CNN mode (use_homomorphic=False)
      - Hybrid mode (use_homomorphic=True)
    """
    def __init__(self, root_dir="lol_dataset", is_train=True, use_homomorphic=False, img_size=(256, 256)):
        self.use_homomorphic = use_homomorphic
        self.img_size = img_size

        split_names = ["our485", "our_485"] if is_train else ["eval15"]
        split_dir = find_dataset_split(root_dir, split_names)
        self.low_dir = os.path.join(split_dir, "low")
        self.high_dir = os.path.join(split_dir, "high")

        self.low_images = sorted(glob.glob(os.path.join(self.low_dir, "*.png")) +
                                 glob.glob(os.path.join(self.low_dir, "*.jpg")) +
                                 glob.glob(os.path.join(self.low_dir, "*.jpeg")))

        print(f"Loaded {len(self.low_images)} images from {self.low_dir}")

    def __len__(self):
        return len(self.low_images)

    def __getitem__(self, idx):
        low_path = self.low_images[idx]
        filename = os.path.basename(low_path)
        high_path = os.path.join(self.high_dir, filename)

        low_img = cv2.imread(low_path)
        high_img = cv2.imread(high_path)

        if low_img is None or high_img is None:
            raise FileNotFoundError(f"Could not load image pair: {low_path} or {high_path}")

        low_img = cv2.resize(low_img, self.img_size)
        high_img = cv2.resize(high_img, self.img_size)

        # Apply homomorphic filter for Hybrid mode
        if self.use_homomorphic:
            input_img = homomorphic_filter(low_img)
        else:
            input_img = low_img

        # Convert to RGB and normalize to [0, 1] Tensor
        input_rgb = cv2.cvtColor(input_img, cv2.COLOR_BGR2RGB)
        high_rgb = cv2.cvtColor(high_img, cv2.COLOR_BGR2RGB)

        input_tensor = torch.from_numpy(input_rgb).permute(2, 0, 1).float() / 255.0
        high_tensor = torch.from_numpy(high_rgb).permute(2, 0, 1).float() / 255.0

        return input_tensor, high_tensor, filename
