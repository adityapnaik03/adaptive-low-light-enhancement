import os
import glob

def find_images_and_fix():
    print("=" * 60)
    print("Finding all folders and image counts in 'lol_dataset':")
    print("=" * 60)

    for root, dirs, files in os.walk("lol_dataset"):
        pngs = [f for f in files if f.endswith(('.png', '.jpg', '.jpeg'))]
        if pngs:
            print(f"📁 {root} => contains {len(pngs)} images")

    # Let's search where our_485 or train images are
    all_pngs = glob.glob("lol_dataset/**/*.png", recursive=True) + glob.glob("lol_dataset/**/*.jpg", recursive=True)
    print(f"\nTotal images found anywhere inside lol_dataset: {len(all_pngs)}")

if __name__ == "__main__":
    find_images_and_fix()
