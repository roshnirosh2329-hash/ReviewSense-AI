from pathlib import Path
from rembg import remove
from PIL import Image

# Project folders
BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"

# Original robot image
INPUT_FILE = ASSETS_DIR / "robot 6.jpeg"

# Transparent output image
OUTPUT_FILE = ASSETS_DIR / "robot_transparent.png"

print("Starting background removal...")

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Robot image not found: {INPUT_FILE}"
    )

with Image.open(INPUT_FILE) as image:
    transparent_image = remove(image)
    transparent_image.save(OUTPUT_FILE)

print("Background removed successfully!")
print(f"Saved image to: {OUTPUT_FILE}")