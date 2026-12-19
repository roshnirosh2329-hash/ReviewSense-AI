import torch
import streamlit as st

from transformers import (
    AutoTokenizer,
    AutoModelForSeq2SeqLM,
    pipeline
)

# Pretrained summarisation model
MODEL_NAME = "sshleifer/distilbart-cnn-12-6"


# Load the model only once
@st.cache_resource(show_spinner="Loading AI summarization model...")
def load_summarizer():

    device = 0 if torch.cuda.is_available() else -1

    tokenizer = AutoTokenizer.from_pretrained(
        MODEL_NAME
    )

    model = AutoModelForSeq2SeqLM.from_pretrained(
        MODEL_NAME
    )

    summarizer = pipeline(
        "summarization",
        model=model,
        tokenizer=tokenizer,
        device=device
    )

    return summarizer, tokenizer


# Split large text into manageable token chunks
def split_text(text, tokenizer, chunk_size=850):

    token_ids = tokenizer.encode(
        text,
        add_special_tokens=False
    )

    chunks = []

    for i in range(0, len(token_ids), chunk_size):

        chunk_ids = token_ids[i:i + chunk_size]

        chunk = tokenizer.decode(
            chunk_ids,
            skip_special_tokens=True
        )

        if chunk.strip():
            chunks.append(chunk)

    return chunks


# Generate summary for one text
def generate_summary(text):

    if not text or not text.strip():
        return "No reviews available for summarization."

    summarizer, tokenizer = load_summarizer()

    chunks = split_text(text, tokenizer)

    summaries = []

    for chunk in chunks:

        result = summarizer(
            chunk,
            max_length=120,
            min_length=20,
            do_sample=False,
            truncation=True
        )

        summaries.append(
            result[0]["summary_text"]
        )

    # Combine summaries
    combined_summary = " ".join(summaries)

    # If multiple chunks exist, summarize again
    if len(summaries) > 1:

        result = summarizer(
            combined_summary,
            max_length=150,
            min_length=30,
            do_sample=False,
            truncation=True
        )

        combined_summary = result[0]["summary_text"]

    return combined_summary


# Generate different customer insights
def summarize_customer_reviews(df):

    if df.empty:
        return None

    reviews = df["cleaned_review"].dropna().astype(str)

    all_reviews = " ".join(
        reviews[reviews.str.strip() != ""]
    )

    positive_reviews = " ".join(
        df.loc[
            df["sentiment"] == "Positive",
            "cleaned_review"
        ].dropna().astype(str)
    )

    negative_reviews = " ".join(
        df.loc[
            df["sentiment"] == "Negative",
            "cleaned_review"
        ].dropna().astype(str)
    )

    results = {}

    results["overall"] = generate_summary(
        all_reviews
    )

    results["positive"] = generate_summary(
        positive_reviews
    )

    results["negative"] = generate_summary(
        negative_reviews
    )

    return results