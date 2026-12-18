"""
AIRA UNIVERSAL PRODUCT INTELLIGENCE ENGINE

Supports arbitrary product categories, brands and models.
Uses existing AIRA product discovery.
Extracts category-relevant specifications dynamically.
Creates structured product comparisons.
Never treats unverified search snippets as confirmed facts.
"""

import json
import re
import logging
from typing import Any

import requests

from modules.universal_product_assistant import (
    search_products_india,
    understand_product_request,
)

logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:3b"
HTTP = requests.Session()

ALLOWED_INTENTS = {
    "discovery",
    "comparison",
    "specifications",
    "evaluation",
    "alternatives",
}


def clean(value, limit=1000):
    return re.sub(
        r"\s+", " ", str(value or "")
    ).strip()[:limit]


def ask_ollama_json(prompt, timeout=45):
    """Request structured JSON from the local AI model."""

    try:
        response = HTTP.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": [
                    {"role": "user", "content": prompt}
                ],
                "stream": False,
                "format": "json",
                "keep_alive": "10m",
                "options": {
                    "temperature": 0,
                    "num_predict": 1200,
                    "num_ctx": 8192,
                },
            },
            timeout=(5, timeout),
        )

        response.raise_for_status()

        content = response.json().get(
            "message", {}
        ).get("content", "")

        result = json.loads(content)

        return result if isinstance(result, dict) else {}

    except Exception as error:
        logger.warning("AIRA AI extraction unavailable: %s", error)
        return {}


def understand_request(question, language="English"):
    """
    Understand any product request without a fixed category list.
    """

    question = clean(question, 1500)

    if not question:
        return {
            "intent": "discovery",
            "products": [],
            "category": "",
            "requirements": [],
            "specifications_to_check": [],
        }

    prompt = f"""
You are AIRA, a universal product intelligence analyst.

Understand ANY product category, brand, model or product type.
Do not restrict yourself to electronics or a predefined catalogue.

Classify the customer's request into one intent:
discovery, comparison, specifications, evaluation, alternatives.

Identify:
- Products and exact models mentioned
- Product category, if identifiable
- Customer budget and requirements
- All specifications relevant to that product category
- What information the customer wants

Do not invent product names, models or specifications.

Return JSON:
{{
  "intent": "discovery",
  "products": ["product or model names"],
  "category": "",
  "requirements": [],
  "budget": "",
  "specifications_to_check": [],
  "requested_information": []
}}

Customer language: {language}
Customer request: {question}
"""

    result = ask_ollama_json(prompt)

    intent = clean(result.get("intent")).lower()

    if intent not in ALLOWED_INTENTS:
        intent = "comparison" if re.search(
            r"\b(compare|versus|vs\.?|difference)\b",
            question,
            re.I,
        ) else "discovery"

    def safe_list(key, limit=15):
        value = result.get(key, [])
        if not isinstance(value, list):
            return []
        return [
            clean(item, 200)
            for item in value[:limit]
            if clean(item)
        ]

    products = safe_list("products", 10)

    return {
        "intent": intent,
        "products": products,
        "category": clean(result.get("category"), 150),
        "requirements": safe_list("requirements"),
        "budget": clean(result.get("budget"), 100),
        "specifications_to_check": safe_list(
            "specifications_to_check"
        ),
        "requested_information": safe_list(
            "requested_information"
        ),
        "interpretation_source": (
            "AI" if result else "fallback"
        ),
    }


def extract_category_specifications(
    product_title,
    product_description,
    requested_specs=None,
):
    """
    Extract relevant specifications for any product type.

    Every extracted field retains evidence and verification status.
    """

    product_title = clean(product_title, 250)
    product_description = clean(product_description, 1800)

    if not product_title:
        return {
            "product": "",
            "category": "",
            "specifications": {},
            "verification": "unavailable",
        }

    requested_specs = requested_specs or []

    prompt = f"""
You are a careful technical product researcher.

Identify the product category from the product name and evidence.
This may be ANY product category, not just electronics.

Extract every relevant specification actually stated in the
provided evidence.

Choose specifications appropriate to the product category.
Do not use irrelevant universal fields.

Examples of category-dependent fields:
- Vehicles: engine, range, fuel, transmission, safety.
- Cameras: sensor, lens mount, resolution, autofocus.
- Appliances: capacity, energy use, dimensions, programs.
- Electronics: processor, memory, display, connectivity.
These are examples only. Do not restrict the analysis to them.

IMPORTANT:
1. Never guess missing specifications.
2. Missing values must be null.
3. Do not confuse different models or variants.
4. Preserve units.
5. Every extracted value must include its supporting evidence.
6. Evidence from a search snippet is not independent verification.

Return JSON:
{{
  "product": "exact product name",
  "category": "identified category",
  "specifications": {{
    "specification name": {{
      "value": "value with unit",
      "evidence": "exact supporting text",
      "verified": false
    }}
  }},
  "missing_specifications": [],
  "variant_match": "confirmed or not_confirmed"
}}

Requested specifications:
{json.dumps(requested_specs, ensure_ascii=False)}

Product:
{product_title}

Available evidence:
{product_description}
"""

    result = ask_ollama_json(prompt)

    specifications = result.get("specifications", {})

    if not isinstance(specifications, dict):
        specifications = {}

    safe_specs = {}

    for key, item in specifications.items():
        if not isinstance(item, dict):
            continue

        value = item.get("value")

        if value is None or not clean(value):
            continue

        safe_specs[clean(key, 100)] = {
            "value": clean(value, 250),
            "evidence": clean(item.get("evidence"), 500),
            "verified": False,
        }

    return {
        "product": clean(result.get("product")) or product_title,
        "category": clean(result.get("category")),
        "specifications": safe_specs,
        "missing_specifications": (
            result.get("missing_specifications", [])
            if isinstance(
                result.get("missing_specifications", []), list
            )
            else []
        ),
        "variant_match": "not_confirmed",
        "verification": "source_evidence_not_independently_verified",
    }


def compare_product_evidence(
    question,
    products,
    specifications_to_check=None,
):
    """
    Compare any product types using only collected source evidence.
    """

    if not products or len(products) < 2:
        return {
            "status": "insufficient_products",
            "summary": (
                "At least two product listings are required "
                "for a comparison."
            ),
            "products": products or [],
            "differences": [],
            "recommendation": None,
        }

    evidence = []

    for product in products[:10]:
        evidence.append({
            "title": product.get("title"),
            "url": product.get("url"),
            "source": product.get("source"),
            "snippet": product.get("snippet"),
            "specifications": product.get(
                "specifications", {}
            ),
        })

    prompt = f"""
You are AIRA, an independent product comparison analyst.

Compare the products requested by the customer.
They can belong to ANY category.

Use category-specific specifications.
Compare like with like.
Do not invent missing values.

For every comparison:
- Identify meaningful differences.
- Compare relevant specifications.
- Identify missing information.
- Explain advantages and disadvantages supported by evidence.
- Do not claim a product is better without explaining why.
- Consider the customer's requirements.
- Give a recommendation only when evidence supports it.

If the exact model or variant cannot be matched, clearly disclose it.

Return JSON:
{{
  "summary": "",
  "common_features": [],
  "differences": [
    {{
      "specification": "",
      "product_values": [],
      "analysis": ""
    }}
  ],
  "advantages": [],
  "disadvantages": [],
  "missing_information": [],
  "recommendation": "",
  "recommendation_confidence": "low"
}}

Customer request:
{question}

Specifications requested:
{json.dumps(specifications_to_check or [], ensure_ascii=False)}

Product evidence:
{json.dumps(evidence, ensure_ascii=False)}
"""

    result = ask_ollama_json(prompt, timeout=60)

    if not result:
        return {
            "status": "insufficient_evidence",
            "summary": (
                "Product evidence was collected, but AIRA "
                "could not generate a reliable comparison."
            ),
            "products": evidence,
            "differences": [],
            "recommendation": None,
        }

    return {
        "status": "generated_from_source_evidence",
        "summary": clean(result.get("summary"), 2000),
        "common_features": result.get("common_features", []),
        "differences": result.get("differences", []),
        "advantages": result.get("advantages", []),
        "disadvantages": result.get("disadvantages", []),
        "missing_information": result.get(
            "missing_information", []
        ),
        "recommendation": clean(
            result.get("recommendation"), 1500
        ),
        "recommendation_confidence": clean(
            result.get("recommendation_confidence", "low")
        ),
        "evidence": evidence,
    }


def run_product_intelligence(
    question,
    language="English",
    max_results=8,
):
    """
    Main entry point for AIRA's universal product intelligence.

    Returns a structured dictionary suitable for:
    - Streamlit dashboards
    - FastAPI JSON responses
    - Product comparison views
    - Shopping catalogue views
    """

    question = clean(question, 1500)

    if not question:
        return {
            "status": "error",
            "answer": "Please enter a product question.",
            "products": [],
        }

    request_info = understand_request(question, language)

    product_request = understand_product_request(
        question,
        language,
    )

    search_query = (
        product_request.get("search_query")
        or question
    )

    search_data = search_products_india(
        search_query,
        language=language,
        max_results=max_results,
    )

    raw_products = search_data.get("results", [])

    products = []

    for item in raw_products:
        product = {
            "title": clean(item.get("title"), 250),
            "url": clean(item.get("url"), 700),
            "source": clean(item.get("source"), 150),
            "snippet": clean(item.get("snippet"), 1000),
            "price_mentioned": item.get("price_mentioned"),
            "price_verified": False,
            "rating_verified": False,
            "availability_verified": False,
            "image_verified": False,
            "variant_verified": False,
        }

        if product["title"]:
            products.append(product)

    # Extract category-specific specifications for each listing.
    for product in products[:8]:
        extracted = extract_category_specifications(
            product_title=product["title"],
            product_description=product["snippet"],
            requested_specs=request_info.get(
                "specifications_to_check", []
            ),
        )

        product["category"] = extracted["category"]
        product["specifications"] = extracted["specifications"]
        product["missing_specifications"] = (
            extracted["missing_specifications"]
        )
        product["variant_verified"] = False

    comparison = None

    if request_info["intent"] == "comparison":
        comparison = compare_product_evidence(
            question=question,
            products=products,
            specifications_to_check=request_info.get(
                "specifications_to_check", []
            ),
        )

    if not products:
        status = "no_results"
        answer = (
            "AIRA could not find product listings for this request. "
            "Please try another search."
        )
    else:
        status = "success"
        answer = (
            f"AIRA found {len(products)} product listing(s). "
            "Specifications and commercial details must be "
            "checked against their original sources."
        )

    return {
        "status": status,
        "response_type": (
            "comparison"
            if request_info["intent"] == "comparison"
            else "shopping"
        ),
        "query": question,
        "search_query": search_query,
        "language": language,
        "request": request_info,
        "products": products,
        "result_count": len(products),
        "comparison": comparison,
        "sources": [
            {
                "title": item["title"],
                "url": item["url"],
                "source": item["source"],
            }
            for item in products
        ],
        "answer": answer,
        "verification_notice": (
            "Search results and extracted specifications are "
            "not independently verified. Prices, availability, "
            "ratings, reviews and exact variants must be confirmed "
            "at the original source."
        ),
    }