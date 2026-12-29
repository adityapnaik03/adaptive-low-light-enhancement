import os
import argparse
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader
from src.dataset import LOLDataset
from src.model import LightweightUNet

class GradientLoss(nn.Module):
    """Encourages sharp edges and details"""
    def __init__(self):
        super().__init__()
        kernel_x = torch.tensor([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=torch.float32).unsqueeze(0).unsqueeze(0)
        kernel_y = torch.tensor([[-1, -2, -1], [0, 0, 0], [1, 2, 1]], dtype=torch.float32).unsqueeze(0).unsqueeze(0)
        self.register_buffer('kernel_x', kernel_x)
        self.register_buffer('kernel_y', kernel_y)

    def forward(self, pred, gt):
        # Compute gradients for all 3 channels
        pred_gray = torch.mean(pred, dim=1, keepdim=True)
        gt_gray = torch.mean(gt, dim=1, keepdim=True)
        grad_pred_x = F.conv2d(pred_gray, self.kernel_x, padding=1)
        grad_pred_y = F.conv2d(pred_gray, self.kernel_y, padding=1)
        grad_gt_x = F.conv2d(gt_gray, self.kernel_x, padding=1)
        grad_gt_y = F.conv2d(gt_gray, self.kernel_y, padding=1)
        return F.l1_loss(grad_pred_x, grad_gt_x) + F.l1_loss(grad_pred_y, grad_gt_y)

def train(mode="hybrid", epochs=25, batch_size=8, lr=0.0005, dataset_root="lol_dataset"):
    use_homo = (mode == "hybrid")
    print(f"\n==================================================================")
    print(f"  Training Model: Mode = [{'Proposed Hybrid' if use_homo else 'Pure CNN Baseline'}]")
    print(f"  Loss Function: L1 Pixel Loss + Gradient Edge Loss + MSE Loss")
    print(f"  Hyperparameters: Epochs={epochs}, Batch Size={batch_size}, LR={lr}")
    print(f"==================================================================")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using Compute Device: {device}")

    # Dataset & DataLoader
    train_dataset = LOLDataset(dataset_root, is_train=True, use_homomorphic=use_homo)
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True, num_workers=0)

    model = LightweightUNet().to(device)

    # Multi-term loss for high precision & sharpness
    criterion_l1 = nn.L1Loss()
    criterion_mse = nn.MSELoss()
    criterion_edge = GradientLoss().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)

    os.makedirs("checkpoints", exist_ok=True)
    save_path = f"checkpoints/{mode}_best.pth"

    best_loss = float("inf")

    for epoch in range(1, epochs + 1):
        model.train()
        running_loss = 0.0

        for inputs, targets, _ in train_loader:
            inputs, targets = inputs.to(device), targets.to(device)

            optimizer.zero_grad()
            outputs = model(inputs)

            # Combined multi-objective loss function
            loss = criterion_l1(outputs, targets) + 0.5 * criterion_mse(outputs, targets) + 0.2 * criterion_edge(outputs, targets)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * inputs.size(0)

        epoch_loss = running_loss / len(train_dataset)
        print(f"Epoch [{epoch:02d}/{epochs:02d}]  Combined Loss: {epoch_loss:.6f}")

        if epoch_loss < best_loss:
            best_loss = epoch_loss
            torch.save(model.state_dict(), save_path)

    print(f"\n[SUCCESS] Finished training {mode}! Model weights saved to: {save_path}\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", type=str, default="hybrid", choices=["hybrid", "pure_cnn"],
                        help="Choose 'hybrid' or 'pure_cnn'")
    parser.add_argument("--epochs", type=int, default=25)
    parser.add_argument("--batch_size", type=int, default=8)
    parser.add_argument("--lr", type=float, default=0.0005)
    args = parser.parse_args()

    train(mode=args.mode, epochs=args.epochs, batch_size=args.batch_size, lr=args.lr)
