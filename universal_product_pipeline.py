"""AIRA Universal Product Pipeline.

India-first product discovery with best-effort extraction from public product pages.
Search snippets are discovery evidence only. Retailer-page structured data is preferred;
claims are never silently promoted to verified facts.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

try:
    from .universal_product_assistant import search_products_india
except ImportError:
    from universal_product_assistant import search_products_india

try:
    import requests
    from bs4 import BeautifulSoup
except Exception:  # Keep discovery usable when optional extraction packages are absent.
    requests = None
    BeautifulSoup = None

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/123.0 Safari/537.36",
    "Accept-Language": "en-IN,en;q=0.9",
}


def _text(value: Any, limit: int = 700) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False)
    return re.sub(r"\s+", " ", str(value)).strip()[:limit]


def _number(value: Any) -> Optional[float]:
    if value is None:
        return None
    match = re.search(r"\d[\d,]*(?:\.\d+)?", str(value).replace("\u20b9", ""))
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _walk_jsonld(value: Any):
    if isinstance(value, list):
        for item in value:
            yield from _walk_jsonld(item)
    elif isinstance(value, dict):
        graph = value.get("@graph")
        if graph:
            yield from _walk_jsonld(graph)
        typ = value.get("@type", [])
        types = [typ] if isinstance(typ, str) else typ
        if any(str(t).lower() == "product" for t in types):
            yield value
        for key in ("mainEntity", "itemListElement", "item"):
            if key in value:
                yield from _walk_jsonld(value[key])


def _meta(soup, *keys) -> str:
    for key in keys:
        node = soup.find("meta", attrs={"property": key}) or soup.find("meta", attrs={"name": key})
        if node and node.get("content"):
            return _text(node["content"], 900)
    return ""


def _extract_page(url: str) -> Dict[str, Any]:
    """Extract public page data. A parsed value is marked as page-sourced, not guaranteed current."""
    empty = {"page_fetched": False, "page_data": False, "page_title": "", "brand": "",
             "model": "", "description": "", "price": None, "currency": "",
             "rating": None, "review_count": None, "image_url": None,
             "availability": "Not confirmed", "specifications": {}, "page_errors": []}
    if not requests or not BeautifulSoup or not url.startswith(("http://", "https://")):
        empty["page_errors"].append("requests/beautifulsoup4 unavailable or URL invalid")
        return empty
    host = (urlparse(url).hostname or "").lower()
    # Avoid fetching arbitrary local/private network addresses.
    if not host or host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        empty["page_errors"].append("URL host is not eligible for public-page extraction")
        return empty
    try:
        response = requests.get(url, headers=HEADERS, timeout=10, allow_redirects=True)
        if response.status_code >= 400:
            empty["page_errors"].append(f"HTTP {response.status_code}")
            return empty
        if "text/html" not in response.headers.get("Content-Type", "").lower():
            empty["page_errors"].append("URL did not return HTML")
            return empty
        soup = BeautifulSoup(response.text[:2_500_000], "html.parser")
        empty["page_fetched"] = True
        empty["page_title"] = _meta(soup, "og:title", "twitter:title") or _text(soup.title.string if soup.title else "", 220)
        empty["description"] = _meta(soup, "og:description", "description", "twitter:description")
        empty["image_url"] = _meta(soup, "og:image", "twitter:image") or None

        products = []
        for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
            raw = script.string or script.get_text()
            try:
                products.extend(_walk_jsonld(json.loads(raw)))
            except Exception:
                continue
        product = products[0] if products else {}
        if product:
            empty["page_data"] = True
            empty["page_title"] = _text(product.get("name") or empty["page_title"], 220)
            empty["description"] = _text(product.get("description") or empty["description"], 1200)
            brand = product.get("brand")
            empty["brand"] = _text(brand.get("name") if isinstance(brand, dict) else brand, 120)
            empty["model"] = _text(product.get("model") or product.get("mpn") or product.get("sku"), 120)
            image = product.get("image")
            if isinstance(image, list):
                image = image[0] if image else None
            if isinstance(image, dict):
                image = image.get("url")
            empty["image_url"] = _text(image, 900) or empty["image_url"]
            offers = product.get("offers") or {}
            if isinstance(offers, list):
                offers = offers[0] if offers else {}
            if isinstance(offers, dict):
                empty["price"] = _number(offers.get("price") or offers.get("lowPrice"))
                empty["currency"] = _text(offers.get("priceCurrency"), 8)
                avail = _text(offers.get("availability"), 120).lower()
                if "instock" in avail:
                    empty["availability"] = "In stock (page structured data)"
                elif "outofstock" in avail:
                    empty["availability"] = "Out of stock (page structured data)"
                elif avail:
                    empty["availability"] = avail
            rating = product.get("aggregateRating") or {}
            if isinstance(rating, dict):
                empty["rating"] = _number(rating.get("ratingValue"))
                empty["review_count"] = int(_number(rating.get("reviewCount") or rating.get("ratingCount")) or 0) or None
            specs = {}
            for prop in product.get("additionalProperty", []) or []:
                if isinstance(prop, dict):
                    name, val = _text(prop.get("name"), 100), _text(prop.get("value"), 250)
                    if name and val:
                        specs[name] = val
            empty["specifications"] = specs

        # Supplement JSON-LD with visible specification tables only; do not infer missing values.
        if not empty["specifications"]:
            specs = {}
            for row in soup.select("table tr")[:80]:
                cells = [_text(c.get_text(" ", strip=True), 180) for c in row.find_all(["th", "td"])]
                if len(cells) >= 2 and cells[0] and cells[1] and len(cells[0]) < 100:
                    specs[cells[0]] = cells[1]
            empty["specifications"] = specs
        return empty
    except Exception as exc:
        empty["page_errors"].append(_text(exc, 220))
        return empty


def _normalise_result(item: Dict[str, Any], index: int, fetch_pages: bool = True) -> Dict[str, Any]:
    title = _text(item.get("title") or item.get("name") or f"Product listing {index + 1}", 220)
    url = _text(item.get("url") or item.get("href"), 900)
    snippet = _text(item.get("snippet") or item.get("body"), 900)
    source = _text(item.get("source") or (urlparse(url).hostname if url else ""), 100)
    page = _extract_page(url) if fetch_pages and url else _extract_page("")

    page_title = page.get("page_title") or ""
    # Preserve search title when page title appears unrelated; retain page title separately.
    display_title = page_title if page.get("page_data") and page_title else title
    price = page.get("price")
    rating = page.get("rating")
    specs = page.get("specifications") or {}
    return {
        "title": display_title, "name": display_title, "product_name": display_title,
        "search_title": title,
        "brand": page.get("brand") or "", "model": page.get("model") or "",
        "category": "", "variant": "",
        "price": price, "displayed_price": (f"{page.get('currency') or 'INR'} {price:,.0f}" if price is not None else None),
        "price_mentioned": _text(item.get("price_mentioned"), 80) or None,
        "price_verified": False,
        "price_source": "retailer page structured data" if price is not None else None,
        "rating": rating, "rating_verified": False,
        "rating_source": "retailer page structured data" if rating is not None else None,
        "review_count": page.get("review_count"),
        "image_url": page.get("image_url"), "image_verified": False,
        "specifications": specs, "specs": specs, "specifications_verified": False,
        "description": page.get("description") or snippet, "snippet": snippet,
        "pros": [], "cons": [],
        "availability": page.get("availability") or "Not confirmed",
        "availability_verified": False, "variant_verified": False,
        "source": source or "Search result", "source_url": url, "url": url, "product_url": url,
        "page_fetched": page.get("page_fetched", False),
        "page_data_extracted": page.get("page_data", False),
        "page_errors": page.get("page_errors", []),
        "data_quality": "Retailer page data extracted; independently unverified" if page.get("page_data") else "Search listing only; product details unavailable",
    }


def _comparison_table(products: List[Dict[str, Any]]) -> Dict[str, Any]:
    rows = []
    fields = [("Brand", "brand"), ("Model", "model"), ("Price", "displayed_price"),
              ("Rating", "rating"), ("Review count", "review_count"),
              ("Availability", "availability"), ("Specifications", "specifications")]
    for label, key in fields:
        values = []
        for p in products:
            value = p.get(key)
            if key == "specifications" and isinstance(value, dict):
                value = "; ".join(f"{k}: {v}" for k, v in list(value.items())[:8]) or None
            values.append(_text(value, 350) if value not in (None, "", {}) else "Not found on source page")
        rows.append({"attribute": label, "values": values})
    return {"products": products, "columns": [p["title"] for p in products], "rows": rows}


def run_universal_product_pipeline(question: str, language: str = "English", max_results: int = 8,
                                   fetch_pages: bool = True) -> Dict[str, Any]:
    """Discover listings, extract available public page metadata, and return AIRA UI contract."""
    query = _text(question, 1500)
    if not query:
        return {"status": "no_results", "answer": "Please tell AIRA which product you want to research.",
                "products": [], "comparison": None, "evidence": [], "specifications": [], "search": {"results": []}}
    try:
        discovery = search_products_india(query, language=language, max_results=max(2, min(int(max_results), 12)))
    except Exception as exc:
        return {"status": "error", "answer": "AIRA could not retrieve product listings. Please try again.",
                "error": _text(exc, 300), "products": [], "comparison": None, "evidence": [],
                "specifications": [], "search": {"results": []}}
    raw = discovery.get("results", []) if isinstance(discovery, dict) else []
    products = []
    for i, item in enumerate(raw[:max_results]):
        if isinstance(item, dict):
            products.append(_normalise_result(item, i, fetch_pages=fetch_pages))
            time.sleep(0.15)  # modest pacing for retailer pages
    request_info = discovery.get("request", {}) if isinstance(discovery, dict) else {}
    market = discovery.get("market", "India") if isinstance(discovery, dict) else "India"
    if not products:
        message = _text(discovery.get("message") if isinstance(discovery, dict) else "", 350)
        return {"status": "no_results", "answer": "I couldn't find product listings. " + (message or "Try a more specific product name or model."),
                "query": query, "products": [], "comparison": None, "evidence": [],
                "specifications": request_info.get("specifications_to_check", []),
                "search": {"results": [], "request": request_info}, "shopping_mode": True}

    comparison_requested = bool(re.search(r"\b(compare|comparison|versus|vs\.?|difference between)\b", query, re.I))
    comparison = _comparison_table(products) if comparison_requested and len(products) >= 2 else None
    extracted = sum(1 for p in products if p.get("page_data_extracted"))
    answer_lines = [f"AIRA found {len(products)} product listing(s) for your request.",
                    f"AIRA extracted structured product information from {extracted} retailer page(s).",
                    "Retailer-page data can change and is not independently verified. Confirm the exact variant, final checkout price, warranty and stock with the seller.",
                    "A missing value means the source page did not expose that information to this extractor; it does not mean the product lacks that feature."]
    if request_info.get("requirements"):
        answer_lines.append("Your requirements: " + "; ".join(request_info["requirements"][:8]))
    if request_info.get("specifications_to_check"):
        answer_lines.append("Specifications to check: " + ", ".join(request_info["specifications_to_check"][:10]))
    return {"status": "success", "answer": "\n\n".join(answer_lines), "query": query, "language": language,
            "market": market, "products": products, "result_count": len(products), "shopping_mode": True,
            "comparison": comparison,
            "evidence": [{"title": p["title"], "snippet": p["snippet"], "source": p["source"], "url": p["url"],
                          "page_data_extracted": p["page_data_extracted"], "data_quality": p["data_quality"]} for p in products],
            "specifications": request_info.get("specifications_to_check", []),
            "search": {"status": discovery.get("status", "ok"), "query": discovery.get("query", query),
                       "results": products, "request": request_info, "message": discovery.get("message", "")}}