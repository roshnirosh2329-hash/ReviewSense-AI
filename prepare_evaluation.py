from pathlib import Path
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "processed"

cleaned = pd.read_csv(DATA / "cleaned_reviews.csv")
baseline = pd.read_csv(DATA / "sentiment_results.csv")
enhanced = pd.read_csv(DATA / "enhanced_sentiment_results.csv")

# Standardise sentiment labels
def normalise(series):
    return series.astype(str).str.strip().str.lower()

# Find the baseline sentiment column
possible = ["aspect_sentiment", "Sentiment", "sentiment"]
baseline_col = next(
    (c for c in possible if c in baseline.columns), None
)

if baseline_col is None:
    raise ValueError(
        "Could not find sentiment column in sentiment_results.csv. "
        f"Available columns: {list(baseline.columns)}"
    )

if "aspect_sentiment" not in enhanced.columns:
    raise ValueError("Enhanced sentiment column is missing.")

# Baseline: combine aspect predictions into one review-level prediction.
# This is an aggregated baseline proxy, not a separately trained model.
baseline["prediction"] = normalise(baseline[baseline_col])
baseline = baseline[
    baseline["prediction"].isin(["positive", "negative", "neutral"])
]

baseline = baseline.groupby(
    ["product_id", "review_text"]
)["prediction"].agg(
    lambda x: x.mode().iloc[0] if not x.mode().empty else "neutral"
).reset_index()

baseline = baseline.rename(
    columns={"prediction": "baseline_prediction"}
)

# Enhanced: combine aspect predictions by original review index.
enhanced["prediction"] = normalise(enhanced["aspect_sentiment"])
enhanced = enhanced[
    enhanced["prediction"].isin(["positive", "negative", "neutral"])
]

enhanced = enhanced.groupby("review_index")["prediction"].agg(
    lambda x: x.mode().iloc[0] if not x.mode().empty else "neutral"
).reset_index()

enhanced = enhanced.rename(
    columns={"prediction": "enhanced_prediction"}
)

# Match predictions to original reviews
cleaned = cleaned.reset_index().rename(
    columns={"index": "review_index"}
)

result = cleaned.merge(
    baseline,
    on=["product_id", "review_text"],
    how="inner"
)

result = result.merge(
    enhanced,
    on="review_index",
    how="inner"
)

# Keep a manageable manual-review sample
result = result.drop_duplicates("review_index")

result = result[
    [
        "review_index",
        "product_category",
        "product_id",
        "review_text",
        "rating",
        "baseline_prediction",
        "enhanced_prediction"
    ]
].head(50)

result["true_sentiment"] = ""

output = DATA / "manually_labelled_reviews.csv"
result.to_csv(output, index=False)

print("Evaluation template prepared:", output)
print("Matched reviews:", len(result))
print(result.head(5).to_string(index=False))

print(
    "\nIMPORTANT: Review and manually fill true_sentiment "
    "before calculating evaluation metrics."
)