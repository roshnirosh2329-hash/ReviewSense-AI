import json
import re
from pathlib import Path

import pandas as pd


RAW_FOLDER = Path("data/raw")
PROCESSED_FOLDER = Path("data/processed")

PROCESSED_FOLDER.mkdir(parents=True, exist_ok=True)


def clean_text(text):
    """Clean customer review text."""

    if not isinstance(text, str):
        return ""

    # Remove HTML tags
    text = re.sub(r"<[^>]+>", " ", text)

    # Remove URLs
    text = re.sub(r"http\S+|www\S+", " ", text)

    # Remove extra spaces and line breaks
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def preprocess_reviews():
    """Load and clean all collected category reviews."""

    all_reviews = []

    files = list(RAW_FOLDER.glob("*.jsonl"))

    if not files:
        print("No JSONL files found in data/raw.")
        return

    for file_path in files:

        print(f"Processing {file_path.name}...")

        with file_path.open("r", encoding="utf-8") as file:

            for line in file:

                if not line.strip():
                    continue

                try:
                    review = json.loads(line)

                    review_text = clean_text(
                        review.get("text", "")
                    )

                    title = clean_text(
                        review.get("title", "")
                    )

                    # Skip reviews without review text
                    if not review_text:
                        continue

                    all_reviews.append({
                        "product_category":
                            review.get("product_category", ""),

                        "product_id":
                            review.get("parent_asin", ""),

                        "title": title,

                        "review_text": review_text,

                        "rating":
                            review.get("rating"),

                        "timestamp":
                            review.get("timestamp"),

                        "verified_purchase":
                            review.get("verified_purchase")
                    })

                except (json.JSONDecodeError, TypeError):
                    print("Skipping an invalid review record.")

    if not all_reviews:
        print("No valid reviews available.")
        return

    df = pd.DataFrame(all_reviews)

    # Remove duplicate reviews
    df = df.drop_duplicates(
        subset=["product_category", "product_id", "review_text"]
    )

    # Remove reviews with missing text
    df = df.dropna(subset=["review_text"])

    # Convert timestamp to readable date
    df["review_date"] = pd.to_datetime(
        df["timestamp"],
        unit="ms",
        errors="coerce",
        utc=True
    )

    # Save cleaned dataset
    output_file = PROCESSED_FOLDER / "cleaned_reviews.csv"

    df.to_csv(output_file, index=False, encoding="utf-8-sig")

    print("\n================================")
    print("PREPROCESSING COMPLETED")
    print("================================")

    print("Total cleaned reviews:", len(df))

    print("\nReviews by category:")
    print(df["product_category"].value_counts())

    print("\nSaved file:", output_file)


if __name__ == "__main__":
    preprocess_reviews()