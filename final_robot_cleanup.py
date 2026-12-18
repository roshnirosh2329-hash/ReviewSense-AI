from pathlib import Path
from PIL import Image
from rembg import remove, new_session

input_file = Path("assets/robot_transparent.png")
output_file = Path("assets/robot_final.png")

if not input_file.exists():
    raise FileNotFoundError(f"Cannot find: {input_file}")

print("Loading background removal model...")

session = new_session("u2net")

with Image.open(input_file) as image:
    result = remove(
        image.convert("RGBA"),
        session=session,
        alpha_matting=True,
        alpha_matting_foreground_threshold=240,
        alpha_matting_background_threshold=10,
        alpha_matting_erode_size=10
    )

    result.save(output_file)

print("Finished!")
print(f"New image saved at: {output_file}")