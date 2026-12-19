"""
ReviewSense AI + AIRA
Optimized Product Review Assistant

Features:
- Fast rule-based intent detection
- Customer review analysis
- Sentiment and aspect summaries
- Rating summaries
- Product shopping integration
- Optional web search
- Language-aware responses
- Cached dataset loading

The module avoids slow Ollama calls for routine questions.
"""

import os
import re
from pathlib import Path
from functools import lru_cache

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed"

CLEANED_REVIEWS_PATH = DATA_DIR / "cleaned_reviews.csv"
ASPECT_REVIEWS_PATH = DATA_DIR / "aspect_reviews.csv"
ENHANCED_SENTIMENT_PATH = DATA_DIR / "enhanced_sentiment_results.csv"
CATEGORY_SENTIMENT_PATH = DATA_DIR / "category_sentiment_summary.csv"
CATEGORY_ASPECT_PATH = DATA_DIR / "category_aspect_summary.csv"

SUPPORTED_LANGUAGES = {
    "english": "English",
    "kannada": "Kannada",
    "hindi": "Hindi",
    "telugu": "Telugu",
    "tamil": "Tamil",
    "malayalam": "Malayalam",
    "bengali": "Bengali",
    "korean": "Korean",
}


# ---------------------------------------------------------
# DATA LOADING
# ---------------------------------------------------------

@lru_cache(maxsize=8)
def _load_csv_cached(path_string, modified_time):
    path = Path(path_string)

    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def load_csv(path):
    """Load a CSV file using a modification-time cache."""

    path = Path(path)

    if not path.exists():
        return pd.DataFrame()

    try:
        return _load_csv_cached(
            str(path),
            path.stat().st_mtime
        ).copy()
    except Exception:
        return pd.DataFrame()


def load_review_data():
    """Load all available ReviewSense datasets."""

    return {
        "reviews": load_csv(CLEANED_REVIEWS_PATH),
        "aspects": load_csv(ASPECT_REVIEWS_PATH),
        "enhanced": load_csv(ENHANCED_SENTIMENT_PATH),
        "category_sentiment": load_csv(CATEGORY_SENTIMENT_PATH),
        "category_aspects": load_csv(CATEGORY_ASPECT_PATH),
    }


# ---------------------------------------------------------
# TEXT AND INTENT DETECTION
# ---------------------------------------------------------

def _clean(value):
    if value is None:
        return ""
    return str(value).strip()


def detect_question_type(question):
    """
    Fast rule-based intent classification.
    Returns a stable intent string.
    """

    q = _clean(question).lower()

    if not q:
        return "general"

    shopping_patterns = [
        r"\bfind\b.*\b(product|phone|laptop|watch|camera)\b",
        r"\b(search|show|buy|purchase|shop)\b",
        r"\bprice of\b",
        r"\bproducts under\b",
        r"\blaptops under\b",
        r"\bphones under\b",
        r"\bcompare\b.*\b(with|and|vs|versus)\b",
        r"\bwhich one\b",
        r"\bproduct recommendation\b",
    ]

    if any(re.search(pattern, q) for pattern in shopping_patterns):
        return "product"

    if re.search(
        r"\b(compare|comparison|versus|vs|difference between)\b",
        q
    ):
        return "comparison"

    if re.search(
        r"\b(aspect|battery|camera|display|screen|performance|"
        r"delivery|quality|service|design|price|features)\b",
        q
    ):
        return "aspect"

    if re.search(
        r"\b(positive|negative|neutral|sentiment|"
        r"complaint|complaints|feedback|customer opinion)\b",
        q
    ):
        return "sentiment"

    if re.search(
        r"\b(rating|ratings|stars|average score|"
        r"highest rated|lowest rated)\b",
        q
    ):
        return "rating"

    if re.search(
        r"\b(review|reviews|customer|customers|"
        r"feedback|product experience)\b",
        q
    ):
        return "review"

    return "general"


# ---------------------------------------------------------
# REVIEW FILTERING
# ---------------------------------------------------------

def filter_reviews(
    reviews,
    category=None,
    product_id=None,
    rating=None,
    keyword=None
):
    """Filter the review dataset using available columns."""

    if reviews is None or reviews.empty:
        return pd.DataFrame()

    df = reviews.copy()

    if category and "product_category" in df.columns:
        df = df[
            df["product_category"].astype(str).str.contains(
                str(category),
                case=False,
                na=False
            )
        ]

    if product_id and "product_id" in df.columns:
        df = df[
            df["product_id"].astype(str) == str(product_id)
        ]

    if rating is not None and "rating" in df.columns:
        df = df[pd.to_numeric(
            df["rating"], errors="coerce"
        ) == float(rating)]

    if keyword:
        searchable = [
            col for col in ["title", "review_text"]
            if col in df.columns
        ]

        if searchable:
            mask = pd.Series(False, index=df.index)

            for col in searchable:
                mask |= df[col].astype(str).str.contains(
                    str(keyword),
                    case=False,
                    na=False
                )

            df = df[mask]

    return df


def search_reviews(question, reviews=None, limit=10):
    """Find reviews relevant to a user's question."""

    if reviews is None:
        reviews = load_csv(CLEANED_REVIEWS_PATH)

    if reviews.empty:
        return pd.DataFrame()

    words = [
        word.lower()
        for word in re.findall(r"[a-zA-Z]{3,}", question)
        if word.lower() not in {
            "what", "which", "where", "when", "does",
            "this", "that", "with", "from", "about",
            "show", "give", "tell", "reviews", "review"
        }
    ]

    if not words:
        return reviews.head(limit)

    text_columns = [
        col for col in ["title", "review_text", "product_category"]
        if col in reviews.columns
    ]

    if not text_columns:
        return reviews.head(limit)

    combined = (
        reviews[text_columns]
        .fillna("")
        .astype(str)
        .agg(" ".join, axis=1)
        .str.lower()
    )

    scores = pd.Series(0, index=reviews.index)

    for word in words:
        scores += combined.str.count(re.escape(word))

    matched = reviews.loc[scores[scores > 0].index].copy()
    matched["_relevance_score"] = scores[scores > 0]

    return matched.sort_values(
        "_relevance_score",
        ascending=False
    ).head(limit)


# ---------------------------------------------------------
# SENTIMENT ANALYSIS
# ---------------------------------------------------------

def get_sentiment_summary(reviews):
    """Summarize sentiment using existing rating information."""

    if reviews is None or reviews.empty:
        return {
            "total": 0,
            "positive": 0,
            "neutral": 0,
            "negative": 0,
            "average_rating": None,
        }

    if "rating" not in reviews.columns:
        return {
            "total": len(reviews),
            "positive": 0,
            "neutral": 0,
            "negative": 0,
            "average_rating": None,
        }

    ratings = pd.to_numeric(
        reviews["rating"], errors="coerce"
    ).dropna()

    if ratings.empty:
        return {
            "total": len(reviews),
            "positive": 0,
            "neutral": 0,
            "negative": 0,
            "average_rating": None,
        }

    return {
        "total": len(reviews),
        "positive": int((ratings >= 4).sum()),
        "neutral": int((ratings == 3).sum()),
        "negative": int((ratings <= 2).sum()),
        "average_rating": round(float(ratings.mean()), 2),
    }


# ---------------------------------------------------------
# ASPECT INTELLIGENCE
# ---------------------------------------------------------

def get_aspect_summary(aspects, category=None):
    """Summarize existing aspect-level sentiment results."""

    if aspects is None or aspects.empty:
        return []

    df = aspects.copy()

    if category and "product_category" in df.columns:
        df = df[
            df["product_category"].astype(str).str.contains(
                str(category),
                case=False,
                na=False
            )
        ]

    aspect_column = next(
        (
            col for col in [
                "grouped_aspect",
                "aspect",
                "aspect_name"
            ]
            if col in df.columns
        ),
        None
    )

    sentiment_column = next(
        (
            col for col in [
                "aspect_sentiment",
                "sentiment",
                "sentiment_label"
            ]
            if col in df.columns
        ),
        None
    )

    if not aspect_column:
        return []

    results = []

    for aspect, group in df.groupby(aspect_column):
        item = {
            "aspect": str(aspect),
            "review_count": len(group),
        }

        if sentiment_column:
            counts = (
                group[sentiment_column]
                .astype(str)
                .str.lower()
                .value_counts()
            )

            item["sentiment_counts"] = counts.to_dict()

        results.append(item)

    return results


# ---------------------------------------------------------
# RATING INTELLIGENCE
# ---------------------------------------------------------

def get_rating_summary(reviews):
    if reviews is None or reviews.empty:
        return {}

    if "rating" not in reviews.columns:
        return {}

    ratings = pd.to_numeric(
        reviews["rating"], errors="coerce"
    ).dropna()

    if ratings.empty:
        return {}

    return {
        "average": round(float(ratings.mean()), 2),
        "total_ratings": int(len(ratings)),
        "distribution": {
            str(int(star)): int(count)
            for star, count in ratings.value_counts().items()
        },
    }


# ---------------------------------------------------------
# REVIEW RESPONSE GENERATION
# ---------------------------------------------------------

def _review_response(question, data):
    reviews = data["reviews"]
    aspects = data["enhanced"]

    relevant = search_reviews(
        question,
        reviews=reviews,
        limit=12
    )

    sentiment = get_sentiment_summary(relevant)
    ratings = get_rating_summary(relevant)
    aspect_summary = get_aspect_summary(aspects)

    lines = [
        "Here is the customer-review analysis based on "
        "the available ReviewSense AI dataset."
    ]

    lines.append(
        f"\nRelevant reviews found: {len(relevant)}"
    )

    if sentiment["average_rating"] is not None:
        lines.append(
            f"Average rating of relevant reviews: "
            f"{sentiment['average_rating']}/5"
        )

    lines.append(
        "\nSentiment distribution:"
        f"\n- Positive: {sentiment['positive']}"
        f"\n- Neutral: {sentiment['neutral']}"
        f"\n- Negative: {sentiment['negative']}"
    )

    if ratings:
        lines.append("\nRating distribution:")
        for star, count in ratings["distribution"].items():
            lines.append(f"- {star} stars: {count}")

    if aspect_summary:
        lines.append("\nAvailable aspect intelligence:")

        for item in aspect_summary[:8]:
            lines.append(
                f"- {item['aspect']}: "
                f"{item['review_count']} records"
            )

    if not relevant.empty:
        lines.append("\nRelevant customer feedback:")

        for _, row in relevant.head(5).iterrows():
            title = _clean(row.get("title"))
            review = _clean(row.get("review_text"))
            rating = _clean(row.get("rating"))

            if review:
                lines.append(
                    f"- Rating: {rating or 'Not available'} | "
                    f"{title + ': ' if title else ''}"
                    f"{review[:350]}"
                )

    else:
        lines.append(
            "\nNo matching customer reviews were found "
            "for this question."
        )

    lines.append(
        "\nNote: This response is calculated from the available "
        "dataset. It does not represent live customer feedback."
    )

    return "\n".join(lines)


# ---------------------------------------------------------
# PRODUCT SHOPPING INTEGRATION
# ---------------------------------------------------------

def _product_response(question, language="English"):
    try:
        from modules.universal_product_pipeline import (
            run_universal_product_pipeline
        )

        result = run_universal_product_pipeline(
            question=question,
            language=language
        )

        if not isinstance(result, dict):
            return {
                "answer": str(result),
                "products": [],
            }

        return {
            "answer": result.get("answer", ""),
            "products": result.get("products", []),
            "comparison": result.get("comparison"),
            "evidence": result.get("evidence", []),
            "pipeline_result": result,
        }

    except Exception as error:
        return {
            "answer": (
                "I could not complete the product search. "
                f"Technical detail: {error}"
            ),
            "products": [],
        }


# ---------------------------------------------------------
# MAIN QUESTION ROUTER
# ---------------------------------------------------------

def generate_answer(
    question,
    language="English",
    **kwargs
):
    """
    Main AIRA response function.

    Returns a dictionary containing:
    answer, intent, products and supporting information.
    """

    question = _clean(question)

    language = (
        SUPPORTED_LANGUAGES.get(
            _clean(language).lower(),
            _clean(language) or "English"
        )
    )

    if not question:
        return {
            "answer": "Please tell me what you would like to know.",
            "intent": "general",
            "products": [],
        }

    intent = detect_question_type(question)

    if intent in ("product", "comparison"):
        result = _product_response(question, language)

        return {
            "answer": result.get("answer", ""),
            "intent": intent,
            "products": result.get("products", []),
            "comparison": result.get("comparison"),
            "evidence": result.get("evidence", []),
            "pipeline_result": result.get("pipeline_result"),
        }

    data = load_review_data()

    if intent in (
        "review",
        "sentiment",
        "aspect",
        "rating"
    ):
        answer = _review_response(question, data)

        return {
            "answer": answer,
            "intent": intent,
            "products": [],
            "review_count": len(data["reviews"]),
        }

    # General questions: give a quick response based on
    # the available customer-review dataset.
    reviews = data["reviews"]

    if not reviews.empty:
        summary = get_sentiment_summary(reviews)

        answer = (
            "Hello! I am AIRA, your AI shopping and customer "
            "intelligence assistant.\n\n"
            f"Your ReviewSense dataset currently contains "
            f"{summary['total']} reviews.\n"
            f"Average rating: "
            f"{summary['average_rating'] if summary['average_rating'] is not None else 'Not available'}\n\n"
            "You can ask me to find products, compare products, "
            "analyse customer reviews, identify customer complaints, "
            "or explore product aspects."
        )
    else:
        answer = (
            "Hello! I am AIRA. I can help you find products, "
            "compare products and analyse customer feedback."
        )

    return {
        "answer": answer,
        "intent": "general",
        "products": [],
    }


# ---------------------------------------------------------
# COMPATIBILITY HELPERS
# ---------------------------------------------------------

def answer_review_question(question, language="English"):
    result = generate_answer(question, language)
    return result.get("answer", "")


def analyse_customer_reviews(category=None):
    reviews = load_csv(CLEANED_REVIEWS_PATH)

    filtered = filter_reviews(
        reviews,
        category=category
    )

    return {
        "sentiment": get_sentiment_summary(filtered),
        "ratings": get_rating_summary(filtered),
        "review_count": len(filtered),
    }