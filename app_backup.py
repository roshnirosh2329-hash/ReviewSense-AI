import re
from datetime import datetime

import pandas as pd
import plotly.express as px
import streamlit as st
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer

# ==============================
# REVIEWSENSE AI DASHBOARD
# ==============================

st.set_page_config(
    page_title="ReviewSense AI",
    page_icon="🛍️",
    layout="wide"
)

# COLORS
CYAN = "#19D3E6"
PURPLE = "#9874FF"
GREEN = "#20D6A1"
RED = "#FF6685"
WHITE = "#F4F8FF"

# ==============================
# CUSTOM CSS
# ==============================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: Inter, sans-serif;
}

.stApp {
    background:
    radial-gradient(circle at 85% 8%, #12345a 0%, transparent 28%),
    radial-gradient(circle at 50% 75%, #24194b 0%, transparent 35%),
    linear-gradient(135deg, #061124, #0b1932 55%, #080e20);
    color: white;
}

[data-testid="stSidebar"] {
    background: linear-gradient(180deg,#081b34,#10152f);
    border-right: 1px solid #176080;
}

.block-container {
    padding-top: 1.7rem;
    max-width: 1500px;
}

h1, h2, h3 {
    color: white !important;
}

div[data-testid="stMetric"] {
    background: linear-gradient(145deg,#102d4e,#101f3b);
    border: 1px solid #197d9b;
    border-radius: 15px;
    padding: 16px;
    box-shadow: 0 0 20px #19d3e615;
}

.hero {
    padding: 28px 30px;
    border-radius: 22px;
    margin-bottom: 22px;
    border: 1px solid #25d9ed;
    background:
    radial-gradient(circle at 12% 20%,#19d3e655,transparent 36%),
    linear-gradient(120deg,#0d4169,#1d2b5b 58%,#462874);
    box-shadow: 0 0 32px #19d3e622;
}

.kicker {
    color: #8ef4ff;
    font-size: .75rem;
    font-weight: 800;
    letter-spacing: .18em;
}

.hero h1 {
    font-size: 3rem;
    font-weight: 800;
    margin: 8px 0;
}

.hero p {
    color: #d5e9ff;
    font-size: 1rem;
}

.tag {
    display: inline-block;
    padding: 5px 10px;
    margin: 5px;
    border-radius: 20px;
    background: #19d3e622;
    border: 1px solid #19d3e655;
    color: #9af4ff;
    font-size: .7rem;
    font-weight: 700;
}

.stButton>button,
.stDownloadButton>button {
    background: linear-gradient(100deg,#087fad,#6651c9);
    color: white;
    border: 1px solid #19d3e6;
    border-radius: 10px;
    font-weight: 700;
}

[data-testid="stDataFrame"] {
    border: 1px solid #31516d;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

# ==============================
# SENTIMENT ANALYZER
# ==============================

analyzer = SentimentIntensityAnalyzer()

def sentiment(text):
    score = analyzer.polarity_scores(str(text))["compound"]

    if score >= 0.05:
        label = "Positive"
    elif score <= -0.05:
        label = "Negative"
    else:
        label = "Neutral"

    return label, score

# ==============================
# ASPECT DETECTION
# ==============================

ASPECTS = {
    "Battery": ["battery", "charging", "charge", "drain"],
    "Camera": ["camera", "photo", "picture", "lens"],
    "Display": ["display", "screen", "brightness"],
    "Performance": ["performance", "fast", "slow", "processor", "lag"],
    "Price & Value": ["price", "value", "cost", "expensive", "cheap"],
    "Delivery": ["delivery", "shipping", "arrived", "packaging"],
    "Customer Support": ["support", "service", "help", "refund"],
    "Design & Build": ["design", "quality", "build", "material"],
    "Sound": ["sound", "audio", "bass", "noise", "earbud"]
}

def find_aspects(text):
    text = str(text).lower()

    found = [
        aspect
        for aspect, words in ASPECTS.items()
        if any(
            re.search(r"\b" + re.escape(word) + r"\b", text)
            for word in words
        )
    ]

    return found or ["General Feedback"]

# ==============================
# SAMPLE DATA
# ==============================

SAMPLE = [
    ("Mobile", "Excellent camera quality and amazing battery life", 5, "2026-01-10"),
    ("Mobile", "Battery drains very quickly", 2, "2026-01-12"),
    ("Mobile", "Beautiful display and fast performance", 5, "2026-01-15"),
    ("Laptop", "Very poor battery backup", 2, "2026-01-18"),
    ("Laptop", "Excellent performance and display", 5, "2026-02-02"),
    ("Laptop", "Keyboard quality is disappointing", 2, "2026-02-05"),
    ("Headphones", "Amazing sound quality and comfortable design", 5, "2026-02-08"),
    ("Headphones", "Sound quality is poor", 1, "2026-02-11"),
    ("Headphones", "Fast delivery and excellent packaging", 4, "2026-02-15"),
    ("Mobile", "Average product and average performance", 3, "2026-03-01"),
    ("Laptop", "Great value for money", 5, "2026-03-05"),
    ("Headphones", "Battery life is not good", 2, "2026-03-10")
]

def prepare_data(raw):
    raw = raw.copy()
    raw.columns = [
        str(c).strip().lower().replace(" ", "_")
        for c in raw.columns
    ]

    review_col = next(
        (c for c in ["review", "text", "comment", "content", "review_text"]
         if c in raw.columns),
        None
    )

    if review_col is None:
        raise ValueError("CSV must contain a review or text column.")

    product_col = next(
        (c for c in ["product", "product_name", "item", "name"]
         if c in raw.columns),
        None
    )

    rating_col = next(
        (c for c in ["rating", "stars", "score"]
         if c in raw.columns),
        None
    )

    date_col = next(
        (c for c in ["date", "review_date", "created_at"]
         if c in raw.columns),
        None
    )

    df = pd.DataFrame()

    df["Review"] = raw[review_col].fillna("").astype(str)
    df = df[df["Review"].str.strip() != ""].copy()

    if product_col:
        df["Product"] = raw.loc[df.index, product_col].fillna("Unknown").astype(str)
    else:
        df["Product"] = "Unknown Product"

    if rating_col:
        df["Rating"] = pd.to_numeric(
            raw.loc[df.index, rating_col], errors="coerce"
        )
    else:
        df["Rating"] = pd.NA

    if date_col:
        df["Date"] = pd.to_datetime(
            raw.loc[df.index, date_col], errors="coerce"
        )
    else:
        df["Date"] = pd.NaT

    results = df["Review"].apply(sentiment)

    df["Sentiment"] = results.apply(lambda x: x[0])
    df["Sentiment Score"] = results.apply(lambda x: x[1])
    df["Aspects"] = df["Review"].apply(find_aspects)

    return df.reset_index(drop=True)

# ==============================
# CHART STYLE
# ==============================

def chart_style(fig):
    fig.update_layout(
        height=350,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=WHITE),
        margin=dict(l=10, r=10, t=35, b=10)
    )

    fig.update_xaxes(showgrid=False)
    fig.update_yaxes(
        gridcolor="rgba(160,190,220,.12)"
    )

    return fig

# ==============================
# SIDEBAR
# ==============================

with st.sidebar:

    st.markdown("## 💎 ReviewSense AI")
    st.caption("PRODUCT INTELLIGENCE PLATFORM")

    st.markdown("---")

    page = st.radio(
        "NAVIGATION",
        [
            "Analytics Overview",
            "Customer Reviews",
            "Aspect Intelligence",
            "Category Comparison",
            "Reports & Downloads"
        ]
    )

    st.markdown("---")

    upload = st.file_uploader(
        "Upload Reviews CSV",
        type=["csv"]
    )

    demo = st.toggle(
        "Use sample data",
        value=upload is None
    )

# ==============================
# LOAD DATA
# ==============================

try:

    if upload is not None:
        raw = pd.read_csv(upload)
        source = upload.name

    elif demo:
        raw = pd.DataFrame(
            SAMPLE,
            columns=[
                "product_name",
                "review",
                "rating",
                "date"
            ]
        )
        source = "Sample Data"

    else:
        raw = pd.DataFrame(columns=["review"])
        source = "No data"

    df = prepare_data(raw) if not raw.empty else pd.DataFrame()

except Exception as error:
    st.error(f"CSV Error: {error}")
    st.stop()

# ==============================
# HERO SECTION
# ==============================

st.markdown("""
<div class="hero">
    <div class="kicker">✦ AI-POWERED PRODUCT INTELLIGENCE</div>
    <h1>Review Intelligence</h1>
    <p>
        Transform customer reviews into meaningful product insights.
        Discover what customers love, dislike and expect.
    </p>
    <span class="tag">SENTIMENT ANALYSIS</span>
    <span class="tag">ASPECT INTELLIGENCE</span>
    <span class="tag">PRODUCT INSIGHTS</span>
</div>
""", unsafe_allow_html=True)

if df.empty:
    st.info("Upload a CSV or enable sample data.")
    st.stop()

# ==============================
# FILTERS
# ==============================

with st.expander("🔎 Dashboard Filters", expanded=True):

    c1, c2, c3 = st.columns(3)

    products = sorted(df["Product"].unique())

    selected_products = c1.multiselect(
        "Products",
        products,
        default=products
    )

    selected_sentiments = c2.multiselect(
        "Sentiment",
        ["Positive", "Neutral", "Negative"],
        default=["Positive", "Neutral", "Negative"]
    )

    dates = df["Date"].dropna()

    if not dates.empty:
        date_range = c3.date_input(
            "Date Range",
            value=(dates.min().date(), dates.max().date())
        )
    else:
        date_range = None

filtered = df[
    df["Product"].isin(selected_products)
    & df["Sentiment"].isin(selected_sentiments)
].copy()

if date_range and len(date_range) == 2:
    start, end = date_range
    has_date = filtered["Date"].notna()

    filtered = filtered[
        ~has_date |
        (
            (filtered["Date"].dt.date >= start)
            & (filtered["Date"].dt.date <= end)
        )
    ]

if filtered.empty:
    st.warning("No reviews match the selected filters.")
    st.stop()

total = len(filtered)

pos = int((filtered["Sentiment"] == "Positive").sum())
neu = int((filtered["Sentiment"] == "Neutral").sum())
neg = int((filtered["Sentiment"] == "Negative").sum())

avg = filtered["Rating"].dropna().mean()
pos_rate = pos / total * 100

# ==============================
# ANALYTICS OVERVIEW
# ==============================

if page == "Analytics Overview":

    st.subheader("Performance Overview")

    a, b, c, d = st.columns(4)

    a.metric("Total Reviews", total)
    b.metric("Positive Sentiment", f"{pos_rate:.1f}%")
    c.metric("Negative Reviews", neg)
    d.metric(
        "Average Rating",
        f"{avg:.2f}/5" if pd.notna(avg) else "N/A"
    )

    left, right = st.columns(2)

    with left:

        st.markdown("### Sentiment Distribution")

        counts = (
            filtered["Sentiment"]
            .value_counts()
            .reindex(
                ["Positive", "Neutral", "Negative"],
                fill_value=0
            )
            .rename_axis("Sentiment")
            .reset_index(name="Reviews")
        )

        fig = px.pie(
            counts,
            names="Sentiment",
            values="Reviews",
            hole=0.6,
            color="Sentiment",
            color_discrete_map={
                "Positive": GREEN,
                "Neutral": PURPLE,
                "Negative": RED
            }
        )

        fig.update_traces(
            textinfo="percent+label"
        )

        st.plotly_chart(
            chart_style(fig),
            use_container_width=True
        )

    with right:

        st.markdown("### Sentiment Summary")

        for label, count, color in [
            ("Positive", pos, GREEN),
            ("Neutral", neu, PURPLE),
            ("Negative", neg, RED)
        ]:

            percentage = count / total * 100

            st.markdown(
                f"""
                <div style="margin:18px 0;color:white">
                    <b>{label}</b>
                    <span style="float:right">
                        {count} ({percentage:.1f}%)
                    </span>
                    <div style="height:9px;background:#1a3453;
                    border-radius:9px;margin-top:7px">
                        <div style="height:9px;width:{percentage}%;
                        background:{color};border-radius:9px">
                        </div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True
            )

    st.markdown("### Sentiment Trend Over Time")

    trend_data = filtered.dropna(subset=["Date"]).copy()

    if not trend_data.empty:

        trend_data["Month"] = (
            trend_data["Date"]
            .dt.to_period("M")
            .astype(str)
        )

        trend = (
            trend_data.groupby(["Month", "Sentiment"])
            .size()
            .reset_index(name="Reviews")
        )

        fig = px.line(
            trend,
            x="Month",
            y="Reviews",
            color="Sentiment",
            markers=True,
            color_discrete_map={
                "Positive": GREEN,
                "Neutral": PURPLE,
                "Negative": RED
            }
        )

        st.plotly_chart(
            chart_style(fig),
            use_container_width=True
        )

    else:
        st.info("Add dates to your CSV to view sentiment trends.")

    st.markdown("### Latest Customer Reviews")

    latest = filtered.sort_values(
        "Date",
        ascending=False,
        na_position="last"
    )

    st.dataframe(
        latest[
            ["Product", "Review", "Sentiment", "Rating", "Date"]
        ].head(10),
        use_container_width=True,
        hide_index=True
    )

# ==============================
# CUSTOMER REVIEWS
# ==============================

elif page == "Customer Reviews":

    st.subheader("Customer Review Explorer")

    search = st.text_input(
        "Search Reviews",
        placeholder="Search battery, camera, delivery..."
    )

    choice = st.selectbox(
        "Sentiment",
        ["All", "Positive", "Neutral", "Negative"]
    )

    view = filtered.copy()

    if search:
        view = view[
            view["Review"].str.contains(
                search,
                case=False,
                na=False
            )
        ]

    if choice != "All":
        view = view[
            view["Sentiment"] == choice
        ]

    st.caption(f"{len(view)} matching reviews")

    st.dataframe(
        view[
            [
                "Product",
                "Review",
                "Sentiment",
                "Sentiment Score",
                "Rating",
                "Date"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

# ==============================
# ASPECT INTELLIGENCE
# ==============================

elif page == "Aspect Intelligence":

    st.subheader("Customer Aspect Intelligence")

    rows = []

    for _, row in filtered.iterrows():

        for aspect in row["Aspects"]:

            rows.append({
                "Aspect": aspect,
                "Sentiment": row["Sentiment"],
                "Product": row["Product"]
            })

    aspect_df = pd.DataFrame(rows)

    if not aspect_df.empty:

        aspect_counts = (
            aspect_df.groupby(["Aspect", "Sentiment"])
            .size()
            .reset_index(name="Count")
        )

        fig = px.bar(
            aspect_counts,
            x="Aspect",
            y="Count",
            color="Sentiment",
            barmode="group",
            color_discrete_map={
                "Positive": GREEN,
                "Neutral": PURPLE,
                "Negative": RED
            }
        )

        fig.update_layout(
            xaxis_tickangle=-25
        )

        st.plotly_chart(
            chart_style(fig),
            use_container_width=True
        )

        summary = (
            aspect_df.groupby(["Aspect", "Sentiment"])
            .size()
            .unstack(fill_value=0)
        )

        for s in ["Positive", "Neutral", "Negative"]:
            if s not in summary.columns:
                summary[s] = 0

        summary["Total Mentions"] = (
            summary[["Positive", "Neutral", "Negative"]]
            .sum(axis=1)
        )

        st.markdown("### Aspect Breakdown")

        st.dataframe(
            summary.sort_values(
                "Total Mentions",
                ascending=False
            ),
            use_container_width=True
        )

        worst = summary["Negative"].idxmax()

        st.info(
            f"Improvement opportunity: {worst} has the most negative mentions."
        )

    else:
        st.info("No aspects detected.")

# ==============================
# CATEGORY COMPARISON
# ==============================

elif page == "Category Comparison":

    st.subheader("Product Comparison")

    summary = filtered.groupby("Product").agg(
        Reviews=("Review", "count"),
        Positive=("Sentiment", lambda x: (x == "Positive").sum()),
        Negative=("Sentiment", lambda x: (x == "Negative").sum()),
        Average_Rating=("Rating", "mean")
    ).reset_index()

    summary["Positive Rate (%)"] = (
        summary["Positive"] / summary["Reviews"] * 100
    ).round(1)

    summary["Negative Rate (%)"] = (
        summary["Negative"] / summary["Reviews"] * 100
    ).round(1)

    left, right = st.columns(2)

    with left:

        fig = px.bar(
            summary,
            x="Product",
            y="Positive Rate (%)",
            color="Product",
            color_discrete_sequence=[CYAN, PURPLE, GREEN]
        )

        st.plotly_chart(
            chart_style(fig),
            use_container_width=True
        )

    with right:

        fig = px.bar(
            summary,
            x="Product",
            y="Negative Rate (%)",
            color="Product",
            color_discrete_sequence=[RED, PURPLE, CYAN]
        )

        st.plotly_chart(
            chart_style(fig),
            use_container_width=True
        )

    st.dataframe(
        summary,
        use_container_width=True,
        hide_index=True
    )

# ==============================
# REPORTS AND DOWNLOADS
# ==============================

elif page == "Reports & Downloads":

    st.subheader("Reports & Downloads")

    export = filtered.copy()

    export["Aspects"] = export["Aspects"].apply(
        lambda x: ", ".join(x)
    )

    st.download_button(
        "⬇ Download Analyzed Reviews CSV",
        export.to_csv(index=False).encode("utf-8"),
        file_name="reviewsense_analysis.csv",
        mime="text/csv"
    )

    summary_text = f"""
ReviewSense AI Report

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}

Total Reviews: {total}

Positive Reviews: {pos}
Neutral Reviews: {neu}
Negative Reviews: {neg}

Positive Sentiment: {pos_rate:.1f}%

Average Rating: {avg:.2f}/5
"""

    st.download_button(
        "⬇ Download Summary Report",
        summary_text,
        file_name="reviewsense_report.txt",
        mime="text/plain"
    )

st.markdown("---")

st.markdown(
    "<div style='text-align:center;color:#829ab7'>"
    "ReviewSense AI | Product Intelligence Dashboard"
    "</div>",
    unsafe_allow_html=True
)