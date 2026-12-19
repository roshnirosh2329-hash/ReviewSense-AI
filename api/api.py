from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("aira")

app = FastAPI(
    title="AIRA - ReviewSense AI API",
    description="Universal multilingual product intelligence assistant",
    version="1.0.0",
)
@app.get("/health")
def health():
    return {
        "status": "healthy",
        "message": "AIRA API is running successfully"
    }

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=3000)
    language: str = "English"
    previous_context: Optional[dict] = None


@app.get("/")
def home():
    return {
        "application": "AIRA",
        "status": "online",
        "message": "Welcome to AIRA API",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "AIRA API",
    }


@app.post("/chat")
def chat(request: ChatRequest):
    question = request.question.strip()
    language = request.language or "English"

    if not question:
        return {
            "status": "error",
            "answer": "Please enter a question.",
        }

    try:
        from modules.aira_intent_router import route_aira_question

        route = route_aira_question(
            question,
            language,
            request.previous_context or {},
        )

        response_type = route["response_type"]

        if response_type in ("shopping", "comparison"):
            from modules.universal_product_intelligence import (
                run_product_intelligence,
            )

            result = run_product_intelligence(
                route["query"],
                language=language,
                max_results=8,
            )

            return {
                "status": result.get("status", "success"),
                "answer": result.get("answer", ""),
                "response_type": result.get(
                    "response_type", response_type
                ),
                "dashboard_title": route["dashboard_title"],
                "language": language,
                "products": result.get("products", []),
                "comparison": result.get("comparison"),
                "context": {
                    "response_type": response_type,
                    "query": question,
                    "products": result.get("products", []),
                },
            }

        from modules.product_review_assistant import generate_answer

        result = generate_answer(
            question=question,
            category="All",
            product_id="All",
            language=language,
        )

        answer = (
            result.get("answer", str(result))
            if isinstance(result, dict)
            else str(result)
        )

        return {
            "status": "success",
            "answer": answer,
            "response_type": response_type,
            "dashboard_title": route["dashboard_title"],
            "language": language,
            "products": [],
            "comparison": None,
            "context": {
                "response_type": response_type,
                "query": question,
            },
        }

    except Exception as error:
        logger.exception("AIRA API error")

        return {
            "status": "error",
            "answer": (
                "AIRA encountered an error while processing "
                "your request. Please try again."
            ),
            "response_type": "general",
            "dashboard_title": "AIRA's Answer",
            "language": language,
            "products": [],
            "error": str(error),
        }