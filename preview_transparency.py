from PIL import Image, ImageDraw

robot = Image.open("assets/robot_clean.png").convert("RGBA")

# Create a checkerboard background
background = Image.new("RGB", robot.size, "white")
draw = ImageDraw.Draw(background)

tile = 30
for y in range(0, robot.height, tile):
    for x in range(0, robot.width, tile):
        if (x // tile + y // tile) % 2 == 0:
            draw.rectangle(
                (x, y, x + tile - 1, y + tile - 1),
                fill="#cccccc"
            )

# Place the transparent robot over the checkerboard
background.paste(robot, (0, 0), robot)

background.save("assets/robot_checkerboard_preview.png")

print("Preview saved successfully!")