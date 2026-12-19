import pandas as pd
from pathlib import Path

INPUT_FILE = Path("data/processed/sentiment_results.csv")
OUTPUT_DIR = Path("data/processed")

def process_category_analysis():
    if not INPUT_FILE.exists():
        print("Sentiment results not found. Run sentiment analysis first.")
        return

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "product_category",
        "aspect",
        "aspect_sentiment"
    ]

    for column in required_columns:
        if column not in df.columns:
            print(f"Required column missing: {column}")
            return

    df = df.dropna(subset=required_columns)

    # Overall sentiment distribution by category
    category_summary = (
        df.groupby(["product_category", "aspect_sentiment"])
        .size()
        .reset_index(name="review_count")
    )

    category_summary["percentage"] = (
        category_summary["review_count"]
        / category_summary.groupby("product_category")["review_count"].transform("sum")
        * 100
    ).round(2)

    # Aspect-wise sentiment comparison across categories
    aspect_summary = (
        df.groupby([
            "product_category",
            "aspect",
            "aspect_sentiment"
        ])
        .size()
        .reset_index(name="review_count")
    )

    # Save both analysis results
    category_summary.to_csv(
        OUTPUT_DIR / "category_sentiment_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    aspect_summary.to_csv(
        OUTPUT_DIR / "category_aspect_summary.csv",
        index=False,
        encoding="utf-8-sig"
    )

    print("\nCross-category analysis completed!")

    print("\nSentiment distribution by category:")
    print(category_summary.to_string(index=False))

    print("\nAspect-wise comparison:")
    print(aspect_summary.to_string(index=False))

    print("\nFiles saved:")
    print("1. data/processed/category_sentiment_summary.csv")
    print("2. data/processed/category_aspect_summary.csv")


if __name__ == "__main__":
    process_category_analysis()