from pathlib import Path
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent

SUMMARY_FILE = (
    BASE_DIR / "data" / "processed"
    / "aspect_evidence_summary.csv"
)

EVIDENCE_FILE = (
    BASE_DIR / "data" / "processed"
    / "evidence_examples.csv"
)

OUTPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "design_recommendations.csv"
)


# Initial recommendation guidance.
# These are suggestions to investigate, not proven engineering fixes.
RECOMMENDATION_GUIDANCE = {
    "Battery": (
        "Investigate battery capacity, power consumption, "
        "and battery-life performance."
    ),
    "Camera": (
        "Investigate image quality, focusing performance, "
        "and low-light photography."
    ),
    "Display": (
        "Investigate screen brightness, clarity, "
        "and display responsiveness."
    ),
    "Audio": (
        "Investigate speaker clarity, volume, "
        "and sound distortion."
    ),
    "Charging": (
        "Investigate charging speed, charging reliability, "
        "and charging performance."
    ),
    "Build Quality": (
        "Investigate material strength, durability, "
        "and product construction."
    ),
    "Performance": (
        "Investigate processing speed, responsiveness, "
        "and performance stability."
    ),
    "Delivery": (
        "Investigate shipping reliability, delivery delays, "
        "and fulfilment processes."
    ),
    "Packaging": (
        "Investigate packaging protection, material quality, "
        "and handling damage."
    ),
    "Price": (
        "Review product pricing, perceived value, "
        "and customer expectations."
    ),
    "Design": (
        "Investigate usability, appearance, ergonomics, "
        "and product design."
    ),
    "Noise": (
        "Investigate operating noise and sound reduction."
    ),
    "Customer Service": (
        "Investigate response time, support quality, "
        "and customer assistance."
    )
}


def generate_recommendations():

    if not SUMMARY_FILE.exists():
        raise FileNotFoundError(
            f"Summary file not found: {SUMMARY_FILE}"
        )

    if not EVIDENCE_FILE.exists():
        raise FileNotFoundError(
            f"Evidence file not found: {EVIDENCE_FILE}"
        )

    summary = pd.read_csv(SUMMARY_FILE)
    evidence = pd.read_csv(EVIDENCE_FILE)

    required_columns = {
        "grouped_aspect",
        "total_mentions",
        "negative_count",
        "negative_percentage"
    }

    missing = required_columns - set(summary.columns)

    if missing:
        raise ValueError(
            f"Missing summary columns: {missing}"
        )

    if "grouped_aspect" not in evidence.columns:
        raise ValueError(
            "Evidence file is missing grouped_aspect."
        )

    if "aspect_evidence" not in evidence.columns:
        raise ValueError(
            "Evidence file is missing aspect_evidence."
        )

    if "aspect_sentiment" not in evidence.columns:
        raise ValueError(
            "Evidence file is missing aspect_sentiment."
        )

    summary["total_mentions"] = pd.to_numeric(
        summary["total_mentions"], errors="coerce"
    ).fillna(0)

    summary["negative_count"] = pd.to_numeric(
        summary["negative_count"], errors="coerce"
    ).fillna(0)

    summary["negative_percentage"] = pd.to_numeric(
        summary["negative_percentage"], errors="coerce"
    ).fillna(0)

    # Calculate a transparent opportunity score:
    # 70% negative feedback share + 30% relative complaint volume.
    max_mentions = max(summary["total_mentions"].max(), 1)

    summary["mention_strength"] = (
        summary["total_mentions"] / max_mentions
    ) * 100

    summary["priority_score"] = (
        0.70 * summary["negative_percentage"]
        + 0.30 * summary["mention_strength"]
    ).round(2)

    # Keep aspects with actual negative feedback.
    opportunities = summary[
        summary["negative_count"] > 0
    ].copy()

    opportunities = opportunities.sort_values(
        "priority_score",
        ascending=False
    )

    recommendations = []

    for _, row in opportunities.iterrows():

        aspect = str(row["grouped_aspect"])

        # Find negative review evidence for this aspect.
        matching = evidence[
            (evidence["grouped_aspect"] == aspect)
            & (evidence["aspect_sentiment"] == "Negative")
        ]

        # Respect product category when summary is category-specific.
        if "product_category" in summary.columns:
            category = row["product_category"]

            if "product_category" in evidence.columns:
                matching = matching[
                    matching["product_category"] == category
                ]

        examples = (
            matching["aspect_evidence"]
            .dropna()
            .astype(str)
            .drop_duplicates()
            .head(3)
            .tolist()
        )

        guidance = RECOMMENDATION_GUIDANCE.get(
            aspect,
            (
                f"Investigate customer complaints relating to "
                f"{aspect} and identify suitable product improvements."
            )
        )

        if row["priority_score"] >= 70:
            priority = "High"
        elif row["priority_score"] >= 40:
            priority = "Medium"
        else:
            priority = "Low"

        recommendation = {
            "grouped_aspect": aspect,
            "priority": priority,
            "priority_score": row["priority_score"],
            "total_mentions": int(row["total_mentions"]),
            "negative_count": int(row["negative_count"]),
            "negative_percentage": row["negative_percentage"],
            "improvement_suggestion": guidance,
            "supporting_review_examples": " | ".join(examples)
        }

        if "product_category" in summary.columns:
            recommendation["product_category"] = row[
                "product_category"
            ]

        recommendations.append(recommendation)

    result = pd.DataFrame(recommendations)

    if result.empty:
        print("No aspects with negative feedback were found.")
        return result

    # Save recommendations.
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nPRODUCT DESIGN RECOMMENDATIONS GENERATED")
    print("----------------------------------------")
    print("Total improvement opportunities:", len(result))

    print("\nPrioritised recommendations:")

    print(
        result[
            [
                "grouped_aspect",
                "priority",
                "priority_score",
                "negative_percentage",
                "improvement_suggestion"
            ]
        ].to_string(index=False)
    )

    print("\nSaved output:")
    print(OUTPUT_FILE)

    return result


if __name__ == "__main__":
    generate_recommendations()