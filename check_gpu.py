import torch
import subprocess

def check_gpu():
    print("=" * 60)
    print("Checking GPU and CUDA Availability")
    print("=" * 60)
    
    cuda_available = torch.cuda.is_available()
    print(f"PyTorch CUDA Available: {cuda_available}")
    
    if cuda_available:
        print(f"GPU Device Count: {torch.cuda.device_count()}")
        print(f"GPU Name: {torch.cuda.get_device_name(0)}")
        print("[✓] Your code will automatically use the GPU!")
    else:
        print("\n[!] PyTorch currently installed is CPU-only.")
        # Check if NVIDIA hardware exists on the machine
        try:
            output = subprocess.check_output("nvidia-smi", shell=True).decode()
            print("\n[✓] NVIDIA GPU hardware detected via nvidia-smi:")
            print(output.split("\n")[2:9])
            print("\nTo enable GPU acceleration, install PyTorch with CUDA:")
            print("pip install torch torchvision --index-url https://download.pytorch.org/whl/cu124")
        except Exception:
            print("No NVIDIA GPU driver or 'nvidia-smi' found on this machine.")

if __name__ == "__main__":
    check_gpu()
