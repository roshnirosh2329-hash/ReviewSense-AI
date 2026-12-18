import re
import pandas as pd
from pathlib import Path


INPUT_FILE = Path("data/processed/cleaned_reviews.csv")
OUTPUT_FILE = Path("data/processed/aspect_reviews.csv")


# Different expressions grouped under common product aspects
ASPECT_KEYWORDS = {
    "Price": [
        "price", "cost", "expensive", "affordable",
        "cheap", "value for money", "overpriced"
    ],

    "Quality": [
        "quality", "durability", "durable",
        "build quality", "material", "reliable"
    ],

    "Battery": [
        "battery", "battery life", "charging",
        "charge", "battery backup"
    ],

    "Design": [
        "design", "appearance", "looks",
        "beautiful", "style", "colour", "color"
    ],

    "Performance": [
        "performance", "speed", "slow",
        "fast", "processor", "lag"
    ],

    "Delivery": [
        "delivery", "shipping", "arrived",
        "late delivery", "delivered"
    ],

    "Packaging": [
        "packaging", "package", "box",
        "wrapping", "packed"
    ],

    "Customer Service": [
        "customer service", "customer support",
        "support", "service", "assistance"
    ]
}


def contains_keyword(text, keyword):
    """Find a whole word or phrase in review text."""

    pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"

    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def extract_aspects(review_text):
    """Identify product aspects in a customer review."""

    if not isinstance(review_text, str):
        return []

    found_aspects = []

    for aspect, keywords in ASPECT_KEYWORDS.items():

        for keyword in keywords:

            if contains_keyword(review_text, keyword):
                found_aspects.append(aspect)
                break

    return found_aspects


def process_aspects():

    if not INPUT_FILE.exists():
        print("Cleaned dataset not found.")
        print("Run the preprocessing module first.")
        return

    df = pd.read_csv(INPUT_FILE)

    if "review_text" not in df.columns:
        print("The review_text column is missing.")
        return

    print("Identifying product aspects...")

    df["identified_aspects"] = df["review_text"].apply(
        extract_aspects
    )

    # Convert aspect lists into separate review-aspect rows
    result = df.explode("identified_aspects")

    # Remove reviews where no aspect was identified
    result = result.dropna(subset=["identified_aspects"])

    result = result.rename(
        columns={"identified_aspects": "aspect"}
    )

    result.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\n================================")
    print("ASPECT EXTRACTION COMPLETED")
    print("================================")

    print("Total reviews:", len(df))
    print("Review-aspect records:", len(result))

    print("\nAspect frequency:")
    print(result["aspect"].value_counts())

    print("\nSaved file:", OUTPUT_FILE)


if __name__ == "__main__":
    process_aspects()