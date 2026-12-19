import re
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import CountVectorizer


# Project paths
BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "data" / "processed" / "cleaned_reviews.csv"
OUTPUT_FILE = BASE_DIR / "data" / "processed" / "discovered_aspects.csv"


# Existing baseline aspects.
# These are excluded as exact candidates so we can focus on
# discovering additional expressions.
EXISTING_ASPECTS = {
    "price",
    "quality",
    "battery",
    "design",
    "performance",
    "delivery",
    "packaging",
    "customer service",
}
NON_ASPECT_TERMS = {
    "perfect",
    "recommend",
    "recommendation",
    "works",
    "months",
    "better",
    "really",
    "reviews",
    "review",
    "amazon",
    "purchased",
    "ordered",
    "email",
    "update",
    "place",
    "install",
}


def find_text_column(df):
    possible_columns = [
        "review_text",
        "ReviewText",
        "text",
        "Text",
        "review",
        "Review",
    ]

    for column in possible_columns:
        if column in df.columns:
            return column

    raise ValueError(
        "Review text column not found. "
        f"Available columns: {list(df.columns)}"
    )


def find_category_column(df):
    possible_columns = [
        "product_category",
        "category",
        "Category",
        "Product Category",
    ]

    for column in possible_columns:
        if column in df.columns:
            return column

    return None


def clean_phrase(phrase):
    phrase = re.sub(r"[^a-zA-Z\s]", " ", phrase.lower())
    return " ".join(phrase.split())


def discover_aspects(input_file=INPUT_FILE, output_file=OUTPUT_FILE):
    if not input_file.exists():
        raise FileNotFoundError(
            f"Cleaned dataset not found: {input_file}"
        )

    df = pd.read_csv(input_file)

    text_column = find_text_column(df)
    category_column = find_category_column(df)

    df[text_column] = df[text_column].fillna("").astype(str)

    # Keep useful reviews only
    df = df[df[text_column].str.strip() != ""].copy()

    if df.empty:
        raise ValueError("No usable review text was found.")

    # Prepare text for statistical phrase extraction
    vectorizer = CountVectorizer(
        ngram_range=(1, 3),
        min_df=2,
        max_df=0.90,
        stop_words="english",
        token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b",
        max_features=10000,
    )

    matrix = vectorizer.fit_transform(df[text_column])
    phrases = vectorizer.get_feature_names_out()
    frequencies = matrix.sum(axis=0).A1

    results = []

    for phrase, frequency in zip(phrases, frequencies):
        phrase = clean_phrase(phrase)

        if not phrase:
            continue

        if phrase in NON_ASPECT_TERMS:
            continue
        

        # Remove exact matches of the existing baseline aspect names
        if phrase in EXISTING_ASPECTS:
            continue

        # Ignore single-word phrases that are too generic
        if len(phrase.split()) == 1 and len(phrase) < 5:
            continue

        results.append({
            "discovered_aspect": phrase,
            "mention_count": int(frequency),
        })

    if not results:
        raise ValueError(
            "No candidate aspects were discovered. "
            "Try a larger dataset or review the extraction settings."
        )

    result_df = pd.DataFrame(results)

    # Sort by frequency
    result_df = result_df.sort_values(
        "mention_count",
        ascending=False
    ).reset_index(drop=True)

    # Add category-specific candidate discovery summaries
    if category_column:
        category_results = []

        for category, group in df.groupby(category_column):
            category_vectorizer = CountVectorizer(
                ngram_range=(1, 3),
                min_df=2,
                max_df=0.90,
                stop_words="english",
                token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z]+\b",
                max_features=5000,
            )

            try:
                category_matrix = category_vectorizer.fit_transform(
                    group[text_column]
                )
            except ValueError:
                continue

            category_phrases = (
                category_vectorizer.get_feature_names_out()
            )
            category_frequencies = category_matrix.sum(axis=0).A1

            for phrase, frequency in zip(
                category_phrases,
                category_frequencies
            ):
                phrase = clean_phrase(phrase)

                if not phrase or phrase in EXISTING_ASPECTS:
                    continue

                if phrase in NON_ASPECT_TERMS:
                    continue

                if len(phrase.split()) == 1 and len(phrase) < 5:
                    continue

                category_results.append({
                    "product_category": category,
                    "discovered_aspect": phrase,
                    "mention_count": int(frequency),
                })

        if category_results:
            result_df = pd.DataFrame(category_results)
            result_df = result_df.sort_values(
                ["product_category", "mention_count"],
                ascending=[True, False]
            ).reset_index(drop=True)

    output_file.parent.mkdir(parents=True, exist_ok=True)
    result_df.to_csv(output_file, index=False)

    print("\nAUTOMATIC ASPECT DISCOVERY COMPLETED")
    print("------------------------------------")
    print(f"Reviews analysed: {len(df)}")
    print(f"Candidate aspect records: {len(result_df)}")
    print(f"Output saved to: {output_file}")

    print("\nTop discovered candidates:")
    print(result_df.head(20).to_string(index=False))

    return result_df


if __name__ == "__main__":
    discover_aspects()