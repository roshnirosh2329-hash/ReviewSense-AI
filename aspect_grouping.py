import re
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "data" / "processed" / "discovered_aspects.csv"
OUTPUT_FILE = BASE_DIR / "data" / "processed" / "grouped_aspects.csv"


# Initial aspect synonym dictionary.
# Unrecognised phrases are retained for review.
ASPECT_GROUPS = {
    "Battery": [
        "battery backup",
        "battery life",
        "battery duration",
        "battery timing",
        "battery performance",
        "battery capacity",
        "battery",
    ],
    "Camera": [
        "picture quality",
        "image quality",
        "photo quality",
        "camera quality",
        "camera performance",
        "camera",
    ],
    "Audio": [
        "sound quality",
        "audio quality",
        "sound clarity",
        "speaker quality",
        "speaker",
        "audio",
    ],
    "Display": [
        "screen quality",
        "screen brightness",
        "display quality",
        "display",
        "screen",
    ],
    "Charging": [
        "charging speed",
        "fast charging",
        "charging time",
        "charging performance",
        "charging",
    ],
    "Build Quality": [
        "build quality",
        "material quality",
        "build",
        "durability",
    ],
    "Delivery": [
        "delivery time",
        "shipping speed",
        "shipping time",
        "delivery",
        "shipping",
    ],
    "Price": [
        "value for money",
        "price range",
        "product price",
        "pricing",
        "price",
        "cost",
    ],
    "Design": [
        "appearance",
        "look and feel",
        "product design",
        "design",
    ],
    "Performance": [
        "processing speed",
        "speed performance",
        "overall performance",
        "performance",
    ],
    "Packaging": [
        "product packaging",
        "package quality",
        "packaging",
    ],
    "Customer Service": [
        "customer support",
        "customer service",
        "after sales service",
        "support service",
    ],
    "Noise": [
        "noise level",
        "operating noise",
        "fan noise",
        "noise",
    ],
}


def normalize(text):
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def find_aspect_group(phrase):
    phrase = normalize(phrase)

    # Prefer the longest matching expression.
    matches = []

    for group, aliases in ASPECT_GROUPS.items():
        for alias in aliases:
            alias = normalize(alias)

            if re.search(
                r"\b" + re.escape(alias) + r"\b",
                phrase
            ):
                matches.append((len(alias), group))

    if matches:
        matches.sort(reverse=True)
        return matches[0][1]

    return "Unclassified"


def group_aspects():
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    required_columns = {
        "discovered_aspect",
        "mention_count",
    }

    missing = required_columns - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    df["discovered_aspect"] = (
        df["discovered_aspect"].fillna("").astype(str)
    )

    df["mention_count"] = pd.to_numeric(
        df["mention_count"],
        errors="coerce"
    ).fillna(0)

    df = df[df["discovered_aspect"].str.strip() != ""].copy()

    df["grouped_aspect"] = df["discovered_aspect"].apply(
        find_aspect_group
    )

    # Preserve category information if it exists.
    group_columns = ["grouped_aspect"]

    if "product_category" in df.columns:
        group_columns.insert(0, "product_category")

    summary = (
        df.groupby(group_columns, dropna=False)
        .agg(
            total_mentions=("mention_count", "sum"),
            expression_count=("discovered_aspect", "nunique"),
            example_expressions=(
                "discovered_aspect",
                lambda values: " | ".join(
                    sorted(set(values))[:10]
                )
            )
        )
        .reset_index()
        .sort_values("total_mentions", ascending=False)
    )

    # Save both individual mappings and grouped summaries.
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(OUTPUT_FILE, index=False)

    summary_file = (
        BASE_DIR / "data" / "processed"
        / "aspect_group_summary.csv"
    )

    summary.to_csv(summary_file, index=False)

    print("\nADAPTIVE ASPECT GROUPING COMPLETED")
    print("---------------------------------")
    print(f"Input candidate records: {len(df)}")
    print(
        "Recognised records:",
        int((df["grouped_aspect"] != "Unclassified").sum())
    )
    print(
        "Unclassified records:",
        int((df["grouped_aspect"] == "Unclassified").sum())
    )

    print("\nGrouped aspect summary:")
    print(summary.head(25).to_string(index=False))

    print(f"\nDetailed output: {OUTPUT_FILE}")
    print(f"Summary output: {summary_file}")

    return df, summary


if __name__ == "__main__":
    group_aspects()