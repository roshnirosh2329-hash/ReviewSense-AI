from pathlib import Path
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent

REVIEW_FILE = (
    BASE_DIR / "data" / "processed" / "cleaned_reviews.csv"
)

SENTIMENT_FILE = (
    BASE_DIR / "data" / "processed"
    / "enhanced_sentiment_results.csv"
)

OUTPUT_FILE = (
    BASE_DIR / "data" / "processed"
    / "intelligent_search_results.csv"
)


def load_reviews():

    if not REVIEW_FILE.exists():
        raise FileNotFoundError(
            f"Review file not found: {REVIEW_FILE}"
        )

    reviews = pd.read_csv(REVIEW_FILE)

    if "review_text" not in reviews.columns:
        raise ValueError(
            "cleaned_reviews.csv must contain review_text."
        )

    reviews["review_text"] = (
        reviews["review_text"].fillna("").astype(str)
    )

    # Create a stable row identifier for joining sentiment results.
    reviews = reviews.reset_index(drop=True)
    reviews["review_index"] = reviews.index

    # Add aspect and sentiment information when available.
    if SENTIMENT_FILE.exists():

        sentiment = pd.read_csv(SENTIMENT_FILE)

        required = {
            "review_index",
            "grouped_aspect",
            "aspect_sentiment"
        }

        if required.issubset(sentiment.columns):

            sentiment["review_index"] = pd.to_numeric(
                sentiment["review_index"],
                errors="coerce"
            )

            reviews = reviews.merge(
                sentiment,
                on="review_index",
                how="left"
            )

    return reviews


def search_reviews(
    query="",
    category="All",
    aspect="All",
    sentiment="All",
    max_results=100
):

    df = load_reviews()

    # Search the review text using all query words.
    if query and query.strip():

        terms = re.findall(
            r"[a-zA-Z0-9]+",
            query.lower()
        )

        if terms:

            text = df["review_text"].str.lower()

            mask = pd.Series(
                True,
                index=df.index
            )

            for term in terms:
                mask &= text.str.contains(
                    re.escape(term),
                    regex=True,
                    na=False
                )

            df = df[mask]

    # Category filter.
    if (
        category != "All"
        and "product_category" in df.columns
    ):
        df = df[
            df["product_category"].astype(str) == category
        ]

    # Aspect filter.
    if (
        aspect != "All"
        and "grouped_aspect" in df.columns
    ):
        df = df[
            df["grouped_aspect"].astype(str) == aspect
        ]

    # Sentiment filter.
    if (
        sentiment != "All"
        and "aspect_sentiment" in df.columns
    ):
        df = df[
            df["aspect_sentiment"].astype(str) == sentiment
        ]

    # Keep useful columns only.
    preferred_columns = [
        "product_category",
        "product_id",
        "grouped_aspect",
        "aspect_sentiment",
        "sentiment_score",
        "aspect_evidence",
        "review_text",
        "rating",
        "review_index"
    ]

    available_columns = [
        column for column in preferred_columns
        if column in df.columns
    ]

    results = df[available_columns].copy()

    results = results.head(max_results)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    results.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nINTELLIGENT REVIEW SEARCH")
    print("-------------------------")
    print("Search query:", query or "All reviews")
    print("Matching reviews:", len(results))

    print("\nSearch results:")

    if results.empty:
        print("No matching reviews found.")
    else:
        for _, row in results.head(10).iterrows():

            print("\n-------------------------")

            if "product_category" in row:
                print("Category:", row["product_category"])

            if "grouped_aspect" in row:
                print("Aspect:", row["grouped_aspect"])

            if "aspect_sentiment" in row:
                print("Sentiment:", row["aspect_sentiment"])

            print("Review:", row["review_text"][:500])

    print("\nSaved results:", OUTPUT_FILE)

    return results


if __name__ == "__main__":

    query = input(
        "Enter words to search in customer reviews: "
    ).strip()

    search_reviews(query=query)