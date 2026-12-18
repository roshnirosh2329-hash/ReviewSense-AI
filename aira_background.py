"""
AIRA Background Processing
ReviewSense AI

Save this file as:
modules/aira_background.py
"""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import importlib
import inspect
import traceback


# Run AI requests in the background
_executor = ThreadPoolExecutor(max_workers=3)

# Keep track of submitted tasks
_tasks = {}


def _import_module(module_names):
    """Import the first available module."""
    for module_name in module_names:
        try:
            return importlib.import_module(module_name)
        except ImportError:
            continue
    return None


def _call_supported(function, **kwargs):
    """Call a function using only arguments it supports."""
    try:
        signature = inspect.signature(function)

        if any(
            p.kind == inspect.Parameter.VAR_KEYWORD
            for p in signature.parameters.values()
        ):
            return function(**kwargs)

        accepted = {
            key: value
            for key, value in kwargs.items()
            if key in signature.parameters
        }

        return function(**accepted)

    except (TypeError, ValueError):
        return function(**kwargs)


def _detect_question_type(question, language="English"):
    """Identify the type of question."""

    router = _import_module([
        "modules.aira_intent_router",
        "aira_intent_router",
    ])

    if router:
        for function_name in [
            "route_aira_question",
            "detect_question_type",
            "classify_question",
        ]:
            function = getattr(router, function_name, None)

            if callable(function):
                try:
                    result = _call_supported(
                        function,
                        question=question,
                        query=question,
                        language=language,
                    )

                    if isinstance(result, dict):
                        return result

                    if isinstance(result, str):
                        return {"response_type": result}

                except Exception:
                    pass

    # Basic fallback routing
    text = question.lower()

    comparison_words = [
        "compare", "comparison", "versus", "vs",
        "difference between", "which is better",
    ]

    review_words = [
        "review", "customer feedback", "sentiment",
        "pros and cons", "positive", "negative",
        "battery life", "quality", "performance",
    ]

    shopping_words = [
        "buy", "price", "product", "recommend",
        "best phone", "best laptop", "search",
        "suggest", "shopping",
    ]

    if any(word in text for word in comparison_words):
        response_type = "comparison"
    elif any(word in text for word in review_words):
        response_type = "reviews"
    elif any(word in text for word in shopping_words):
        response_type = "shopping"
    else:
        response_type = "general"

    return {
        "response_type": response_type,
        "query": question,
        "dashboard_title": "AIRA Intelligence",
    }


def _run_product_pipeline(question, language="English"):
    """Try the available product intelligence modules."""

    module = _import_module([
        "modules.universal_product_intelligence",
        "universal_product_intelligence",
        "modules.universal_product_pipeline",
        "universal_product_pipeline",
    ])

    if module is None:
        return None

    function_names = [
        "run_universal_product_pipeline",
        "run_product_intelligence",
        "search_products_india",
        "get_product_recommendations",
    ]

    for function_name in function_names:
        function = getattr(module, function_name, None)

        if not callable(function):
            continue

        try:
            result = _call_supported(
                function,
                question=question,
                query=question,
                language=language,
                max_results=8,
            )

            if isinstance(result, dict):
                return result

            if isinstance(result, list):
                return {"products": result}

        except Exception:
            traceback.print_exc()

    return None


def _run_review_assistant(
    question,
    language="English",
    category="All",
    product_id="All",
):
    """Use the existing product review assistant."""

    module = _import_module([
        "modules.product_review_assistant",
        "product_review_assistant",
    ])

    if module is None:
        return None

    function = getattr(module, "generate_answer", None)

    if not callable(function):
        return None

    return _call_supported(
        function,
        question=question,
        category=category,
        product_id=product_id,
        language=language,
    )


def _run_answer(
    question,
    language="English",
    category="All",
    product_id="All",
):
    """Main AIRA answer-processing function."""

    question = str(question or "").strip()

    if not question:
        return {
            "status": "error",
            "answer": "Please enter or speak a question.",
            "products": [],
        }

    try:
        routing = _detect_question_type(question, language)

        response_type = routing.get(
            "response_type", "general"
        )

        products = []
        result = None

        # Shopping and comparison questions
        if response_type in [
            "shopping",
            "comparison",
            "brand",
            "product",
        ]:
            result = _run_product_pipeline(
                question,
                language,
            )

            if isinstance(result, dict):
                products = result.get(
                    "products",
                    result.get("results", []),
                ) or []

        # Review/general answer fallback
        if result is None or not isinstance(result, dict):
            result = _run_review_assistant(
                question=question,
                language=language,
                category=category,
                product_id=product_id,
            )

        # No compatible backend found
        if result is None:
            return {
                "status": "error",
                "response_type": response_type,
                "answer": (
                    "AIRA could not connect to its answer engine. "
                    "Please check your backend module files."
                ),
                "products": [],
            }

        # Normalize the response
        if isinstance(result, str):
            answer = result
            result_data = {}
        elif isinstance(result, dict):
            result_data = result

            answer = (
                result.get("answer")
                or result.get("response")
                or result.get("summary")
                or result.get("message")
                or "AIRA has completed your request."
            )

            products = result.get(
                "products",
                result.get("results", products),
            ) or []
        else:
            answer = str(result)
            result_data = {}

        return {
            **result_data,
            "status": "success",
            "response_type": response_type,
            "dashboard_title": routing.get(
                "dashboard_title",
                "AIRA Intelligence",
            ),
            "answer": str(answer),
            "products": products,
            "result_count": len(products),
            "shopping_mode": (
                response_type in [
                    "shopping",
                    "comparison",
                    "brand",
                    "product",
                ]
            ),
            "comparison": result_data.get(
                "comparison",
                {},
            ),
            "language": language,
        }

    except Exception as error:
        traceback.print_exc()

        return {
            "status": "error",
            "answer": (
                "AIRA encountered an error while processing "
                "your question: " + str(error)
            ),
            "products": [],
        }


def submit_answer(
    question,
    language="English",
    category="All",
    product_id="All",
):
    """
    Submit a question without blocking the Streamlit interface.

    Returns:
        task_id, future
    """

    task_id = str(uuid4())

    future = _executor.submit(
        _run_answer,
        question,
        language,
        category,
        product_id,
    )

    _tasks[task_id] = future

    return task_id, future


def get_answer_status(task):
    """
    Check whether an answer has completed.

    Accepts either the Future returned by submit_answer()
    or the task ID.
    """

    try:
        if isinstance(task, str):
            future = _tasks.get(task)
        else:
            future = task

        if future is None:
            return {
                "status": "error",
                "answer": "AIRA task was not found.",
                "products": [],
            }

        if not future.done():
            return {
                "status": "processing",
                "answer": "",
                "products": [],
            }

        result = future.result()

        if not isinstance(result, dict):
            result = {
                "status": "success",
                "answer": str(result),
                "products": [],
            }

        if result.get("status") == "error":
            return {
                **result,
                "status": "error",
            }

        return {
            **result,
            "status": "completed",
        }

    except Exception as error:
        traceback.print_exc()

        return {
            "status": "error",
            "answer": "AIRA processing failed: " + str(error),
            "products": [],
        }
