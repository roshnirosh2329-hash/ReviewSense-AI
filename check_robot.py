from PIL import Image, ImageDraw

# Open the transparent robot
robot = Image.open("assets/robot_transparent.png").convert("RGBA")

# Create a checkerboard background
width, height = robot.size
preview = Image.new("RGB", (width, height), "white")
draw = ImageDraw.Draw(preview)

square = 30

for y in range(0, height, square):
    for x in range(0, width, square):
        if (x // square + y // square) % 2 == 0:
            draw.rectangle(
                [x, y, x + square, y + square],
                fill="#cccccc"
            )

# Place robot over checkerboard
preview.paste(robot, (0, 0), robot)

# Save preview
preview.save("assets/robot_preview.png")

print("Preview created: assets/robot_preview.png")