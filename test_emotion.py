from .emotion_detection import detect_emotion

reviews = [
    "I absolutely love this product!",
    "I am extremely angry about the service.",
    "I am disappointed with the quality.",
    "Wow! This is amazing!",
    "The product arrived yesterday."
]

for review in reviews:

    emotion, confidence = detect_emotion(review)

    print("Review:", review)
    print("Emotion:", emotion)
    print("Confidence:", confidence)
    print("-------------------------")