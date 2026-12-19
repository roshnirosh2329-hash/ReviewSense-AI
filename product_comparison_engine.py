"""
AIRA UNIVERSAL PRODUCT COMPARISON ENGINE

Category-independent comparison.

Features:
- Verified price comparison.
- Dynamic specification comparison.
- Ratings and availability comparison.
- Product advantages and missing information.
- Source-backed recommendations.
- No fabricated product information.
"""

from __future__ import annotations

import re
from typing import Any


# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def _text(value: Any) -> str:

    if value is None:
        return ""

    return str(value).strip()


def _product_name(product: dict, index: int) -> str:

    return (
        _text(product.get("product_name"))
        or _text(product.get("title"))
        or f"Product {index + 1}"
    )


def _verified_value(
    product: dict,
    field: str,
):

    value = product.get(field)

    verified = bool(
        product.get(f"{field}_verified", False)
    )

    if (
        verified
        and value not in (None, "", "N/A", "Unknown")
    ):
        return value

    return None


def _verified_specs(product: dict) -> dict:

    specs = product.get("specifications", {})

    if not isinstance(specs, dict):
        return {}

    # Specifications are trusted only when the product page
    # extraction layer has marked them as source-backed.
    if not product.get("specifications_verified", False):
        return {}

    return {
        str(key): value
        for key, value in specs.items()
        if value not in (
            None,
            "",
            "N/A",
            "Unknown",
        )
    }


def _normalise_key(key: str) -> str:

    return re.sub(
        r"[^a-z0-9]+",
        "",
        str(key).lower(),
    )


def _price_number(value: Any):

    if value is None:
        return None

    raw = str(value)

    # Only parse values that resemble numeric prices.
    match = re.search(
        r"\d[\d,]*(?:\.\d+)?",
        raw,
    )

    if not match:
        return None

    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


# ---------------------------------------------------------
# COMPARISON
# ---------------------------------------------------------

def compare_products(
    products,
    question="",
):

    products = [
        item
        for item in (products or [])
        if isinstance(item, dict)
    ]

    if len(products) < 2:

        return {
            "comparison_status": "insufficient_products",
            "products_compared": [],
            "important_differences": [],
            "advantages": {},
            "disadvantages": {},
            "missing_information": [
                "At least two product pages are required."
            ],
            "variant_warnings": [],
            "best_match": None,
            "recommendation_reason": (
                "There is not enough product evidence."
            ),
            "overall_conclusion": (
                "Not enough products were found to compare."
            ),
        }

    names = [
        _product_name(product, index)
        for index, product in enumerate(products)
    ]

    advantages = {}
    disadvantages = {}
    missing_information = []
    important_differences = []
    variant_warnings = []

    # -----------------------------------------------------
    # Product-by-product analysis
    # -----------------------------------------------------

    for index, product in enumerate(products):

        name = names[index]

        advantages[name] = []
        disadvantages[name] = []

        # Price
        price = _verified_value(product, "price")

        if price is not None:
            advantages[name].append(
                f"Source-listed price: {price}"
            )
        else:
            missing_information.append(
                f"{name}: verified source price unavailable."
            )

        # Rating
        rating = _verified_value(product, "rating")

        if rating is not None:
            advantages[name].append(
                f"Source-listed rating: {rating}"
            )
        else:
            missing_information.append(
                f"{name}: verified rating unavailable."
            )

        # Availability
        availability = _verified_value(
            product,
            "availability",
        )

        if availability is not None:
            advantages[name].append(
                f"Source-listed availability: {availability}"
            )
        else:
            missing_information.append(
                f"{name}: availability unavailable."
            )

        # Specifications
        specs = _verified_specs(product)

        if specs:

            for key, value in specs.items():
                advantages[name].append(
                    f"{key}: {value}"
                )

        else:
            missing_information.append(
                f"{name}: verified specifications unavailable."
            )

        if not advantages[name]:
            advantages[name].append(
                "No verified product details are currently available."
            )

        disadvantages[name].append(
            "Limitations should be assessed using the verified "
            "specifications and the customer's requirements."
        )

    # -----------------------------------------------------
    # Compare common verified fields
    # -----------------------------------------------------

    standard_fields = [
        "price",
        "rating",
        "availability",
    ]

    for field in standard_fields:

        values = [
            _verified_value(product, field)
            for product in products
        ]

        if all(value is not None for value in values):

            important_differences.append({
                "field": field,
                "values": {
                    names[index]: values[index]
                    for index in range(len(products))
                },
                "status": "source_verified",
            })

    # -----------------------------------------------------
    # Dynamic specification comparison
    # -----------------------------------------------------

    spec_maps = [
        _verified_specs(product)
        for product in products
    ]

    # Create normalized-key lookups so that capitalization
    # and spaces do not prevent matching.
    normalized_maps = []

    for specs in spec_maps:

        lookup = {}

        for key, value in specs.items():
            lookup[_normalise_key(key)] = {
                "original_key": key,
                "value": value,
            }

        normalized_maps.append(lookup)

    all_keys = set()

    for lookup in normalized_maps:
        all_keys.update(lookup.keys())

    for normalized_key in sorted(all_keys):

        values = {}
        present_count = 0

        for index, lookup in enumerate(normalized_maps):

            entry = lookup.get(normalized_key)

            if entry:

                values[names[index]] = entry["value"]
                present_count += 1

            else:
                values[names[index]] = "Not supplied by source"

        if present_count >= 2:

            display_key = next(
                (
                    entry["original_key"]
                    for lookup in normalized_maps
                    for key, entry in lookup.items()
                    if key == normalized_key
                ),
                normalized_key,
            )

            important_differences.append({
                "field": display_key,
                "values": values,
                "status": "source_verified",
            })

        elif present_count == 1:

            missing_information.append(
                f"{display_key if 'display_key' in locals() else normalized_key}: "
                "the feature was supplied by only one product source."
            )

    # -----------------------------------------------------
    # Price comparison
    # -----------------------------------------------------

    prices = [
        _verified_value(product, "price")
        for product in products
    ]

    numeric_prices = [
        _price_number(price)
        for price in prices
    ]

    price_comparison = None

    if all(value is not None for value in numeric_prices):

        cheapest_index = numeric_prices.index(
            min(numeric_prices)
        )

        price_comparison = {
            "lowest_listed_price_product": names[cheapest_index],
            "lowest_listed_price": prices[cheapest_index],
            "status": "source_verified",
        }

    else:

        missing_information.append(
            "A complete price comparison is unavailable because "
            "not all products have source-verified prices."
        )

    # -----------------------------------------------------
    # Variant checks
    # -----------------------------------------------------

    models = [
        _text(product.get("model"))
        for product in products
    ]

    if len(set(model for model in models if model)) > 1:

        variant_warnings.append(
            "The products have different model identifiers. "
            "Confirm that the compared variants meet the same "
            "configuration requirements."
        )

    for product in products:

        if not product.get("variant_verified", False):

            variant_warnings.append(
                f"{_product_name(product, 0)}: exact variant "
                "or configuration has not been verified."
            )

    # -----------------------------------------------------
    # Recommendation
    # -----------------------------------------------------

    best_match = None

    recommendation_reason = (
        "A reliable overall winner cannot be selected yet. "
        "Some product information is missing or not verified. "
        "Compare the available features and confirm exact variants."
    )

    if (
        len(important_differences) > 0
        and all(
            product.get("specifications_verified", False)
            for product in products
        )
        and all(value is not None for value in prices)
    ):

        recommendation_reason = (
            "The available source-backed information can be used "
            "to evaluate the products against the customer's needs. "
            "The lowest price alone does not establish the best product."
        )

    if price_comparison:
        recommendation_reason += (
            " The lowest source-listed price is "
            f"{price_comparison['lowest_listed_price_product']}, "
            "but this does not automatically make it the best choice."
        )

    # -----------------------------------------------------
    # Conclusion
    # -----------------------------------------------------

    conclusion = (
        f"AIRA compared {len(products)} product listings. "
        "The comparison uses information extracted from their "
        "product pages. Missing details are explicitly identified. "
        "No unsupported product facts or automatic winner have "
        "been invented."
    )

    return {
        "comparison_status": "completed",

        "products_compared": [
            {
                "product_name": names[index],
                "brand": _text(product.get("brand")),
                "model": _text(product.get("model")),
                "source": _text(product.get("source")),
                "source_type": _text(product.get("source_type")),
                "source_url": _text(
                    product.get("source_url")
                    or product.get("url")
                ),
            }
            for index, product in enumerate(products)
        ],

        "important_differences": important_differences,

        "price_comparison": price_comparison,

        "advantages": advantages,

        "disadvantages": disadvantages,

        "missing_information": list(
            dict.fromkeys(missing_information)
        ),

        "variant_warnings": list(
            dict.fromkeys(variant_warnings)
        ),

        "best_match": best_match,

        "recommendation_reason": recommendation_reason,

        "overall_conclusion": conclusion,
    }


# ---------------------------------------------------------
# FORMATTED REPORT
# ---------------------------------------------------------

def format_comparison_report(comparison):

    if not isinstance(comparison, dict):
        return "Comparison information is unavailable."

    lines = [
        "## AIRA Product Comparison",
        "",
    ]

    products = comparison.get(
        "products_compared", []
    )

    lines.append("### Products")

    for product in products:

        lines.append(
            f"- {product.get('product_name', 'Unknown product')}"
        )

        lines.append(
            f"  Source: {product.get('source_url', 'Unavailable')}"
        )

    lines.extend([
        "",
        "### Verified product differences",
        "",
    ])

    differences = comparison.get(
        "important_differences", []
    )

    if differences:

        for item in differences:

            lines.append(
                f"**{item.get('field', 'Feature')}**"
            )

            for name, value in item.get(
                "values", {}
            ).items():

                lines.append(
                    f"- {name}: {value}"
                )

            lines.append("")

    else:
        lines.append(
            "No common verified features were found."
        )

    price_comparison = comparison.get(
        "price_comparison"
    )

    if price_comparison:

        lines.extend([
            "### Price comparison",
            (
                f"Lowest listed price: "
                f"{price_comparison.get('lowest_listed_price_product')} "
                f"({price_comparison.get('lowest_listed_price')})"
            ),
            "",
        ])

    lines.append("### Advantages")

    for name, items in comparison.get(
        "advantages", {}
    ).items():

        lines.append(f"**{name}**")

        for item in items:
            lines.append(f"- {item}")

    lines.extend([
        "",
        "### Missing information",
    ])

    for item in comparison.get(
        "missing_information", []
    ):
        lines.append(f"- {item}")

    lines.extend([
        "",
        "### Variant warnings",
    ])

    for item in comparison.get(
        "variant_warnings", []
    ):
        lines.append(f"- {item}")

    lines.extend([
        "",
        "### Recommendation",
        comparison.get(
            "recommendation_reason",
            "Not enough verified information to recommend a winner.",
        ),
        "",
        "### Conclusion",
        comparison.get(
            "overall_conclusion",
            "Comparison completed.",
        ),
    ])

    return "\n".join(lines)