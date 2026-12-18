import pandas as pd
import streamlit as st
from transformers import pipeline

MODEL_NAME = "j-hartmann/emotion-english-distilroberta-base"


@st.cache_resource
def load_emotion_model():

    classifier = pipeline(
        "text-classification",
        model=MODEL_NAME,
        top_k=1
    )

    return classifier


def detect_emotion(text):

    if pd.isna(text) or not str(text).strip():
        return "Neutral", 0.0

    try:
        classifier = load_emotion_model()

        result = classifier(
            str(text)[:512],
            truncation=True
        )

        prediction = result[0][0]

        emotion = prediction["label"]
        confidence = prediction["score"]

        return emotion.capitalize(), round(confidence, 4)

    except Exception as error:

        print("Emotion detection error:", error)

        return "Unknown", 0.0


def analyse_emotions(df, review_column="review"):

    df = df.copy()

    results = df[review_column].apply(
        detect_emotion
    )

    df["emotion"] = results.apply(
        lambda x: x[0]
    )

    df["emotion_confidence"] = results.apply(
        lambda x: x[1]
    )

    return df