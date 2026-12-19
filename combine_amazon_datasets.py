import json
from pathlib import Path

import pandas as pd

# Input and output folders
RAW_DIR = Path("data/raw/amazon_reviews23_samples")
OUTPUT_DIR = Path("data/processed")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

all_reviews = []

# Read all 11 JSONL category files
for file_path in sorted(RAW_DIR.glob("*.jsonl")):
    category = file_path.stem

    print(f"Reading: {category}")

    with file_path.open("r", encoding="utf-8") as file:
        for line in file:
            if not line.strip():
                continue

            try:
                review = json.loads(line)

                timestamp = review.get("timestamp")

                all_reviews.append({
                    "product_category": category,
                    "product_id": (
                        review.get("asin")
                        or review.get("parent_asin")
                        or ""
                    ),
                    "title": review.get("title", ""),
                    "review_text": review.get("text", ""),
                    "rating": review.get("rating"),
                    "timestamp": timestamp,
                    "verified_purchase": review.get(
                        "verified_purchase"
                    ),
                })

            except json.JSONDecodeError:
                print(f"Skipping invalid line in {file_path.name}")

# Create combined DataFrame
df = pd.DataFrame(all_reviews)

# Clean review text
df["review_text"] = df["review_text"].fillna("").astype(str).str.strip()
df["title"] = df["title"].fillna("").astype(str).str.strip()

# Remove empty reviews
df = df[df["review_text"] != ""].copy()

# Convert timestamps into dates
numeric_time = pd.to_numeric(df["timestamp"], errors="coerce")

df["review_date"] = pd.to_datetime(
    numeric_time,
    unit="ms",
    errors="coerce",
    utc=True
)

# Handle timestamps stored in seconds
seconds_mask = numeric_time.notna() & (numeric_time < 100000000000)

df.loc[seconds_mask, "review_date"] = pd.to_datetime(
    numeric_time[seconds_mask],
    unit="s",
    errors="coerce",
    utc=True
)

# Save combined dataset separately
output_file = OUTPUT_DIR / "amazon_reviews23_combined.csv"
df.to_csv(output_file, index=False, encoding="utf-8-sig")

print("\nCOMBINING COMPLETE")
print("Saved:", output_file)
print("Total usable reviews:", len(df))
print("\nReviews per category:")
print(df.groupby("product_category").size())
print("\nColumns:")
print(df.columns.tolist())