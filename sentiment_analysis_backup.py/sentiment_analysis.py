import re
import pandas as pd
from pathlib import Path
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

INPUT_FILE = Path("data/processed/aspect_reviews.csv")
OUTPUT_FILE = Path("data/processed/sentiment_results.csv")

ASPECT_KEYWORDS = {
    "Price": ["price", "cost", "expensive", "affordable", "cheap", "value for money", "overpriced"],
    "Quality": ["quality", "durability", "durable", "build quality", "material", "reliable"],
    "Battery": ["battery", "battery life", "charging", "charge", "battery backup"],
    "Design": ["design", "appearance", "looks", "beautiful", "style", "colour", "color"],
    "Performance": ["performance", "speed", "slow", "fast", "processor", "lag"],
    "Delivery": ["delivery", "shipping", "arrived", "late delivery", "delivered"],
    "Packaging": ["packaging", "package", "box", "wrapping", "packed"],
    "Customer Service": ["customer service", "customer support", "support", "service", "assistance"]
}

analyzer = SentimentIntensityAnalyzer()


def get_matching_sentences(review_text, aspect):
    if not isinstance(review_text, str):
        return []

    keywords = ASPECT_KEYWORDS.get(aspect, [])
    sentences = re.split(r'(?<=[.!?])\s+', review_text)

    matching = []

    for sentence in sentences:
        for keyword in keywords:
            pattern = r"(?<!\w)" + re.escape(keyword) + r"(?!\w)"

            if re.search(pattern, sentence, flags=re.IGNORECASE):
                matching.append(sentence)
                break

    return matching


def classify_sentiment(score):
    if score >= 0.05:
        return "Positive"
    elif score <= -0.05:
        return "Negative"
    else:
        return "Neutral"


def analyze_aspect(row):
    sentences = get_matching_sentences(
        row["review_text"],
        row["aspect"]
    )

    if not sentences:
        return pd.Series({
            "aspect_evidence": "",
            "sentiment_score": 0.0,
            "aspect_sentiment": "Neutral"
        })

    scores = [
        analyzer.polarity_scores(sentence)["compound"]
        for sentence in sentences
    ]

    average_score = sum(scores) / len(scores)

    return pd.Series({
        "aspect_evidence": " ".join(sentences),
        "sentiment_score": average_score,
        "aspect_sentiment": classify_sentiment(average_score)
    })


def process_sentiment():
    if not INPUT_FILE.exists():
        print("Aspect dataset not found. Please run aspect extraction first.")
        return

    df = pd.read_csv(INPUT_FILE)

    required_columns = ["review_text", "aspect"]

    for column in required_columns:
        if column not in df.columns:
            print(f"Required column missing: {column}")
            return

    print("Performing aspect-wise sentiment analysis...")

    results = df.apply(analyze_aspect, axis=1)
    df = pd.concat([df, results], axis=1)

    df.to_csv(OUTPUT_FILE, index=False, encoding="utf-8-sig")

    print("\nSentiment analysis completed!")
    print(f"Total aspect records: {len(df)}")
    print("\nAspect-wise sentiment distribution:")
    print(df["aspect_sentiment"].value_counts())

    print(f"\nResults saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    process_sentiment()