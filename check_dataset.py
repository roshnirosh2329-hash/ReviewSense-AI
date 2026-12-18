import json
from pathlib import Path

folder = Path("data/raw")

files = [
    "Electronics.jsonl",
    "Appliances.jsonl",
    "Cell_Phones_and_Accessories.jsonl",
    "Home_and_Kitchen.jsonl"
]

print("\nREVIEWSENSE AI - DATASET CHECK")
print("=" * 40)

for filename in files:
    path = folder / filename

    if not path.exists():
        print(f"\n{filename}: FILE NOT FOUND")
        continue

    count = 0
    first_review = None

    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                review = json.loads(line)
                count += 1

                if first_review is None:
                    first_review = review

    print(f"\nCategory: {filename}")
    print(f"Reviews collected: {count}")

    if first_review:
        print("Available fields:", list(first_review.keys()))
        print("Sample review:", first_review.get("text", "No text field"))

print("\nDataset verification finished.")