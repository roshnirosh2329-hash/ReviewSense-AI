"""
AIRA Background Processing
Runs customer questions in a background thread.

Response types:
- shopping
- comparison
- reviews
- brand
- general
"""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import logging

logger = logging.getLogger(__name__)

_EXECUTOR = ThreadPoolExecutor(
    max_workers=3,
    thread_name_prefix="aira-worker"
)


def _as_text(value, fallback="AIRA could not prepare an answer."):
    if isinstance(value, str):
        return value

    if isinstance(value, dict):
        return str(value.get("answer") or fallback)

    return str(value) if value is not None else fallback


def _run_answer(
    question,
    language="English",
    category="All",
    product_id="All",
    previous_context=None,
):
    question = str(question or "").strip()
    previous_context = previous_context or {}

    if not question:
        return {
            "status": "error",
            "response_type": "general",
            "answer": "Please enter a question.",
            "products": [],
        }

    try:
        # Identify the user's intent.
        from modules.aira_intent_router import route_aira_question

        route = route_aira_question(
            question=question,
            language=language,
            previous_context=previous_context,
        )

        if not isinstance(route, dict):
            route = {}

        response_type = route.get("response_type", "general")
        processed_question = route.get("query") or question

        # Product discovery and comparison.
        if response_type in ("shopping", "comparison", "brand"):

            from modules.universal_product_pipeline import (
                run_universal_product_pipeline,
            )

            result = run_universal_product_pipeline(
                question=processed_question,
                language=language,
                max_results=8,
            )

            if not isinstance(result, dict):
                result = {
                    "status": "error",
                    "answer": _as_text(result),
                    "products": [],
                }

            products = result.get("products", [])

            if not isinstance(products, list):
                products = []

            comparison = result.get("comparison")

            if response_type == "comparison" and len(products) < 2:
                answer = (
                    "I couldn't find at least two product listings "
                    "to compare. Please try the product names again."
                )
                result_status = (
                    "no_results" if not products
                    else "insufficient_products"
                )
            else:
                answer = _as_text(result.get("answer"))
                result_status = result.get("status", "success")

            return {
                "status": result_status,
                "response_type": response_type,
                "dashboard_title": route.get("dashboard_title", ""),
                "answer": answer,
                "query": processed_question,
                "language": language,
                "products": products,
                "result_count": len(products),
                "shopping_mode": bool(products),
                "comparison": comparison,
                "comparison_requested": response_type == "comparison",
                "evidence": result.get("evidence", []),
                "specifications": result.get("specifications", []),
                "search": result.get("search", {}),
                "context": {
                    "response_type": response_type,
                    "query": processed_question,
                    "products": products,
                },
            }

        # Customer review and general-answer processing.
        from modules.product_review_assistant import generate_answer

        answer_result = generate_answer(
            question=processed_question,
            category=category,
            product_id=product_id,
            language=language,
        )

        if isinstance(answer_result, dict):
            answer = _as_text(answer_result.get("answer"))
            products = answer_result.get("products", [])
            result_status = answer_result.get("status", "success")
        else:
            answer = _as_text(answer_result)
            products = []
            result_status = "success"

        if not isinstance(products, list):
            products = []

        return {
            "status": result_status,
            "response_type": response_type,
            "dashboard_title": route.get("dashboard_title", ""),
            "answer": answer,
            "query": processed_question,
            "language": language,
            "products": products,
            "result_count": len(products),
            "shopping_mode": False,
            "comparison": None,
            "context": {
                "response_type": response_type,
                "query": processed_question,
                "products": [],
            },
        }

    except Exception as error:
        logger.exception("AIRA background answer failed")

        return {
            "status": "error",
            "response_type": "general",
            "answer": (
                "AIRA could not complete your request. "
                "Please try again."
            ),
            "error": str(error),
            "products": [],
            "result_count": 0,
            "shopping_mode": False,
        }


def submit_answer(
    question,
    language="English",
    category="All",
    product_id="All",
    previous_context=None,
):
    """Submit an AIRA task and return its ID and Future."""

    question = str(question or "").strip()

    if not question:
        raise ValueError("Question cannot be empty.")

    task_id = str(uuid4())

    future = _EXECUTOR.submit(
        _run_answer,
        question,
        language,
        category,
        product_id,
        previous_context,
    )

    return {
        "task_id": task_id,
        "future": future,
    }


def get_answer_status(task):
    """Check whether an AIRA background task has completed."""

    if task is None:
        return {
            "status": "not_started",
            "answer": None,
        }

    if isinstance(task, dict):
        future = task.get("future")
    else:
        future = task

    if future is None or not hasattr(future, "done"):
        return {
            "status": "error",
            "answer": {
                "status": "error",
                "answer": "Invalid AIRA background task.",
                "products": [],
            },
        }

    if not future.done():
        return {
            "status": "processing",
            "answer": None,
        }

    try:
        return {
            "status": "completed",
            "answer": future.result(),
        }

    except Exception as error:
        logger.exception("Could not retrieve AIRA result")

        return {
            "status": "error",
            "answer": {
                "status": "error",
                "response_type": "general",
                "answer": "AIRA encountered an unexpected error.",
                "error": str(error),
                "products": [],
            },
        }
