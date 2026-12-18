import json
from pathlib import Path
from itertools import islice
from datetime import datetime, timezone

import pandas as pd
from datasets import load_dataset

# Project folders
BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw" / "amazon_reviews23_samples"
PROCESSED_DIR = BASE_DIR / "data" / "processed"

RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

CATEGORIES = [
    "Amazon_Fashion",
    "Baby_Products",
    "Beauty_and_Personal_Care",
    "Grocery_and_Gourmet_Food",
    "Health_and_Household",
    "All_Beauty",
    "Toys_and_Games",
    "Books",
    "Clothing_Shoes_and_Jewelry",
    "Health_and_Personal_Care",
    "Software",
]

SAMPLE_SIZE = 500
all_reviews = []

for category in CATEGORIES:
    print(f"\nDownloading sample: {category}")

    try:
        dataset = load_dataset(
            "McAuley-Lab/Amazon-Reviews-2023",
            f"raw_review_{category}",
            split="full",
            streaming=True,
            trust_remote_code=True
        )

        # Shuffle a streaming buffer so we don't simply take
        # the first 500 records in the source file.
        dataset = dataset.shuffle(seed=42, buffer_size=10000)

        category_rows = []
        raw_path = RAW_DIR / f"{category}.jsonl"

        with open(raw_path, "w", encoding="utf-8") as raw_file:
            for review in islice(dataset, SAMPLE_SIZE):

                raw_file.write(
                    json.dumps(review, ensure_ascii=False) + "\n"
                )

                timestamp = review.get("timestamp")

                if timestamp:
                    review_date = datetime.fromtimestamp(
                        int(timestamp) / 1000,
                        tz=timezone.utc
                    ).strftime("%Y-%m-%d")
                else:
                    review_date = ""

                row = {
                    "product_category": category,
                    "product_id": (
                        review.get("parent_asin")
                        or review.get("asin")
                        or ""
                    ),
                    "title": review.get("title") or "",
                    "review_text": review.get("text") or "",
                    "rating": review.get("rating"),
                    "timestamp": timestamp,
                    "verified_purchase": review.get(
                        "verified_purchase"
                    ),
                    "review_date": review_date
                }

                # Skip records without review text
                if row["review_text"].strip():
                    category_rows.append(row)

        all_reviews.extend(category_rows)

        print(
            f"Saved {len(category_rows)} usable reviews "
            f"for {category}"
        )

    except Exception as error:
        print(f"Could not download {category}: {error}")

# Save new data separately; do not overwrite existing data
if all_reviews:
    output = PROCESSED_DIR / "amazon_reviews23_5500.csv"

    df = pd.DataFrame(all_reviews)
    df = df.drop_duplicates(
        subset=["product_category", "product_id", "review_text"]
    )
    df = df.dropna(subset=["review_text"])
    df = df[df["review_text"].str.strip() != ""]

    df.to_csv(output, index=False, encoding="utf-8-sig")

    print("\nDOWNLOAD COMPLETE")
    print("Saved file:", output)
    print("Usable reviews:", len(df))
    print("\nReviews per category:")
    print(df.groupby("product_category").size())

else:
    print("\nNo reviews were downloaded. Check the error messages.")