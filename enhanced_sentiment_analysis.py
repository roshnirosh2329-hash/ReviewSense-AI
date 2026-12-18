import re
from pathlib import Path

import pandas as pd
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


# ==========================================
# REVIEWSENSE AI - ENHANCED SENTIMENT
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

REVIEW_FILE = BASE_DIR / "data" / "processed" / "cleaned_reviews.csv"
GROUPED_FILE = BASE_DIR / "data" / "processed" / "grouped_aspects.csv"

OUTPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "enhanced_sentiment_results.csv"
)

analyzer = SentimentIntensityAnalyzer()


# ==========================================
# TEXT PROCESSING
# ==========================================

def split_sentences(text):
    if not isinstance(text, str):
        return []

    return [
        part.strip()
        for part in re.split(r"(?<=[.!?])\s+", text)
        if part.strip()
    ]


def split_clauses(sentence):
    clauses = re.split(
        r"\b(?:but|however|although|though|yet|whereas|while)\b",
        sentence,
        flags=re.IGNORECASE
    )

    return [
        clause.strip(" ,;:")
        for clause in clauses
        if clause.strip(" ,;:")
    ]


def normalize_text(text):
    return " ".join(
        re.sub(r"[^a-z0-9\s]", " ", str(text).lower()).split()
    )


def classify_sentiment(score):
    if score >= 0.05:
        return "Positive"

    if score <= -0.05:
        return "Negative"

    return "Neutral"


# ==========================================
# LOAD DISCOVERED ASPECT EXPRESSIONS
# ==========================================

def load_aspect_expressions():
    if not GROUPED_FILE.exists():
        raise FileNotFoundError(
            f"Grouped aspect file not found: {GROUPED_FILE}"
        )

    grouped = pd.read_csv(GROUPED_FILE)

    required = {"discovered_aspect", "grouped_aspect"}
    missing = required - set(grouped.columns)

    if missing:
        raise ValueError(
            f"Missing columns in grouped_aspects.csv: {missing}"
        )

    grouped = grouped.dropna(
        subset=["discovered_aspect", "grouped_aspect"]
    ).copy()

    grouped["discovered_aspect"] = (
        grouped["discovered_aspect"].astype(str).map(normalize_text)
    )

    grouped["grouped_aspect"] = (
        grouped["grouped_aspect"].astype(str).str.strip()
    )

    # Ignore candidates that have not been assigned to a recognised group.
    grouped = grouped[
        (grouped["discovered_aspect"] != "")
        & (grouped["grouped_aspect"] != "Unclassified")
    ]

    # Avoid duplicate expression-to-aspect mappings.
    grouped = grouped.drop_duplicates(
        subset=["discovered_aspect", "grouped_aspect"]
    )

    expressions = []

    for _, row in grouped.iterrows():
        phrase = row["discovered_aspect"]

        expressions.append({
            "expression": phrase,
            "aspect": row["grouped_aspect"],
            "pattern": re.compile(
                r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                flags=re.IGNORECASE
            )
        })

    if not expressions:
        raise ValueError(
            "No recognised grouped aspect expressions were found."
        )

    return expressions


# ==========================================
# REVIEW COLUMN DETECTION
# ==========================================

def find_review_column(df):
    for column in [
        "review_text", "ReviewText", "text", "Text", "review", "Review"
    ]:
        if column in df.columns:
            return column

    raise ValueError(
        f"Review text column not found. Available: {list(df.columns)}"
    )


def find_category_column(df):
    for column in [
        "product_category", "category", "Category", "Product Category"
    ]:
        if column in df.columns:
            return column

    return None


# ==========================================
# ENHANCED ASPECT SENTIMENT ANALYSIS
# ==========================================

def analyse_reviews():
    if not REVIEW_FILE.exists():
        raise FileNotFoundError(
            f"Cleaned review file not found: {REVIEW_FILE}"
        )

    reviews = pd.read_csv(REVIEW_FILE)

    review_column = find_review_column(reviews)
    category_column = find_category_column(reviews)

    reviews[review_column] = (
        reviews[review_column].fillna("").astype(str)
    )

    expressions = load_aspect_expressions()

    results = []

    print("Starting enhanced multi-aspect sentiment analysis...")

    for review_index, row in reviews.iterrows():

        review_text = row[review_column]

        if not review_text.strip():
            continue

        # Collect evidence separately for each grouped aspect.
        aspect_evidence = {}

        for sentence in split_sentences(review_text):

            for clause in split_clauses(sentence):

                for item in expressions:

                    if item["pattern"].search(clause):

                        aspect = item["aspect"]

                        if aspect not in aspect_evidence:
                            aspect_evidence[aspect] = []

                        score = analyzer.polarity_scores(
                            clause
                        )["compound"]

                        aspect_evidence[aspect].append({
                            "expression": item["expression"],
                            "evidence": clause,
                            "score": score
                        })

        # Produce one result for each aspect mentioned in this review.
        for aspect, evidence_items in aspect_evidence.items():

            scores = [
                item["score"] for item in evidence_items
            ]

            average_score = sum(scores) / len(scores)

            result = {
                "review_index": review_index,
                "grouped_aspect": aspect,
                "matched_expressions": " | ".join(
                    sorted({
                        item["expression"]
                        for item in evidence_items
                    })
                ),
                "aspect_evidence": " | ".join(
                    dict.fromkeys(
                        item["evidence"]
                        for item in evidence_items
                    )
                ),
                "sentiment_score": round(average_score, 4),
                "aspect_sentiment": classify_sentiment(
                    average_score
                ),
                "evidence_count": len(evidence_items)
            }

            if category_column:
                result["product_category"] = row[category_column]

            if "product_id" in reviews.columns:
                result["product_id"] = row["product_id"]
            elif "parent_asin" in reviews.columns:
                result["product_id"] = row["parent_asin"]

            results.append(result)

    if not results:
        raise ValueError(
            "No grouped aspects matched the review text. "
            "Check the discovered expressions and grouped aspect file."
        )

    result_df = pd.DataFrame(results)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    result_df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nENHANCED SENTIMENT ANALYSIS COMPLETED")
    print("-------------------------------------")
    print("Reviews analysed:", len(reviews))
    print("Aspect sentiment records:", len(result_df))
    print(
        "Unique reviews with detected aspects:",
        result_df["review_index"].nunique()
    )

    print("\nSentiment distribution:")
    print(
        result_df["aspect_sentiment"].value_counts()
    )

    print("\nTop aspect results:")
    print(
        result_df.head(15).to_string(index=False)
    )

    print("\nSaved output:", OUTPUT_FILE)

    return result_df


if __name__ == "__main__":
    analyse_reviews()