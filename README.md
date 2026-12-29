# Adaptive Low-Light Image Enhancement Using Homomorphic Filtering and CNNs

**Student Details:**
- **Name:** ADITYA P NAIK
- **USN:** NNM24IS011
- **Class / Sem:** 5 SEM (IS3233-1)
- **Department:** Information Science & Engineering, NMAM Institute of Technology, Nitte

---

## 1. Installation
Install the required Python packages:
```bash
pip install -r requirements.txt
```

---

## 2. Dataset Setup
Download the **LOL Dataset** and place it in the `lol_dataset/` directory:
```
lol_dataset/
├── our485/
│   ├── low/    (485 dark training images)
│   └── high/   (485 normal-light ground truth images)
└── eval15/
    ├── low/    (15 dark test images)
    └── high/   (15 normal-light ground truth images)
```
*Direct download options:*
- [LOL Dataset on Kaggle](https://www.kaggle.com/datasets/soumikrakshit/lol-dataset)
- Extract the zip file and make sure the folder names match `our485` and `eval15`.

---

## 3. Project Execution Commands

### Step 1: Test Traditional Homomorphic Filtering
```bash
python -m src.homomorphic
```

### Step 2: Train Baseline (Pure CNN)
```bash
python -m src.train --mode pure_cnn --epochs 30 --batch_size 8 --lr 0.0005
```

### Step 3: Train Proposed Hybrid Method (Homomorphic Filter + CNN)
```bash
python -m src.train --mode hybrid --epochs 30 --batch_size 8 --lr 0.0005
```

### Step 4: Run Comparative Evaluation Table (PSNR, SSIM, MSE, LPIPS, NIQE, Time)
```bash
python -m src.evaluate
```

### Step 5: Generate Visual Comparison for PPT & Demo
```bash
python demo_visualizer.py lol_dataset/eval15/low/1.png
```

### Step 6: Launch Interactive Desktop GUI
```bash
python app_gui.py
```
