"""
AIRA UNIVERSAL PRODUCT ASSISTANT — IMPROVED VERSION

Universal product discovery, product-page extraction,
real product images, prices, ratings, specifications
and shopping website links.

Compatible with universal_product_pipeline.py.
Never invents missing product information.
"""

from __future__ import annotations

import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from urllib.parse import urlparse, urljoin

import requests

try:
    from ddgs import DDGS
except ImportError:
    DDGS = None

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


logger = logging.getLogger(__name__)

OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "qwen2.5:3b"

MAX_RESULTS = 8
MAX_PAGE_WORKERS = 4
PAGE_TIMEOUT = 10

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "en-IN,en;q=0.9",
}

# ---------------------------------------------------------
# HELPERS
# ---------------------------------------------------------

def clean(value: Any, limit: int = 1200) -> str:
    if value is None:
        return ""

    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)

    return re.sub(r"\s+", " ", str(value)).strip()[:limit]


def valid_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def absolute_url(url: str, base: str) -> str:
    url = clean(url)
    if not url:
        return ""
    return urljoin(base, url)


def source_label(url: str) -> str:
    try:
        return (urlparse(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""


def empty_interpretation(question: str = "") -> dict:
    return {
        "product_name": "",
        "category": "",
        "brand": "",
        "model": "",
        "budget": "",
        "requirements": [],
        "search_query": clean(question),
        "specifications_to_check": [],
    }


# ---------------------------------------------------------
# UNDERSTAND PRODUCT REQUEST
# ---------------------------------------------------------

def _ollama_json(prompt: str) -> dict:
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "format": "json",
                "keep_alive": "10m",
                "options": {
                    "temperature": 0,
                    "num_predict": 350,
                    "num_ctx": 2048,
                },
            },
            timeout=(3, 18),
        )
        response.raise_for_status()

        content = response.json().get("message", {}).get("content", "")
        data = json.loads(content)

        return data if isinstance(data, dict) else {}

    except Exception:
        logger.exception("AIRA product interpretation failed")
        return {}


def understand_product_request(
    question: str,
    language: str = "English",
) -> dict:

    question = clean(question, 1500)

    if not question:
        return empty_interpretation()

    prompt = f"""
You are AIRA, a universal shopping research assistant.

Understand product requests from ANY category:
phones, laptops, tablets, televisions, cameras, clothes,
shoes, furniture, appliances, vehicles, books and accessories.

Identify the actual product search request.
Do not invent a brand, model, budget or requirement.
Keep the customer's intended products unchanged.

Return valid JSON with exactly these fields:
{{
  "product_name": "",
  "category": "",
  "brand": "",
  "model": "",
  "budget": "",
  "requirements": [],
  "search_query": "",
  "specifications_to_check": []
}}

Customer language: {language}
Customer question: {question}
"""

    data = _ollama_json(prompt)

    if not data:
        return empty_interpretation(question)

    return {
        "product_name": clean(data.get("product_name"), 180),
        "category": clean(data.get("category"), 120),
        "brand": clean(data.get("brand"), 120),
        "model": clean(data.get("model"), 150),
        "budget": clean(data.get("budget"), 100),
        "requirements": [
            clean(x, 180)
            for x in data.get("requirements", [])
            if clean(x)
        ][:15] if isinstance(data.get("requirements"), list) else [],
        "search_query": clean(data.get("search_query"), 500) or question,
        "specifications_to_check": [
            clean(x, 120)
            for x in data.get("specifications_to_check", [])
            if clean(x)
        ][:25] if isinstance(data.get("specifications_to_check"), list) else [],
    }


# ---------------------------------------------------------
# STRUCTURED PRODUCT DATA
# ---------------------------------------------------------

def walk_jsonld(data: Any) -> list:
    found = []

    if isinstance(data, list):
        for item in data:
            found.extend(walk_jsonld(item))

    elif isinstance(data, dict):
        item_type = data.get("@type", [])
        types = item_type if isinstance(item_type, list) else [item_type]

        if any(str(x).lower() == "product" for x in types):
            found.append(data)

        for value in data.values():
            if isinstance(value, (dict, list)):
                found.extend(walk_jsonld(value))

    return found


def extract_jsonld(soup) -> list:
    products = []

    if soup is None:
        return products

    for script in soup.find_all(
        "script",
        attrs={"type": "application/ld+json"},
    ):
        try:
            data = json.loads(script.string or script.get_text())
            products.extend(walk_jsonld(data))
        except Exception:
            continue

    return products


def first_value(value):
    if isinstance(value, list):
        return value[0] if value else None
    return value


def extract_offer(product: dict) -> dict:
    offers = first_value(product.get("offers"))
    return offers if isinstance(offers, dict) else {}


def extract_brand(product: dict) -> str:
    brand = product.get("brand")

    if isinstance(brand, dict):
        brand = brand.get("name")

    return clean(brand, 150)


def extract_image(product: dict, page_url: str) -> str | None:
    image = first_value(product.get("image"))

    if isinstance(image, dict):
        image = image.get("url") or image.get("contentUrl")

    image = absolute_url(clean(image), page_url)

    return image if valid_url(image) else None


def extract_properties(product: dict) -> dict:
    specs = {}
    properties = product.get("additionalProperty", [])

    if isinstance(properties, dict):
        properties = [properties]

    if not isinstance(properties, list):
        return specs

    for item in properties:
        if not isinstance(item, dict):
            continue

        name = clean(item.get("name"), 120)
        value = clean(
            item.get("value")
            or item.get("valueReference"),
            400,
        )

        if name and value:
            specs[name] = value

    return specs


# ---------------------------------------------------------
# HTML METADATA AND SPECIFICATIONS
# ---------------------------------------------------------

def meta_content(soup, *names) -> str:
    for name in names:
        tag = (
            soup.find("meta", attrs={"property": name})
            or soup.find("meta", attrs={"name": name})
            or soup.find("meta", attrs={"itemprop": name})
        )

        if tag and tag.get("content"):
            return clean(tag["content"])

    return ""


def extract_page_data(url: str) -> dict:
    result = {
        "page_fetched": False,
        "page_title": "",
        "description": "",
        "brand": None,
        "model": None,
        "price": None,
        "currency": None,
        "rating": None,
        "review_count": None,
        "availability": None,
        "image_url": None,
        "specifications": {},
        "field_sources": {},
        "structured_product_found": False,
    }

    if not valid_url(url) or BeautifulSoup is None:
        return result

    try:
        response = requests.get(
            url,
            headers=HEADERS,
            timeout=PAGE_TIMEOUT,
            allow_redirects=True,
        )
        response.raise_for_status()

        if "html" not in response.headers.get("Content-Type", "").lower():
            return result

        if len(response.content) > 5_000_000:
            return result

        soup = BeautifulSoup(response.text, "html.parser")
        result["page_fetched"] = True

        result["page_title"] = (
            clean(soup.title.get_text()) if soup.title else ""
        )

        result["description"] = meta_content(
            soup, "description", "og:description"
        )

        # Open Graph image is a real page-provided image URL.
        image = meta_content(
            soup, "og:image", "twitter:image"
        )
        image = absolute_url(image, response.url)

        if valid_url(image):
            result["image_url"] = image
            result["field_sources"]["image_url"] = "Page metadata"

        # Product structured data.
        products = extract_jsonld(soup)
        product = products[0] if products else {}

        if product:
            result["structured_product_found"] = True

            result["page_title"] = (
                clean(product.get("name")) or result["page_title"]
            )
            result["description"] = (
                clean(product.get("description"))
                or result["description"]
            )

            brand = extract_brand(product)
            if brand:
                result["brand"] = brand
                result["field_sources"]["brand"] = "JSON-LD Product"

            model = (
                product.get("model")
                or product.get("mpn")
                or product.get("sku")
            )
            if model:
                result["model"] = clean(model)
                result["field_sources"]["model"] = "JSON-LD Product"

            offer = extract_offer(product)

            price = offer.get("price")
            if price is None:
                price = offer.get("lowPrice")

            if price is not None:
                result["price"] = clean(price)
                result["field_sources"]["price"] = "JSON-LD Offer"

            currency = offer.get("priceCurrency")
            if currency:
                result["currency"] = clean(currency)

            availability = clean(offer.get("availability"))
            if availability:
                result["availability"] = availability.split("/")[-1]
                result["field_sources"]["availability"] = "JSON-LD Offer"

            rating = product.get("aggregateRating")
            if isinstance(rating, dict):
                result["rating"] = clean(rating.get("ratingValue")) or None
                result["review_count"] = clean(
                    rating.get("reviewCount")
                    or rating.get("ratingCount")
                ) or None

                if result["rating"]:
                    result["field_sources"]["rating"] = "JSON-LD AggregateRating"

            structured_image = extract_image(product, response.url)
            if structured_image:
                result["image_url"] = structured_image
                result["field_sources"]["image_url"] = "JSON-LD Product"

            result["specifications"].update(extract_properties(product))

        # Product metadata fallback.
        if not result["price"]:
            price = (
                meta_content(soup, "product:price:amount")
                or meta_content(soup, "price")
            )
            if price:
                result["price"] = price
                result["field_sources"]["price"] = "Product page metadata"

        if not result["currency"]:
            currency = meta_content(soup, "product:price:currency")
            if currency:
                result["currency"] = currency

        if not result["rating"]:
            rating = meta_content(soup, "ratingValue")
            if rating:
                result["rating"] = rating
                result["field_sources"]["rating"] = "Page metadata"

        # Specification tables.
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = row.find_all(["th", "td"])

                if len(cells) < 2:
                    continue

                key = clean(cells[0].get_text(" ", strip=True), 120)
                value = clean(cells[1].get_text(" ", strip=True), 400)

                if key and value and key.lower() not in {
                    "feature", "specification", "details"
                }:
                    result["specifications"].setdefault(key, value)

        # Specification lists and definition lists.
        for dl in soup.find_all("dl"):
            terms = dl.find_all("dt")
            for term in terms:
                value_tag = term.find_next_sibling("dd")
                if value_tag:
                    key = clean(term.get_text(" ", strip=True), 120)
                    value = clean(value_tag.get_text(" ", strip=True), 400)
                    if key and value:
                        result["specifications"].setdefault(key, value)

        if result["specifications"]:
            result["field_sources"]["specifications"] = (
                "Product page structured data or specification sections"
            )

        return result

    except Exception as exc:
        logger.warning("Product page extraction failed for %s: %s", url, exc)
        return result


# ---------------------------------------------------------
# PRODUCT SEARCH
# ---------------------------------------------------------

def _search_web(query: str, limit: int) -> list:
    if DDGS is None:
        return []

    found_results = []
    seen = set()

    search_queries = [
        f"{query} India official product specifications price",
        f"{query} India buy product details",
    ]

    try:
        with DDGS() as ddgs:
            for search_query in search_queries:
                try:
                    found = ddgs.text(
                        search_query,
                        region="in-en",
                        max_results=limit,
                    )
                except TypeError:
                    found = ddgs.text(
                        search_query,
                        max_results=limit,
                    )

                for item in found or []:
                    if not isinstance(item, dict):
                        continue

                    url = clean(item.get("href") or item.get("url"))

                    if not valid_url(url) or url in seen:
                        continue

                    seen.add(url)

                    found_results.append({
                        "title": clean(item.get("title"), 250),
                        "url": url,
                        "snippet": clean(
                            item.get("body") or item.get("snippet"),
                            900,
                        ),
                        "source": source_label(url),
                    })

                    if len(found_results) >= limit:
                        return found_results

    except Exception:
        logger.exception("AIRA product web search failed")

    return found_results


def _enrich_product(item: dict) -> dict:
    page = extract_page_data(item["url"])

    title = page.get("page_title") or item.get("title", "")
    description = page.get("description") or item.get("snippet", "")

    product = {
        **item,
        **page,
        "title": title,
        "name": title,
        "product_name": title,
        "description": description,
        "source_url": item["url"],
        "source": source_label(item["url"]),
        "website": source_label(item["url"]),
        "shopping_url": item["url"],
        "price_verified": bool(
            page.get("price") and page["field_sources"].get("price")
        ),
        "rating_verified": bool(
            page.get("rating") and page["field_sources"].get("rating")
        ),
        "image_verified": bool(page.get("image_url")),
        "specifications_verified": bool(page.get("specifications")),
        "availability_verified": bool(page.get("availability")),
        "variant_verified": bool(page.get("model")),
        "price_mentioned": page.get("price"),
    }

    product["verification"] = {
        "price": product["price_verified"],
        "rating": product["rating_verified"],
        "image": product["image_verified"],
        "specifications": product["specifications_verified"],
        "availability": product["availability_verified"],
        "model": product["variant_verified"],
    }

    return product


def search_products_india(
    question: str,
    language: str = "English",
    max_results: int = 8,
) -> dict:
    """
    Main function used by universal_product_pipeline.py.
    Returns a dictionary containing results and product details.
    """

    interpretation = understand_product_request(question, language)

    query = interpretation.get("search_query") or clean(question)

    if DDGS is None:
        return {
            "status": "unavailable",
            "query": query,
            "request": interpretation,
            "results": [],
            "products": [],
            "result_count": 0,
            "message": "Install the DDGS package: python -m pip install ddgs",
        }

    try:
        limit = max(1, min(int(max_results), MAX_RESULTS))
    except (TypeError, ValueError):
        limit = 8

    raw_results = _search_web(query, limit)

    if not raw_results:
        return {
            "status": "empty",
            "query": query,
            "market": "India",
            "request": interpretation,
            "results": [],
            "products": [],
            "result_count": 0,
            "message": "No matching product pages were found. Please try another search.",
        }

    products = []

    # Fetch product pages concurrently to reduce waiting time.
    with ThreadPoolExecutor(max_workers=MAX_PAGE_WORKERS) as executor:
        futures = {
            executor.submit(_enrich_product, item): item
            for item in raw_results
        }

        for future in as_completed(futures):
            try:
                products.append(future.result())
            except Exception:
                logger.exception("Could not process a product result")

    # Keep search-result order.
    order = {item["url"]: index for index, item in enumerate(raw_results)}
    products.sort(key=lambda p: order.get(p.get("url"), 999))

    return {
        "status": "ok" if products else "empty",
        "query": query,
        "market": "India",
        "request": interpretation,
        "results": products,
        "products": products,
        "result_count": len(products),
        "message": (
            "Product results retrieved. Product details, prices, "
            "ratings and images are shown only when extracted from "
            "the source page. Some websites block automated access, "
            "so unavailable fields may be blank."
            if products
            else "No product details could be retrieved."
        ),
    }


# ---------------------------------------------------------
# FORMATTING
# ---------------------------------------------------------

def format_product_results(
    data: dict,
    language: str = "English",
) -> str:

    results = data.get("results") or data.get("products") or []

    if not results:
        return data.get(
            "message",
            "AIRA could not find matching product information.",
        )

    lines = [
        "AIRA — UNIVERSAL PRODUCT INTELLIGENCE",
        f"Search: {data.get('query', '')}",
        "",
    ]

    for index, product in enumerate(results, 1):
        lines.extend([
            f"{index}. {product.get('title') or 'Product'}",
            f"Brand: {product.get('brand') or 'Not available'}",
            f"Model: {product.get('model') or 'Not available'}",
            (
                f"Price: {product.get('currency') or ''} "
                f"{product.get('price') or 'Not available'}"
            ),
            f"Price verified: {product.get('price_verified', False)}",
            f"Rating: {product.get('rating') or 'Not available'}",
            f"Availability: {product.get('availability') or 'Not available'}",
            f"Image: {product.get('image_url') or 'Not available'}",
            f"Shopping website: {product.get('source_url') or ''}",
            "Specifications:",
        ])

        specs = product.get("specifications") or {}

        if specs:
            for key, value in specs.items():
                lines.append(f"- {key}: {value}")
        else:
            lines.append("- Not available from the retrieved page.")

        lines.append("")

    lines.append(
        "Note: Prices, ratings and stock can change. "
        "Check the retailer's website before purchasing."
    )

    return "\n".join(lines)


def answer_product_question(
    question: str,
    language: str = "English",
) -> str:
    data = search_products_india(question, language=language)
    return format_product_results(data, language)


# ---------------------------------------------------------
# BACKWARD COMPATIBILITY
# ---------------------------------------------------------

def search_products(question: str, max_results: int = 8):
    return search_products_india(
        question,
        max_results=max_results,
    )


def format_product_answer(question, results):
    if isinstance(results, dict):
        return format_product_results(results)

    return format_product_results({
        "query": question,
        "results": results or [],
    })