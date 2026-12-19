"""
AIRA Intent Router
Compatible with modules/aira_background.py.
"""

import re


def route_aira_question(
    question,
    language="English",
    previous_context=None,
):
    q = str(question or "").strip()
    low = q.casefold()

    review_terms = (
        "customer review",
        "customer reviews",
        "user review",
        "user reviews",
        "review analysis",
        "review sentiment",
        "sentiment analysis",
        "what do customers say",
        "customer complaints",
        "review dataset",
        "feedback from reviews",
    )

    compare_terms = (
        "compare",
        "comparison",
        "versus",
        " vs ",
        "difference between",
        "which is better",
        "better between",
    )

    brand_terms = (
        "brand",
        "brands",
        "best brand",
        "brand comparison",
    )

    if any(term in low for term in review_terms):
        response_type = "reviews"

    elif any(term in low for term in compare_terms):
        response_type = "comparison"

    elif any(term in low for term in brand_terms):
        response_type = "brand"

    elif re.search(
        r"\b(buy|purchase|shop|find|search|recommend|suggest|price|cost|"
        r"budget|under|below|product|products|phone|laptop|camera|"
        r"headphone|earbuds|specification|specifications|features|"
        r"availability|available|worth buying|alternatives)\b",
        low,
    ):
        response_type = "shopping"

    else:
        response_type = "general"

    labels = {
        "shopping": "AIRA Product Discovery",
        "comparison": "AIRA Product Comparison",
        "brand": "AIRA Brand Research",
        "reviews": "AIRA Customer Review Intelligence",
        "general": "AIRA Answer",
    }

    return {
        "response_type": response_type,
        "query": q,
        "dashboard_title": labels[response_type],
    }