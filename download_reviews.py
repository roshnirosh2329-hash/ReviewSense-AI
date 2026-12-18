import json
from pathlib import Path
import requests

RAW_FOLDER = Path("data/raw")
RAW_FOLDER.mkdir(parents=True, exist_ok=True)

BASE_URL = (
    "https://huggingface.co/datasets/"
    "McAuley-Lab/Amazon-Reviews-2023/resolve/main/"
    "raw/review_categories/"
)

CATEGORIES = [
    "Electronics",
    "Appliances",
    "Cell_Phones_and_Accessories",
    "Home_and_Kitchen"
]

REVIEWS_PER_CATEGORY = 200


def collect_reviews(category):
    filename = f"{category}.jsonl"
    url = BASE_URL + filename

    output_file = RAW_FOLDER / f"{category}.jsonl"

    print(f"\nCollecting {category} reviews...")

    count = 0

    try:
        with requests.get(
            url,
            stream=True,
            timeout=(30, 120),
            headers={"User-Agent": "ReviewSenseAI/1.0"}
        ) as response:

            response.raise_for_status()

            with output_file.open("w", encoding="utf-8") as output:

                for line in response.iter_lines(decode_unicode=True):

                    if not line:
                        continue

                    review = json.loads(line)

                    review["product_category"] = category

                    output.write(
                        json.dumps(review, ensure_ascii=False) + "\n"
                    )

                    count += 1

                    if count >= REVIEWS_PER_CATEGORY:
                        break

        print(f"Successfully saved {count} reviews.")

    except Exception as error:
        print(f"Error collecting {category}: {error}")

        if output_file.exists():
            output_file.unlink()


if __name__ == "__main__":

    print("================================")
    print("       REVIEWSENSE AI")
    print("       DATA COLLECTION")
    print("================================")

    for category in CATEGORIES:
        collect_reviews(category)

    print("\nCollection process finished.")