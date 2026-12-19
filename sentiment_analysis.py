import re
import pandas as pd
from pathlib import Path
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ==========================================
# REVIEWSENSE AI
# ASPECT-WISE SENTIMENT ANALYSIS
# ==========================================

INPUT_FILE = Path("data/processed/aspect_reviews.csv")
OUTPUT_FILE = Path("data/processed/sentiment_results.csv")

# ==========================================
# ASPECT KEYWORDS
# ==========================================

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
        "style", "colour", "color"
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

# Support alternative aspect labels from existing datasets
ASPECT_ALIASES = {
    "price & value": "Price",
    "design & build": "Design",
    "customer support": "Customer Service"
}

analyzer = SentimentIntensityAnalyzer()


# ==========================================
# TEXT NORMALIZATION
# ==========================================

def normalize_aspect(aspect):

    aspect = str(aspect).strip()

    return ASPECT_ALIASES.get(
        aspect.lower(),
        aspect
    )


# ==========================================
# SENTENCE EXTRACTION
# ==========================================

def split_sentences(text):

    if not isinstance(text, str):
        return []

    return [
        sentence.strip()
        for sentence in re.split(r'(?<=[.!?])\s+', text)
        if sentence.strip()
    ]


# ==========================================
# SPLIT CONTRASTING OPINIONS
# ==========================================

def split_clauses(sentence):

    clauses = re.split(
        r'\b(?:but|however|although|though|yet|whereas|while)\b',
        sentence,
        flags=re.IGNORECASE
    )

    return [
        clause.strip(" ,;:")
        for clause in clauses
        if clause.strip(" ,;:")
    ]


# ==========================================
# MATCH ASPECT KEYWORDS
# ==========================================

def contains_aspect_keyword(text, aspect):

    keywords = ASPECT_KEYWORDS.get(aspect, [])

    for keyword in keywords:

        pattern = (
            r'(?<!\w)'
            + re.escape(keyword)
            + r'(?!\w)'
        )

        if re.search(
            pattern,
            text,
            flags=re.IGNORECASE
        ):
            return True

    return False


# ==========================================
# FIND ASPECT-SPECIFIC EVIDENCE
# ==========================================

def get_matching_clauses(review_text, aspect):

    if not isinstance(review_text, str):
        return []

    aspect = normalize_aspect(aspect)

    sentences = split_sentences(review_text)

    matching_clauses = []

    for sentence in sentences:

        clauses = split_clauses(sentence)

        for clause in clauses:

            if contains_aspect_keyword(clause, aspect):

                matching_clauses.append(clause)

    return matching_clauses


# ==========================================
# SENTIMENT CLASSIFICATION
# ==========================================

def classify_sentiment(score):

    if score >= 0.05:
        return "Positive"

    elif score <= -0.05:
        return "Negative"

    return "Neutral"


# ==========================================
# ASPECT SENTIMENT ANALYSIS
# ==========================================

def analyze_aspect(row):

    review_text = row["review_text"]
    aspect = row["aspect"]

    evidence = get_matching_clauses(
        review_text,
        aspect
    )

    # Missing evidence must not be counted as neutral
    if not evidence:

        return pd.Series({
            "aspect_evidence": "",
            "sentiment_score": float("nan"),
            "aspect_sentiment": "Not mentioned"
        })

    scores = []

    for clause in evidence:

        score = analyzer.polarity_scores(
            clause
        )["compound"]

        scores.append(score)

    average_score = sum(scores) / len(scores)

    return pd.Series({
        "aspect_evidence": " | ".join(evidence),
        "sentiment_score": round(average_score, 4),
        "aspect_sentiment": classify_sentiment(
            average_score
        )
    })


# ==========================================
# MAIN PROCESSING FUNCTION
# ==========================================

def process_sentiment():

    if not INPUT_FILE.exists():

        print("Aspect dataset not found.")
        print("Please run aspect extraction first.")
        return

    df = pd.read_csv(INPUT_FILE)

    required_columns = [
        "review_text",
        "aspect"
    ]

    for column in required_columns:

        if column not in df.columns:

            print(f"Required column missing: {column}")
            return

    print("Starting aspect-wise sentiment analysis...")

    # Remove previous generated columns if present
    generated_columns = [
        "aspect_evidence",
        "sentiment_score",
        "aspect_sentiment"
    ]

    df = df.drop(
        columns=generated_columns,
        errors="ignore"
    )

    # Analyse every aspect record separately
    results = df.apply(
        analyze_aspect,
        axis=1
    )

    df = pd.concat(
        [df, results],
        axis=1
    )

    # Save results
    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(
        OUTPUT_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    print("\nAnalysis completed successfully!")

    print("\nTotal aspect records:", len(df))

    print("\nAspect sentiment distribution:")

    print(
        df["aspect_sentiment"].value_counts(
            dropna=False
        )
    )

    print("\nAverage sentiment score:")

    print(
        df["sentiment_score"].mean()
    )

    print("\nResults saved to:")

    print(OUTPUT_FILE)


# ==========================================
# RUN PROGRAM
# ==========================================

if __name__ == "__main__":

    process_sentiment()