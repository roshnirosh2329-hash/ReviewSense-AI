from pathlib import Path
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_recall_fscore_support,
    classification_report,
    confusion_matrix
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data" / "processed"

LABEL_FILE = DATA_DIR / "manually_labelled_reviews.csv"


def evaluate_model(data, true_col, prediction_col):
    valid = data[[true_col, prediction_col]].dropna()

    labels = ["positive", "negative", "neutral"]

    y_true = valid[true_col].str.lower().str.strip()
    y_pred = valid[prediction_col].str.lower().str.strip()

    valid_labels = y_true.isin(labels) & y_pred.isin(labels)
    y_true = y_true[valid_labels]
    y_pred = y_pred[valid_labels]

    if len(y_true) == 0:
        raise ValueError("No valid labelled predictions found.")

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels,
        average="weighted",
        zero_division=0
    )

    return {
        "Samples evaluated": len(y_true),
        "Accuracy": accuracy_score(y_true, y_pred),
        "Precision": precision,
        "Recall": recall,
        "F1-score": f1
    }


def main():
    if not LABEL_FILE.exists():
        print("Manual label file not found:", LABEL_FILE)
        print("Create manually_labelled_reviews.csv first.")
        return

    data = pd.read_csv(LABEL_FILE)

    required = [
        "true_sentiment",
        "baseline_prediction",
        "enhanced_prediction"
    ]

    missing = [col for col in required if col not in data.columns]

    if missing:
        print("Missing columns:", missing)
        return

    for model in ["baseline_prediction", "enhanced_prediction"]:
        print("\nEvaluation:", model)
        print(evaluate_model(data, "true_sentiment", model))


if __name__ == "__main__":
    main()