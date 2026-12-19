from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "enhanced_sentiment_results.csv"
)

SUMMARY_FILE = (
    BASE_DIR / "data" / "processed"
    / "aspect_evidence_summary.csv"
)

EXAMPLES_FILE = (
    BASE_DIR / "data" / "processed"
    / "evidence_examples.csv"
)


def generate_evidence_intelligence():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Enhanced sentiment results not found: {INPUT_FILE}"
        )

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "grouped_aspect",
        "aspect_sentiment",
        "aspect_evidence",
        "sentiment_score"
    ]

    missing = [
        column for column in required_columns
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    df["aspect_evidence"] = (
        df["aspect_evidence"].fillna("").astype(str)
    )

    df["aspect_sentiment"] = (
        df["aspect_sentiment"].fillna("Unknown").astype(str)
    )

    df["sentiment_score"] = pd.to_numeric(
        df["sentiment_score"], errors="coerce"
    )

    # Retain records with actual supporting evidence.
    evidence_df = df[
        df["aspect_evidence"].str.strip() != ""
    ].copy()

    if evidence_df.empty:
        raise ValueError("No supporting review evidence found.")

    group_columns = ["grouped_aspect"]

    if "product_category" in evidence_df.columns:
        group_columns.insert(0, "product_category")

    # Calculate sentiment counts for each aspect.
    summary = (
        evidence_df.groupby(group_columns, dropna=False)
        .agg(
            total_mentions=("aspect_sentiment", "size"),
            positive_count=(
                "aspect_sentiment",
                lambda x: (x == "Positive").sum()
            ),
            negative_count=(
                "aspect_sentiment",
                lambda x: (x == "Negative").sum()
            ),
            neutral_count=(
                "aspect_sentiment",
                lambda x: (x == "Neutral").sum()
            ),
            average_sentiment=("sentiment_score", "mean")
        )
        .reset_index()
    )

    summary["negative_percentage"] = (
        summary["negative_count"]
        / summary["total_mentions"] * 100
    ).round(2)

    summary["positive_percentage"] = (
        summary["positive_count"]
        / summary["total_mentions"] * 100
    ).round(2)

    summary["average_sentiment"] = (
        summary["average_sentiment"].round(4)
    )

    # Identify aspects with the greatest negative feedback share.
    summary = summary.sort_values(
        ["negative_percentage", "total_mentions"],
        ascending=[False, False]
    )

    # Keep actual review evidence for inspection.
    example_columns = group_columns + [
        "aspect_evidence",
        "aspect_sentiment",
        "sentiment_score"
    ]

    for optional in [
        "product_id",
        "matched_expressions",
        "evidence_count",
        "review_index"
    ]:
        if optional in evidence_df.columns:
            example_columns.append(optional)

    examples = evidence_df[example_columns].copy()

    # Remove duplicate evidence examples.
    examples = examples.drop_duplicates(
        subset=group_columns + [
            "aspect_evidence",
            "aspect_sentiment"
        ]
    )

    # Save reports.
    SUMMARY_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    summary.to_csv(
        SUMMARY_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    examples.to_csv(
        EXAMPLES_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nEVIDENCE INTELLIGENCE COMPLETED")
    print("--------------------------------")
    print("Evidence records:", len(evidence_df))
    print("Aspect summary rows:", len(summary))
    print("Evidence examples:", len(examples))

    print("\nTop aspects needing attention:")
    print(summary.head(15).to_string(index=False))

    print("\nSaved files:")
    print(SUMMARY_FILE)
    print(EXAMPLES_FILE)

    return summary, examples


if __name__ == "__main__":
    generate_evidence_intelligence()