import json
import re
from pathlib import Path

import pandas as pd


RAW_FOLDER = Path("data/raw")
PROCESSED_FOLDER = Path("data/processed")

PROCESSED_FOLDER.mkdir(parents=True, exist_ok=True)

COMBINED_FILE = PROCESSED_FOLDER / "amazon_reviews23_combined.csv"
OUTPUT_FILE = PROCESSED_FOLDER / "cleaned_reviews.csv"


def clean_text(text):
    if not isinstance(text, str):
        return ""

    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"http\S+|www\S+", " ", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


def load_combined_csv():
    """Load the existing 11-category combined CSV."""

    if not COMBINED_FILE.exists():
        print("Combined CSV not found:", COMBINED_FILE)
        return pd.DataFrame()

    df = pd.read_csv(COMBINED_FILE)

    df = df.rename(columns={
        "parent_asin": "product_id",
        "text": "review_text"
    })

    for column in [
        "product_category", "product_id",
        "title", "review_text", "rating"
    ]:
        if column not in df.columns:
            df[column] = None

    print("CSV reviews loaded:", len(df))
    return df


def load_original_jsonl():
    """Load the four original JSONL files from data/raw."""

    records = []

    # Only top-level JSONL files are loaded.
    # This avoids reloading the extra sample datasets
    # already represented in the combined CSV.
    files = list(RAW_FOLDER.glob("*.jsonl"))

    for file_path in files:
        print("Loading:", file_path.name)

        with file_path.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue

                try:
                    review = json.loads(line)

                    records.append({
                        "product_category": review.get(
                            "product_category", file_path.stem
                        ),
                        "product_id": review.get("parent_asin", ""),
                        "title": review.get("title", ""),
                        "review_text": review.get("text", ""),
                        "rating": review.get("rating"),
                        "timestamp": review.get("timestamp"),
                        "verified_purchase": review.get(
                            "verified_purchase"
                        )
                    })

                except (json.JSONDecodeError, TypeError):
                    continue

    df = pd.DataFrame(records)
    print("Original JSONL reviews loaded:", len(df))

    return df


def preprocess_reviews():
    print("Loading all review datasets...")

    csv_reviews = load_combined_csv()
    jsonl_reviews = load_original_jsonl()

    if csv_reviews.empty and jsonl_reviews.empty:
        print("No review datasets were found.")
        return

    # Combine both sources
    df = pd.concat(
        [csv_reviews, jsonl_reviews],
        ignore_index=True,
        sort=False
    )

    # Clean text fields
    df["review_text"] = df["review_text"].apply(clean_text)
    df["title"] = df["title"].apply(clean_text)

    # Remove empty reviews
    df = df[df["review_text"] != ""].copy()

    # Normalize categories
    df["product_category"] = (
        df["product_category"]
        .fillna("Unknown")
        .astype(str)
        .str.strip()
    )

    # Normalize ratings
    df["rating"] = pd.to_numeric(
        df["rating"], errors="coerce"
    )

    # Remove duplicate reviews
    df = df.drop_duplicates(
        subset=[
            "product_category",
            "product_id",
            "review_text"
        ]
    )

    # Create readable review dates
    if "review_date" in df.columns:
        dates = pd.to_datetime(
            df["review_date"], errors="coerce", utc=True
        )
    else:
        dates = pd.Series(
            pd.NaT, index=df.index, dtype="datetime64[ns, UTC]"
        )

    if "timestamp" in df.columns:
        numeric_time = pd.to_numeric(
            df["timestamp"], errors="coerce"
        )

        millisecond_dates = pd.to_datetime(
            numeric_time,
            unit="ms",
            errors="coerce",
            utc=True
        )

        other_dates = pd.to_datetime(
            df["timestamp"],
            errors="coerce",
            utc=True
        )

        timestamp_dates = millisecond_dates.where(
            numeric_time.notna(), other_dates
        )

        dates = dates.fillna(timestamp_dates)

    df["review_date"] = dates

    # Save the final dataset
    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n================================")
    print("COMBINED PREPROCESSING COMPLETED")
    print("================================")
    print("Total cleaned reviews:", len(df))
    print("Total categories:", df["product_category"].nunique())
    print("\nReviews by category:")
    print(df["product_category"].value_counts())
    print("\nSaved:", OUTPUT_FILE)


if __name__ == "__main__":
    preprocess_reviews()