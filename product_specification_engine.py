"""
AIRA Product Specification Engine
Fast, evidence-based specification extraction.

This version:
- Does not make repeated Ollama calls.
- Extracts specifications from listing titles and snippets.
- Supports different product categories through general patterns.
- Never treats an unverified search snippet as confirmed specifications.
- Keeps compatibility with the existing public functions.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List


# --------------------------------------------------
# TEXT HELPERS
# --------------------------------------------------

def _clean(value: Any, limit: int = 1200) -> str:
    return re.sub(
        r"\s+",
        " ",
        str(value or "")
    ).strip()[:limit]


def _find(pattern: str, text: str):
    match = re.search(
        pattern,
        text,
        flags=re.IGNORECASE
    )
    return match.group(0) if match else None


# --------------------------------------------------
# SPECIFICATION PATTERNS
# --------------------------------------------------

SPECIFICATION_PATTERNS = {
    "RAM": (
        r"\b\d{1,3}\s?GB\s?(?:RAM|LPDDR[345X]?|DDR[3455X]*)\b"
        r"|\b(?:LPDDR[345X]?|DDR[3455X]*)\s?\d{1,3}\s?GB\b"
    ),

    "Storage": (
        r"\b\d{2,4}\s?(?:GB|TB)\s?"
        r"(?:SSD|HDD|ROM|Storage)?\b"
    ),

    "Display": (
        r"\b\d{1,2}(?:\.\d)?\s?(?:inch|inches|\"|”)\b"
    ),

    "Refresh rate": (
        r"\b\d{2,3}\s?Hz\b"
    ),

    "Battery": (
        r"\b\d{3,5}\s?mAh\b"
        r"|\b\d{1,3}\s?Wh\b"
    ),

    "Camera": (
        r"\b\d{2,3}\s?MP\b"
    ),

    "Processor": (
        r"\b(?:Intel\s+Core\s+(?:i[3579]|Ultra\s+\d)"
        r"|AMD\s+Ryzen\s+\d"
        r"|Snapdragon\s+[\w\s+-]+"
        r"|Apple\s+M[1-5](?:\s?(?:Pro|Max|Ultra))?"
        r"|MediaTek\s+Dimensity\s+[\w-]+)\b"
    ),

    "Operating system": (
        r"\b(?:Windows\s?(?:10|11)"
        r"|Android\s?\d{1,2}"
        r"|iOS\s?\d{1,2}"
        r"|macOS|ChromeOS|Linux)\b"
    ),

    "Connectivity": (
        r"\b(?:Wi-?Fi\s?[456E]?|Bluetooth\s?[5-9](?:\.\d)?"
        r"|5G|4G LTE|NFC|USB-C|Thunderbolt)\b"
    ),

    "Resolution": (
        r"\b(?:\d{3,4}\s?[x×]\s?\d{3,4}"
        r"|Full HD|FHD|QHD|WQHD|4K|8K|UHD)\b"
    ),

    "Weight": (
        r"\b\d+(?:\.\d+)?\s?(?:kg|g)\b"
    ),

    "Warranty": (
        r"\b\d+\s?(?:year|years|yr|yrs)\s?warranty\b"
    ),

    "Power": (
        r"\b\d{1,4}\s?W\b"
    ),
}


# --------------------------------------------------
# EXTRACT SPECIFICATIONS FROM ONE LISTING
# --------------------------------------------------

def extract_product_specifications(
    product: Dict[str, Any],
    question: str = "",
    category: str = "",
) -> Dict[str, Any]:
    """
    Extract possible specifications from available listing evidence.

    Values are marked as unverified because search-result text alone
    does not establish the exact product variant.
    """

    if not isinstance(product, dict):
        product = {
            "title": str(product)
        }

    title = _clean(
        product.get("title")
        or product.get("name")
    )

    snippet = _clean(
        product.get("snippet")
        or product.get("description")
    )

    combined_text = f"{title} {snippet}"

    specifications = {}

    for label, pattern in SPECIFICATION_PATTERNS.items():

        value = _find(pattern, combined_text)

        if value:
            specifications[label] = {
                "value": value.strip(),
                "verified": False,
                "evidence": "Product listing title or search snippet",
            }

    return {
        "product_name": title or "Unnamed product",
        "category": category or "Not established",
        "specifications": specifications,
        "specification_count": len(specifications),
        "source_url": product.get("url") or product.get("source_url"),
        "source": product.get("source", "Unknown source"),
        "verification_status": "Unverified — confirm exact variant",
    }


# --------------------------------------------------
# PROCESS MULTIPLE LISTINGS
# --------------------------------------------------

def analyse_product_listings(
    products: List[Dict[str, Any]],
    question: str = "",
    category: str = "",
) -> List[Dict[str, Any]]:
    """
    Process all listings locally without sequential LLM calls.
    """

    output = []

    for product in products or []:

        try:
            result = extract_product_specifications(
                product=product,
                question=question,
                category=category,
            )

            output.append(result)

        except Exception as exc:

            output.append({
                "product_name": _clean(
                    product.get("title")
                    if isinstance(product, dict)
                    else product
                ),
                "category": category or "Not established",
                "specifications": {},
                "specification_count": 0,
                "verification_status": "Extraction failed",
                "error": str(exc),
            })

    return output


# --------------------------------------------------
# REPORT FORMATTER
# --------------------------------------------------

def format_specification_report(
    results: List[Dict[str, Any]]
) -> str:

    if not results:
        return "No product specifications were extracted."

    lines = [
        "AIRA — Product Specification Analysis",
        ""
    ]

    for index, result in enumerate(results, 1):

        lines.append(
            f"{index}. {result.get('product_name', 'Unknown product')}"
        )

        specifications = result.get(
            "specifications",
            {}
        )

        if not specifications:
            lines.append(
                "   No specifications found in the available listing text."
            )

        else:
            for label, details in specifications.items():

                if isinstance(details, dict):
                    value = details.get("value", "Not available")
                else:
                    value = details

                lines.append(
                    f"   {label}: {value} (unverified)"
                )

        lines.append(
            "   Status: "
            + result.get(
                "verification_status",
                "Unverified"
            )
        )

        if result.get("source_url"):
            lines.append(
                "   Source: " + str(result["source_url"])
            )

        lines.append("")

    lines.append(
        "Note: These are extracted mentions from listing text. "
        "Confirm specifications against the exact model and variant "
        "on the original product page."
    )

    return "\n".join(lines)


# --------------------------------------------------
# BACKWARD-COMPATIBLE ALIASES
# --------------------------------------------------

def extract_specifications(product, question=""):
    return extract_product_specifications(
        product,
        question=question
    )


def analyse_products(products, question=""):
    return analyse_product_listings(
        products,
        question=question
    )