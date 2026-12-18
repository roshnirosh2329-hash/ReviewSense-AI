from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

INPUT_FILE = Path("assets/robot_transparent.png")
OUTPUT_FILE = Path("assets/robot_clean.png")

if not INPUT_FILE.exists():
    raise FileNotFoundError(f"Image not found: {INPUT_FILE}")

# Open the existing transparent robot image
image = Image.open(INPUT_FILE).convert("RGBA")
pixels = np.array(image)

# Find very dark, non-transparent pixels
rgb = pixels[:, :, :3]
alpha = pixels[:, :, 3]

dark_pixels = (
    (rgb.max(axis=2) < 75) &
    (alpha > 0)
).astype(np.uint8) * 255

# Find dark areas connected to the image edges
mask = Image.fromarray(dark_pixels)
draw = ImageDraw.Draw(mask)

width, height = image.size

for x in range(width):
    for y in (0, height - 1):
        if mask.getpixel((x, y)) == 255:
            draw.floodfill(mask, (x, y), 128)

for y in range(height):
    for x in (0, width - 1):
        if mask.getpixel((x, y)) == 255:
            draw.floodfill(mask, (x, y), 128)

# Make only those connected dark background pixels transparent
removed = np.array(mask) == 128
pixels[removed, 3] = 0

# Save the cleaned robot
Image.fromarray(pixels).save(OUTPUT_FILE)

print("Robot edge cleanup completed!")
print(f"Saved to: {OUTPUT_FILE}")