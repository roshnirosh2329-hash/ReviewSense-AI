from modules.review_summarizer import generate_summary

reviews = """
The camera quality is excellent.
The battery backup is very poor.
The phone looks beautiful.
The battery drains very quickly.
The performance is excellent.
The delivery was delayed.
The display quality is amazing.
The product design is attractive.
The charging speed is slow.
"""

print("Generating AI Summary...\n")

summary = generate_summary(reviews)

print("AI GENERATED SUMMARY:")
print(summary)