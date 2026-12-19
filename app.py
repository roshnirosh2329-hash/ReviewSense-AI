from pathlib import Path
import base64
from io import BytesIO
import time

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from modules.aira_background import submit_answer, get_answer_status

st.set_page_config(
    page_title="ReviewSense AI",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data" / "processed"

AIRA_INPUT = components.declare_component(
    "aira_input",
    path=str(BASE_DIR / "aira_input" / "frontend")
)

for key, default in {
    "aira_task": None,
    "aira_language": "English",
    "aira_answer": "",
    "aira_answer_id": 0,
    "aira_last_request_id": "",
    "aira_products": [],
    "aira_shopping_mode": False,
    "page": "Analytics Overview",
}.items():
    if key not in st.session_state:
        st.session_state[key] = default


# -------------------- DESIGN --------------------

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

:root {
    --gold: #ffd36b;
    --cyan: #22dfff;
    --purple: #9b5cff;
    --pink: #f34bd7;
    --green: #19e6b3;
}

html, body, [class*="css"] {
    font-family: Inter, "Segoe UI", sans-serif;
}

.stApp {
    color: #f8f8ff;
    background:
        radial-gradient(ellipse at 8% 5%, #007dff33, transparent 32%),
        radial-gradient(ellipse at 95% 12%, #8537ff30, transparent 34%),
        linear-gradient(145deg, #05091d, #0a1030 54%, #12092d);
}

[data-testid="stHeader"] {
    background: #04071955;
}

.block-container {
    max-width: 1700px;
    padding-top: 1.1rem;
    padding-bottom: 3rem;
}

section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #07132f, #11113a 58%, #1a0c38);
    border-right: 1px solid #ffd36b66;
}

section[data-testid="stSidebar"] > div {
    padding-top: 1.35rem;
}

h1, h2, h3, h4, p, label, span {
    color: #f8f8ff;
}

h1 {
    font-weight: 900 !important;
    letter-spacing: -1.1px;
}

[data-testid="stMetric"] {
    background: linear-gradient(145deg, #142b5bf5, #2a1453f5);
    border: 1px solid #ffd36bbb;
    border-radius: 21px;
    padding: 19px 18px;
    min-height: 122px;
    box-shadow: 0 0 17px #ffc14822, 0 0 26px #6448ff20;
}

[data-testid="stMetricLabel"] {
    color: #e7e9f8 !important;
    font-weight: 650;
}

[data-testid="stMetricValue"] {
    color: #fff !important;
    font-weight: 900;
}

[data-testid="stButton"] > button {
    background: linear-gradient(110deg, #183f7cee, #4d237aee);
    border: 1px solid #ffd36bbb;
    border-radius: 14px;
    color: white !important;
    font-weight: 750;
    min-height: 46px;
    transition: .22s;
}

[data-testid="stButton"] > button:hover {
    border-color: #ffe9a6;
    box-shadow: 0 0 18px #ffcd5c88;
    transform: translateY(-2px);
}

[data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stTextInput"] input {
    background: #101a3c !important;
    color: white !important;
    border: 1px solid #ffd36b77 !important;
    border-radius: 12px !important;
}

hr {
    border-color: #ffd36b44;
}

.brand-mark {
    width: 54px;
    height: 54px;
    border-radius: 17px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, #ffd36b, #9c5cff 70%);
    font-size: 1.85rem;
    box-shadow: 0 0 22px #ffd36b77;
}

.brand-title {
    font-size: 1.27rem;
    font-weight: 900;
}

.brand-sub {
    font-size: .7rem;
    font-weight: 850;
    letter-spacing: 1.5px;
    color: #e7d6a4;
}

.side-label {
    font-size: .78rem;
    font-weight: 850;
    letter-spacing: 1.8px;
    color: #f0d89b;
}

.hero {
    position: relative;
    overflow: hidden;
    display: flex;
    align-items: center;
    gap: 24px;
    min-height: 345px;
    padding: 32px 38px;
    border-radius: 30px;
    background:
        radial-gradient(circle at 83% 45%, #ffcd5c2e, transparent 26%),
        linear-gradient(112deg, #0071a99e, #141b5ff5 48%, #53146fe0);
    border: 1.7px solid #ffd36b;
    box-shadow: 0 0 17px #ffcd5c70, 0 0 40px #7644ff3d;
}

.hero-copy {
    flex: 1;
    position: relative;
    z-index: 2;
}

.hero-kicker {
    font-size: .88rem;
    font-weight: 850;
    letter-spacing: 2px;
    color: #ffe8ad;
}

.hero-copy h1 {
    font-size: clamp(2.45rem, 4vw, 4.2rem);
    line-height: 1.04;
    margin: 14px 0;
    color: white;
}

.hero-copy h1 span {
    color: #ffd36b;
}

.hero-copy p {
    font-size: 1.08rem;
    line-height: 1.65;
    color: #e6eaff;
}

.hero-tags {
    display: flex;
    gap: 11px;
    flex-wrap: wrap;
    margin-top: 22px;
}

.hero-tag {
    border: 1px solid #ffd36bdd;
    border-radius: 99px;
    padding: 10px 16px;
    font-size: .77rem;
    font-weight: 850;
    background: linear-gradient(110deg, #0c89b9a6, #653599bf);
}

.robot-stage {
    flex: 0 1 38%;
    min-width: 210px;
    min-height: 290px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.robot-img {
    width: min(100%, 350px);
    max-height: 315px;
    object-fit: contain;
    filter: drop-shadow(0 0 15px #ffd36b61);
    animation: float 4.2s ease-in-out infinite;
}

.robot-fallback {
    font-size: 7rem;
    animation: float 4s ease-in-out infinite;
}

@keyframes float {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-13px); }
}

.section-title {
    font-size: 1.34rem;
    font-weight: 850;
    margin: 8px 0 12px;
}

.muted {
    color: #cbd2e8;
    font-size: .92rem;
}

.rating-summary {
    padding: 21px 23px;
    border-radius: 22px;
    border: 1px solid #ffd36bcc;
    background: linear-gradient(135deg, #5b3e69bb, #111f71f0);
}

.rating-big {
    font-size: 2.7rem;
    font-weight: 900;
}

.rating-stars {
    color: #ffd166;
    font-size: 1.3rem;
    letter-spacing: 3px;
}

.status-pill {
    display: inline-block;
    padding: 8px 12px;
    border-radius: 99px;
    color: #baffeb;
    background: #00d0b129;
    border: 1px solid #19e6b3;
    font-weight: 700;
    font-size: .8rem;
}

[data-testid="stExpander"] {
    border: 1px solid #ffd36b66 !important;
    border-radius: 18px !important;
    background: #0d163894 !important;
}

[data-testid="stDataFrame"] {
    border: 1px solid #ffd36b4d;
    border-radius: 14px;
}

@media(max-width:850px) {
    .hero {
        flex-direction: column;
        align-items: flex-start;
        padding: 25px;
    }

    .robot-stage {
        width: 100%;
        min-height: 220px;
    }
}
</style>
""", unsafe_allow_html=True)


# -------------------- DATA HELPERS --------------------

@st.cache_data(show_spinner=False)
def load_csv(filename):
    path = DATA_DIR / filename
    if not path.exists():
        return pd.DataFrame()

    try:
        return pd.read_csv(path)
    except Exception:
        return pd.DataFrame()


def colname(df, names):
    lookup = {
        str(c).strip().lower().replace(" ", "_"): c
        for c in df.columns
    }

    for name in names:
        key = name.lower().replace(" ", "_")
        if key in lookup:
            return lookup[key]

    return None


def series(df, names, default=""):
    column = colname(df, names)

    if column is not None:
        return df[column].fillna(default).astype(str)

    return pd.Series(
        [default] * len(df),
        index=df.index,
        dtype="object"
    )


def standardize(df):
    result = pd.DataFrame(index=df.index)

    result["Review"] = series(
        df, ["review_text", "review", "text", "content"]
    )
    result["Title"] = series(df, ["title", "review_title"])
    result["Category"] = series(
        df,
        ["product_category", "category", "main_category"],
        "Unknown"
    )

    rating_col = colname(df, ["rating", "stars", "overall"])

    result["Rating"] = (
        pd.to_numeric(df[rating_col], errors="coerce")
        if rating_col is not None
        else float("nan")
    )

    date_col = colname(
        df, ["date", "review_date", "timestamp", "unix_review_time"]
    )

    if date_col is None:
        result["Date"] = pd.NaT
    elif pd.api.types.is_numeric_dtype(df[date_col]):
        raw = pd.to_numeric(df[date_col], errors="coerce")
        median = raw.dropna().median()
        unit = "ms" if pd.notna(median) and median > 10**11 else "s"

        result["Date"] = pd.to_datetime(
            raw, unit=unit, errors="coerce", utc=True
        ).dt.tz_convert(None)
    else:
        result["Date"] = pd.to_datetime(
            df[date_col], errors="coerce", utc=True
        ).dt.tz_convert(None)

    result["Sentiment"] = series(
        df,
        [
            "aspect_sentiment",
            "sentiment_label",
            "sentiment",
            "overall_sentiment",
            "label"
        ],
        "Unknown"
    ).str.title()

    result["Aspect"] = series(
        df,
        ["grouped_aspect", "aspect", "product_aspect", "aspect_category"],
        "General"
    )

    result["Product ID"] = series(
        df, ["product_id", "parent_asin", "asin"]
    )

    return result


def sentiment_counts(df):
    if df.empty:
        return {"Positive": 0, "Negative": 0, "Neutral": 0}

    values = df["Sentiment"].astype(str).str.lower()

    return {
        name: int(values.eq(name.lower()).sum())
        for name in ["Positive", "Negative", "Neutral"]
    }


def plot_theme(fig, height=340):
    fig.update_layout(
        height=height,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#FFF4FC", family="Inter, sans-serif"),
        margin=dict(l=15, r=22, t=35, b=18),
        legend=dict(font=dict(color="#F4F7FF"))
    )

    fig.update_xaxes(
        gridcolor="rgba(150,170,255,0.12)"
    )
    fig.update_yaxes(
        gridcolor="rgba(150,170,255,0.12)"
    )

    return fig


# -------------------- LOAD DATA --------------------

cleaned_raw = load_csv("cleaned_reviews.csv")
aspect_raw = load_csv("aspect_reviews.csv")
sentiment_raw = load_csv("enhanced_sentiment_results.csv")
category_aspect = load_csv("category_aspect_summary.csv")

reviews = standardize(cleaned_raw)
aspects = standardize(aspect_raw)
sentiments = standardize(sentiment_raw)

# Prepare original review lookup
original = cleaned_raw.copy().reset_index(drop=True)

if not original.empty:
    original["review_index"] = original.index

# Prepare aspect-level sentiment data
if (
    not sentiment_raw.empty
    and not original.empty
    and "review_index" in sentiment_raw.columns
):
    sentiment_source = sentiment_raw.copy()

    sentiment_source["review_index"] = pd.to_numeric(
        sentiment_source["review_index"],
        errors="coerce"
    )

    original_lookup = original.set_index("review_index")

    # Add original review fields only when they are missing
    field_mapping = {
        "review_text": "Review",
        "title": "Title",
        "product_category": "Category",
        "rating": "Rating",
        "review_date": "Date",
        "product_id": "Product ID"
    }

    aspect_data = pd.DataFrame(index=sentiment_source.index)

    for source_column, output_column in field_mapping.items():

        if source_column in sentiment_source.columns:
            values = sentiment_source[source_column]

        elif source_column in original_lookup.columns:
            values = sentiment_source["review_index"].map(
                original_lookup[source_column]
            )

        else:
            values = pd.Series(
                [None] * len(sentiment_source),
                index=sentiment_source.index
            )

        if output_column == "Rating":
            aspect_data[output_column] = pd.to_numeric(
                values, errors="coerce"
            )

        elif output_column == "Date":
            aspect_data[output_column] = pd.to_datetime(
                values, errors="coerce"
            )

        else:
            aspect_data[output_column] = (
                values.fillna("").astype(str)
            )

    # Aspect and sentiment labels
    aspect_column = (
        "grouped_aspect"
        if "grouped_aspect" in sentiment_source.columns
        else None
    )

    sentiment_column = (
        "aspect_sentiment"
        if "aspect_sentiment" in sentiment_source.columns
        else None
    )

    aspect_data["Aspect"] = (
        sentiment_source[aspect_column].fillna("General").astype(str)
        if aspect_column else "General"
    )

    aspect_data["Sentiment"] = (
        sentiment_source[sentiment_column].fillna("Unknown").astype(str).str.title()
        if sentiment_column else "Unknown"
    )

    # Map aspect sentiment records to review-level sentiment
    valid = sentiment_source.copy()

    if sentiment_column:
        valid = valid[
            valid[sentiment_column].astype(str).str.strip().str.lower().isin(
                ["positive", "negative", "neutral"]
            )
        ]

        if not valid.empty:
            review_sentiment = (
                valid.groupby("review_index")[sentiment_column]
                .agg(lambda values: values.astype(str).str.title().mode().iloc[0])
            )

            reviews["Sentiment"] = reviews.index.map(
                review_sentiment
            ).fillna("Unknown")
        else:
            reviews["Sentiment"] = "Unknown"

    else:
        reviews["Sentiment"] = "Unknown"

else:
    aspect_data = aspects.copy() if not aspects.empty else sentiments.copy()

# Normalize sentiment labels
for frame in [reviews, aspect_data]:
    if not frame.empty and "Sentiment" in frame.columns:
        frame["Sentiment"] = (
            frame["Sentiment"]
            .fillna("Unknown")
            .astype(str)
            .str.strip()
            .str.title()
        )

# Remove empty reviews
if not reviews.empty:
    reviews["Review"] = reviews["Review"].fillna("").astype(str)
    reviews = reviews[
        reviews["Review"].str.strip().ne("")
    ].copy()

if reviews.empty:
    st.error("No cleaned reviews found. Check cleaned_reviews.csv.")
    st.stop()

st.success(
    f"Loaded {len(reviews):,} reviews and "
    f"{len(aspect_data):,} aspect sentiment records."
)
# -------------------- SIDEBAR --------------------

PAGES = [
    ("⌂", "Analytics Overview"),
    ("▣", "Customer Reviews"),
    ("◇", "Aspect Intelligence"),
    ("▥", "Category Comparison"),
    ("◎", "AI Product Assistant"),
]

if st.session_state.page not in [item[1] for item in PAGES]:
    st.session_state.page = "Analytics Overview"

with st.sidebar:
    st.markdown(
        '<div style="display:flex;align-items:center;gap:11px">'
        '<div class="brand-mark">🛍️</div><div>'
        '<div class="brand-title">ReviewSense AI</div>'
        '<div class="brand-sub">PRODUCT INTELLIGENCE</div>'
        '</div></div><hr>'
        '<div class="side-label">NAVIGATION</div>',
        unsafe_allow_html=True
    )

    for symbol, item in PAGES:
        if st.button(
            f"{symbol}   {item}",
            key="nav_" + item,
            use_container_width=True,
            type=(
                "primary"
                if st.session_state.page == item
                else "secondary"
            )
        ):
            st.session_state.page = item
            st.rerun()

    st.markdown(
        '<hr><div class="side-label">DATA CONNECTION</div><br>'
        '<span class="status-pill">● Connected to processed datasets</span>',
        unsafe_allow_html=True
    )

    st.write(f"Cleaned reviews · **{len(reviews):,}**")
    st.write(f"Aspect records · **{len(aspect_data):,}**")
    st.write(f"Categories · **{reviews['Category'].nunique():,}**")

    st.markdown("<hr>", unsafe_allow_html=True)
    st.caption("ReviewSense AI · Product Review Intelligence")

page = st.session_state.page


# -------------------- SHARED FILTERS --------------------

with st.expander(
    "🔎 Dashboard filters",
    expanded=(page == "Analytics Overview")
):
    f1, f2, f3 = st.columns([1.25, 1.25, 1])

    categories = sorted(
        reviews["Category"].dropna().unique().tolist()
    )

    chosen_category = f1.selectbox(
        "Product categories",
        ["All categories"] + categories,
        key="categories_filter"
    )

    chosen_sentiment = f2.selectbox(
        "Aspect sentiment",
        ["All sentiments", "Positive", "Neutral", "Negative", "Unknown"],
        key="sentiments_filter"
    )

    search = f3.text_input(
        "Search reviews",
        placeholder="Search a keyword…",
        key="dashboard_search"
    )

    if chosen_category == "All categories":
        filtered = reviews.copy()
        filtered_aspects = aspect_data.copy()
    else:
        filtered = reviews[
            reviews["Category"] == chosen_category
        ].copy()

        filtered_aspects = (
            aspect_data[
                aspect_data["Category"] == chosen_category
            ].copy()
            if not aspect_data.empty
            else aspect_data.copy()
        )

    if chosen_sentiment != "All sentiments":
        filtered = filtered[
            filtered["Sentiment"].str.lower()
            == chosen_sentiment.lower()
        ].copy()

        if not filtered_aspects.empty:
            filtered_aspects = filtered_aspects[
                filtered_aspects["Sentiment"].str.lower()
                == chosen_sentiment.lower()
            ].copy()

    if search.strip():
        match = (
            filtered["Review"].str.contains(
                search, case=False, na=False, regex=False
            )
            | filtered["Title"].str.contains(
                search, case=False, na=False, regex=False
            )
        )

        filtered = filtered[match].copy()

        if not filtered_aspects.empty:
            filtered_aspects = filtered_aspects[
                filtered_aspects["Review"].str.contains(
                    search, case=False, na=False, regex=False
                )
            ].copy()


# -------------------- PAGE 1: ANALYTICS OVERVIEW --------------------

if page == "Analytics Overview":

    robot_candidates = [
        BASE_DIR / "assets" / "robot_clean.png",
        BASE_DIR / "assets" / "robot.png",
        BASE_DIR / "assets" / "robot.jpeg",
    ]

    robot_file = next(
        (p for p in robot_candidates if p.is_file()),
        None
    )

    robot_html = '<div class="robot-fallback">🤖</div>'

    if robot_file:
        try:
            encoded = base64.b64encode(
                robot_file.read_bytes()
            ).decode("utf-8")

            mime = {
                ".png": "image/png",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg"
            }.get(robot_file.suffix.lower(), "image/png")

            robot_html = (
                f'<img class="robot-img" '
                f'src="data:{mime};base64,{encoded}" '
                f'alt="ReviewSense AI robot mascot">'
            )
        except Exception:
            pass

    st.markdown(f"""
    <div class="hero">
      <div class="hero-copy">
        <div class="hero-kicker">✦ AI-POWERED PRODUCT INTELLIGENCE</div>
        <h1>Welcome to<br><span>ReviewSense AI</span> 👩🏻‍💻</h1>
        <p>Turn customer reviews into meaningful aspect-based insights.
        Discover customer opinions, identify frequently discussed product
        aspects and understand what customers appreciate or criticise.</p>
        <div class="hero-tags">
          <span class="hero-tag">SENTIMENT ANALYSIS</span>
          <span class="hero-tag">ASPECT INTELLIGENCE</span>
          <span class="hero-tag">PRODUCT INSIGHTS</span>
        </div>
      </div>
      <div class="robot-stage">{robot_html}</div>
    </div>
    """, unsafe_allow_html=True)

    counts = sentiment_counts(filtered)
    total = len(filtered)

    average_rating = (
        filtered["Rating"].mean()
        if total and filtered["Rating"].notna().any()
        else None
    )

    metrics = st.columns(5)

    metrics[0].metric("📩 Total Reviews", f"{total:,}")
    metrics[1].metric(
        "⭐ Average Rating",
        f"{average_rating:.2f} / 5"
        if average_rating is not None else "N/A"
    )
    metrics[2].metric(
        "👍 Positive",
        f"{counts['Positive']/total*100:.1f}%"
        if total else "0.0%"
    )
    metrics[3].metric(
        "👎 Negative",
        f"{counts['Negative']/total*100:.1f}%"
        if total else "0.0%"
    )
    metrics[4].metric(
        "🧐 Neutral",
        f"{counts['Neutral']/total*100:.1f}%"
        if total else "0.0%"
    )

    left, middle, right = st.columns([1, 1.2, 1.1], gap="large")

    with left:
        st.markdown(
            '<div class="section-title">◉ Overall Sentiment Distribution</div>'
            '<div class="muted">Share of reviews by sentiment</div>',
            unsafe_allow_html=True
        )

        vals = [
            counts["Positive"],
            counts["Negative"],
            counts["Neutral"]
        ]

        if sum(vals):
            fig = go.Figure(go.Pie(
                labels=["Positive", "Negative", "Neutral"],
                values=vals,
                hole=.68,
                sort=False,
                marker=dict(
                    colors=["#12e6b5", "#f34bd7", "#ffca55"],
                    line=dict(color="#11133e", width=3)
                ),
                textinfo="percent",
                hovertemplate="%{label}: %{value}<extra></extra>"
            ))

            fig.add_annotation(
                text=f"<b>{total:,}</b><br>Reviews",
                x=.5,
                y=.5,
                showarrow=False,
                font=dict(size=21, color="white")
            )

            fig.update_layout(
                showlegend=True,
                legend=dict(orientation="h", y=-.16, x=.02)
            )

            st.plotly_chart(
                plot_theme(fig, 350),
                use_container_width=True
            )
        else:
            st.info("No labelled sentiment records for these filters.")

    with middle:
        st.markdown(
            '<div class="section-title">◇ Aspect-wise Sentiment</div>'
            '<div class="muted">Sentiment breakdown for frequently discussed aspects</div>',
            unsafe_allow_html=True
        )

        chart_data = (
            filtered_aspects[
                filtered_aspects["Sentiment"].isin(
                    ["Positive", "Negative", "Neutral"]
                )
            ].copy()
            if not filtered_aspects.empty
            else pd.DataFrame()
        )

        if not chart_data.empty and chart_data["Aspect"].ne("General").any():
            summary = chart_data.groupby(
                ["Aspect", "Sentiment"]
            ).size().reset_index(name="Mentions")

            top = (
                summary.groupby("Aspect")["Mentions"]
                .sum()
                .nlargest(8)
                .index
            )

            summary = summary[
                summary["Aspect"].isin(top)
            ].copy()

            summary["Percent"] = summary.groupby(
                "Aspect"
            )["Mentions"].transform(
                lambda x: x / x.sum() * 100
            )

            fig = px.bar(
                summary,
                x="Percent",
                y="Aspect",
                color="Sentiment",
                orientation="h",
                barmode="stack",
                color_discrete_map={
                    "Positive": "#13e6b5",
                    "Neutral": "#ffc857",
                    "Negative": "#f34bd7"
                },
                hover_data={"Mentions": True, "Percent": ":.1f"}
            )

            fig.update_layout(
                xaxis_title="Share of aspect mentions (%)",
                yaxis_title="",
                legend_title="",
                xaxis=dict(range=[0, 100], ticksuffix="%")
            )

            st.plotly_chart(
                plot_theme(fig, 350),
                use_container_width=True
            )
        else:
            st.info("No aspect-level sentiment records are available.")

    with right:
        st.markdown(
            '<div class="section-title">☆ Customer Rating Analysis</div>'
            '<div class="muted">Distribution of customer ratings (1–5 stars)</div>',
            unsafe_allow_html=True
        )

        rating_data = filtered.dropna(subset=["Rating"]).copy()

        if not rating_data.empty:
            rating_data["Star Rating"] = (
                rating_data["Rating"].round().clip(1, 5).astype(int)
            )

            star_counts = (
                rating_data["Star Rating"]
                .value_counts()
                .reindex([5, 4, 3, 2, 1], fill_value=0)
                .rename_axis("Rating")
                .reset_index(name="Reviews")
            )

            star_counts["Label"] = (
                star_counts["Rating"].astype(str) + " ★"
            )

            fig = go.Figure(go.Bar(
                x=star_counts["Reviews"],
                y=star_counts["Label"],
                orientation="h",
                marker=dict(
                    color=[
                        "#19e6b3", "#26cfff", "#8b72ff",
                        "#c15cff", "#f34bd7"
                    ]
                ),
                text=star_counts["Reviews"],
                textposition="outside",
                cliponaxis=False
            ))

            fig.update_layout(
                xaxis_title="Number of reviews",
                yaxis_title="",
                showlegend=False
            )

            st.plotly_chart(
                plot_theme(fig, 350),
                use_container_width=True
            )
        else:
            st.info("No numeric product ratings are available.")

    rating_data = filtered.dropna(subset=["Rating"]).copy()

    if not rating_data.empty:
        mean_rating = rating_data["Rating"].mean()
        five = int((rating_data["Rating"].round() == 5).sum())
        four_five = int((rating_data["Rating"].round() >= 4).sum())

        st.markdown(f"""
        <div class="rating-summary">
            <div class="muted">AVERAGE CUSTOMER RATING</div>
            <div class="rating-big">{mean_rating:.2f} / 5</div>
            <div class="rating-stars">★★★★★</div>
            <hr>
            <div>5-star reviews: <b>{five:,}</b></div>
            <div style="margin-top:12px">
                4–5 star reviews: <b>{four_five:,}</b>
                ({four_five/len(rating_data)*100:.1f}%)
            </div>
            <div style="margin-top:12px">
                Rated reviews: <b>{len(rating_data):,}</b>
            </div>
        </div>
        """, unsafe_allow_html=True)


# -------------------- PAGE 2: CUSTOMER REVIEWS --------------------

elif page == "Customer Reviews":

    st.title("🔍 Customer Reviews")
    st.caption(
        "Explore processed customer feedback, ratings and sentiment labels."
    )

    c1, c2, c3 = st.columns([1.2, 1, 1])

    term = c1.text_input(
        "Search within reviews",
        placeholder="Search review text or title"
    )

    rating_options = sorted(
        filtered["Rating"].dropna().unique().tolist()
    )

    chosen_rating = c2.selectbox(
        "Rating",
        ["All ratings"] + rating_options,
        format_func=lambda x: (
            x if isinstance(x, str) else f"{x:g} stars"
        )
    )

    sentiment_filter = c3.selectbox(
        "Sentiment",
        ["All", "Positive", "Neutral", "Negative", "Unknown"]
    )

    view = filtered.copy()

    if term.strip():
        view = view[
            view["Review"].str.contains(
                term, case=False, na=False, regex=False
            )
            | view["Title"].str.contains(
                term, case=False, na=False, regex=False
            )
        ]

    if chosen_rating != "All ratings":
        view = view[view["Rating"] == chosen_rating]

    if sentiment_filter != "All":
        view = view[
            view["Sentiment"].str.lower()
            == sentiment_filter.lower()
        ]

    st.metric("Reviews shown", f"{len(view):,}")

    shown = view[
        ["Title", "Review", "Category", "Rating", "Sentiment", "Date"]
    ].copy()

    shown["Date"] = shown["Date"].dt.strftime("%Y-%m-%d")

    st.dataframe(
        shown,
        use_container_width=True,
        hide_index=True,
        height=520
    )


# -------------------- PAGE 3: ASPECT INTELLIGENCE --------------------

elif page == "Aspect Intelligence":

    st.title("◇ Aspect Intelligence")
    st.caption(
        "Discover the product features customers discuss most often."
    )

    if filtered_aspects.empty or filtered_aspects["Aspect"].eq("General").all():
        st.info(
            "No aspect-level records found. Check your aspect dataset."
        )
    else:
        aspect_counts = (
            filtered_aspects.groupby("Aspect")
            .size()
            .sort_values(ascending=False)
            .reset_index(name="Mentions")
        )

        left, right = st.columns([1, 1.2], gap="large")

        with left:
            st.markdown(
                '<div class="section-title">Most Discussed Aspects</div>',
                unsafe_allow_html=True
            )

            fig = px.bar(
                aspect_counts.head(12).sort_values("Mentions"),
                x="Mentions",
                y="Aspect",
                orientation="h",
                color="Mentions",
                color_continuous_scale=[
                    "#1bdfff", "#7855ff", "#ed4bd7"
                ]
            )

            fig.update_layout(
                coloraxis_showscale=False,
                xaxis_title="Number of mentions",
                yaxis_title=""
            )

            st.plotly_chart(
                plot_theme(fig, 420),
                use_container_width=True
            )

        with right:
            st.markdown(
                '<div class="section-title">Aspect Sentiment Summary</div>',
                unsafe_allow_html=True
            )

            summary = (
                filtered_aspects[
                    filtered_aspects["Sentiment"].isin(
                        ["Positive", "Negative", "Neutral"]
                    )
                ]
                .groupby(["Aspect", "Sentiment"])
                .size()
                .reset_index(name="Mentions")
            )

            if not summary.empty:
                fig = px.bar(
                    summary,
                    x="Aspect",
                    y="Mentions",
                    color="Sentiment",
                    barmode="group",
                    color_discrete_map={
                        "Positive": "#12e6b5",
                        "Neutral": "#ffca55",
                        "Negative": "#f34bd7"
                    }
                )

                fig.update_layout(
                    xaxis_title="",
                    yaxis_title="Mentions",
                    legend_title=""
                )

                st.plotly_chart(
                    plot_theme(fig, 420),
                    use_container_width=True
                )
            else:
                st.info("No aspect sentiment labels are available.")

        st.subheader("Review examples by aspect")

        chosen_aspect = st.selectbox(
            "Choose an aspect",
            sorted(filtered_aspects["Aspect"].dropna().unique())
        )

        examples = filtered_aspects[
            filtered_aspects["Aspect"] == chosen_aspect
        ]

        st.dataframe(
            examples[
                ["Aspect", "Sentiment", "Category", "Rating", "Review"]
            ].head(1000),
            use_container_width=True,
            hide_index=True,
            height=380
        )


# -------------------- PAGE 4: CATEGORY COMPARISON --------------------

elif page == "Category Comparison":

    st.title("▥ Category Comparison")
    st.caption("Compare sentiment patterns across product categories.")

    if filtered.empty:
        st.info("No reviews match the selected filters.")
    else:
        category_chart = (
            filtered.groupby(["Category", "Sentiment"])
            .size()
            .reset_index(name="Reviews")
        )

        category_chart = category_chart[
            category_chart["Sentiment"].isin(
                ["Positive", "Negative", "Neutral"]
            )
        ]

        if not category_chart.empty:
            fig = px.bar(
                category_chart,
                x="Category",
                y="Reviews",
                color="Sentiment",
                barmode="group",
                color_discrete_map={
                    "Positive": "#12e6b5",
                    "Neutral": "#ffca55",
                    "Negative": "#f34bd7"
                }
            )

            fig.update_layout(
                xaxis_title="",
                yaxis_title="Number of reviews",
                legend_title=""
            )

            st.plotly_chart(
                plot_theme(fig, 420),
                use_container_width=True
            )

        rating_summary = (
            filtered.groupby("Category")["Rating"]
            .agg(["count", "mean"])
            .reset_index()
            .rename(columns={
                "count": "Rated reviews",
                "mean": "Average rating"
            })
        )

        rating_summary["Average rating"] = (
            rating_summary["Average rating"].round(2)
        )

        st.subheader("Category rating summary")

        st.dataframe(
            rating_summary,
            use_container_width=True,
            hide_index=True
        )

        if (
            not filtered_aspects.empty
            and filtered_aspects["Aspect"].ne("General").any()
        ):
            st.subheader("Aspect mentions by category")

            ca = (
                filtered_aspects.groupby(["Category", "Aspect"])
                .size()
                .reset_index(name="Mentions")
            )

            fig = px.bar(
                ca,
                x="Category",
                y="Mentions",
                color="Aspect",
                barmode="stack"
            )

            fig.update_layout(
                xaxis_title="",
                yaxis_title="Aspect mentions"
            )

            st.plotly_chart(
                plot_theme(fig, 420),
                use_container_width=True
            )


# -------------------- PAGE 5: AIRA VOICE ASSISTANT --------------------

elif page == "AI Product Assistant":

    st.markdown(
        """
        <div style="text-align:center;padding:12px 0 4px">
            <h1 style="font-size:2.5rem;color:#f5d889">
                AIRA – Think Smart
            </h1>
            <p style="font-size:1rem;color:#e6eaff">
                Your intelligent voice-powered assistant
            </p>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Initialize AIRA session state
    defaults = {
        "aira_answer": "",
        "aira_answer_id": 0,
        "aira_language": "English",
        "aira_task": None,
        "aira_error": "",
        "aira_last_request_id": "",
        "aira_products": [],
        "aira_shopping_mode": False,
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

    language_codes = {
        "English": "en-IN",
        "Kannada": "kn-IN",
        "Hindi": "hi-IN",
        "Telugu": "te-IN",
        "Tamil": "ta-IN",
        "Malayalam": "ml-IN",
        "Bengali": "bn-IN",
        "Korean": "ko-KR",
    }

    # Voice assistant
    aira_value = AIRA_INPUT(
        key="aira_voice_component",
        answer=st.session_state.aira_answer,
        answer_id=str(st.session_state.aira_answer_id),
        speech_language=language_codes.get(
            st.session_state.aira_language, "en-IN"
        ),
        loading=st.session_state.aira_task is not None,
        products=st.session_state.aira_products,
        shopping_mode=st.session_state.aira_shopping_mode,
        default=None
    )

    # Handle voice assistant events
    if isinstance(aira_value, dict):

        event = aira_value.get("event")

        if event == "language_selected":

            st.session_state.aira_language = aira_value.get(
                "language", "English"
            )

        elif event == "question":

            question = str(
                aira_value.get("question", "")
            ).strip()

            request_id = str(
                aira_value.get("request_id", "")
            )

            if (
                question
                and request_id
                and request_id != st.session_state.aira_last_request_id
            ):

                st.session_state.aira_last_request_id = request_id
                st.session_state.aira_error = ""
                st.session_state.aira_products = []
                st.session_state.aira_shopping_mode = False

                try:
                    st.session_state.aira_task = submit_answer(
                        question=question,
                        language=st.session_state.aira_language,
                        category="All",
                        product_id="All"
                    )

                except Exception as error:
                    st.session_state.aira_task = None
                    st.session_state.aira_error = str(error)

    # Process the background answer
    if st.session_state.aira_task is not None:

        task = st.session_state.aira_task

        try:
            future = (
                task.get("future")
                if isinstance(task, dict)
                else task
            )

            task_result = get_answer_status(future)

            if task_result.get("status") == "completed":

                result = task_result.get("answer")

                st.session_state.aira_task = None

                if isinstance(result, dict):

                    st.session_state.aira_answer = str(
                        result.get(
                            "answer",
                            "AIRA could not generate an answer."
                        )
                    )

                    search_data = result.get("search", {})
                    if not isinstance(search_data, dict):
                        search_data = {}

                    products = result.get("products", [])

                    if not products:
                        products = search_data.get(
                            "results",
                            search_data.get("products", [])
                        )

                    st.session_state.aira_products = (
                        products if isinstance(products, list) else []
                    )

                    response_type = str(
                        result.get("response_type", "")
                    ).lower()

                    st.session_state.aira_shopping_mode = (
                        result.get("shopping_mode", False)
                        or response_type == "product"
                        or len(st.session_state.aira_products) > 0
                    )

                    st.session_state.aira_error = ""

                else:
                    st.session_state.aira_answer = str(result)
                    st.session_state.aira_products = []
                    st.session_state.aira_shopping_mode = False

                st.session_state.aira_answer_id += 1
                st.rerun()

            elif task_result.get("status") == "error":

                error_data = task_result.get("answer", {})

                st.session_state.aira_task = None

                if isinstance(error_data, dict):
                    st.session_state.aira_error = str(
                        error_data.get("error")
                        or error_data.get("answer")
                        or "AIRA encountered an error."
                    )
                else:
                    st.session_state.aira_error = str(error_data)

                st.rerun()

            else:
                st.info("AIRA is preparing your answer...")
                time.sleep(2)
                st.rerun()

        except Exception as error:
            st.session_state.aira_task = None
            st.session_state.aira_error = str(error)
            st.rerun()

    # Display errors
    if st.session_state.aira_error:
        st.error(st.session_state.aira_error)

    # Display general answer
    if st.session_state.aira_answer:
        st.markdown("### AIRA's Answer")
        st.write(st.session_state.aira_answer)

    # Product shopping and comparison dashboard
    if st.session_state.aira_shopping_mode:

        st.markdown("---")
        st.markdown("## 🛍️ Product Discovery & Comparison")

        products = st.session_state.aira_products

        if products:

            st.caption(
                "Product information is based on available search results. "
                "Unverified prices, ratings, images and specifications "
                "are not presented as confirmed facts."
            )

            columns = st.columns(
                min(len(products), 3)
            )

            for index, product in enumerate(products):

                if not isinstance(product, dict):
                    continue

                title = (
                    product.get("title")
                    or product.get("name")
                    or product.get("product_name")
                    or f"Product {index + 1}"
                )

                description = (
                    product.get("description")
                    or product.get("snippet")
                    or "No product description available."
                )

                url = (
                    product.get("url")
                    or product.get("source_url")
                    or ""
                )

                image_url = product.get("image_url")

                with columns[index % len(columns)]:

                    with st.container(border=True):

                        if (
                            isinstance(image_url, str)
                            and image_url.startswith(("https://", "http://"))
                        ):
                            st.image(image_url, use_container_width=True)
                        else:
                            st.info("Product image not available.")

                        st.markdown(f"**{title}**")
                        st.write(description)

                        price = product.get("price")

                        if price and product.get("price_verified"):
                            st.write(f"Price: {price}")
                        else:
                            st.caption("Price: Not verified")

                        rating = product.get("rating")

                        if rating and product.get("rating_verified"):
                            st.write(f"Rating: {rating}")
                        else:
                            st.caption("Rating: Not verified")

                        if (
                            isinstance(url, str)
                            and url.startswith(("https://", "http://"))
                        ):
                            st.link_button(
                                "View product website",
                                url,
                                use_container_width=True
                            )

            # Comparison summary, if supplied by the backend
            comparison = None

            # The full comparison object can be added to session state
            # when the backend returns it.
            if st.session_state.get("aira_comparison"):
                comparison = st.session_state.aira_comparison

            if comparison:
                st.markdown("### Product Comparison")
                if isinstance(comparison, dict):
                    st.json(comparison)
                else:
                    st.write(comparison)

        else:
            st.info(
                "AIRA did not find product results. "
                "Try asking with the exact product names."
            )

    # Processing status
    if st.session_state.aira_task is not None:
        st.info("AIRA is thinking. Please wait for the response.")
        st.caption(
            "Keep this page open while AIRA prepares your answer."
        )
