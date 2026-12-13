"""Search and review ranked biomedical literature in Streamlit."""
import os
from datetime import date

import altair as alt
import pandas as pd
import requests
import streamlit as st

API = os.environ.get("THESIS_API_URL", "http://127.0.0.1:8000").rstrip("/")
YEAR = date.today().year

st.set_page_config(page_title="Thesis Literature Explorer")
st.title("Thesis Literature Explorer")
st.write("Find PubMed papers for an early thesis idea and decide which to read first.")

with st.form("literature_search"):
    topic = st.text_input(
        "Research topic or keywords",
        placeholder="BAFF pulmonary fibrosis",
        max_chars=220,
    )
    left, right = st.columns(2)
    start_year = left.number_input("From year", min_value=1900, max_value=YEAR + 1, value=YEAR - 5)
    end_year = right.number_input("Through year", min_value=1900, max_value=YEAR + 1, value=YEAR)
    submitted = st.form_submit_button("Search PubMed", type="primary")

if submitted:
    st.session_state.pop("search_result", None)
    if not topic.strip() or start_year > end_year:
        st.warning("Enter a research topic and make sure the year range is in order.")
        st.stop()
    try:
        with st.spinner("Searching PubMed and ranking papers…"):
            response = requests.post(
                f"{API}/search",
                json={"topic": topic, "start_year": int(start_year), "end_year": int(end_year)},
                timeout=50,
            )
        if response.status_code == 503:
            st.warning("PubMed is temporarily unavailable. Please retry in a moment.")
            st.stop()
        if response.status_code == 422:
            st.warning("Use a short English topic or a few biomedical keywords.")
            st.stop()
        response.raise_for_status()
        st.session_state["search_result"] = response.json()
    except requests.ConnectionError:
        st.error("Start the FastAPI server using the README, then search again.")
        st.stop()
    except requests.RequestException:
        st.error("The search could not finish. Please try again.")
        st.stop()

result = st.session_state.get("search_result")
if not result:
    st.stop()
papers = result["papers"]
if not papers:
    st.info("No papers were retrieved for this search. Try fewer keywords or a wider date range.")
    st.stop()

st.subheader("Papers to review")
st.caption(f"Showing {len(papers)} of {result['count']:,} PubMed matches, ranked from the first 20 retrieved records.")
for index, paper in enumerate(papers, start=1):
    with st.expander(f"{index}. {paper['title']}", expanded=index == 1):
        details = [str(item) for item in (paper["year"], paper["journal"]) if item]
        st.caption(" · ".join(details))
        st.link_button("Open in PubMed", paper["url"])
        if paper["abstract_preview"]:
            st.write(paper["abstract_preview"])
        if paper["matched_terms"]:
            st.write("Matched title terms: " + ", ".join(paper["matched_terms"]))
        if paper["limited_evidence"]:
            st.caption("Few query terms appear in this title. Read the abstract to check relevance.")

st.subheader("Compare title-match scores")
chart_data = pd.DataFrame([
    {"paper": f"Paper {index}", "score": paper["score"], "title": paper["title"]}
    for index, paper in enumerate(papers, start=1)
])
chart = alt.Chart(chart_data).mark_bar(color="#246B60").encode(
    x=alt.X("score:Q", title="Model score", scale=alt.Scale(domain=[0, 1]),
            axis=alt.Axis(format=".0%")),
    y=alt.Y("paper:N", title=None, sort=chart_data["paper"].tolist()),
    tooltip=[alt.Tooltip("title:N", title="Paper"), alt.Tooltip("score:Q", format=".1%")],
)
st.altair_chart(chart, width="stretch")
st.caption("Higher bars indicate stronger title matches in this model. Scores are exploratory and uncalibrated.")

if suggestion := result["suggestion"]:
    st.subheader("Starting point for a thesis discussion")
    st.markdown("**Working review title**")
    st.text(suggestion["title"])
    st.markdown("**Question to refine**")
    st.text(suggestion["question"])
    if suggestion["limited_evidence"]:
        st.warning("The top titles match few of your terms. Treat the links as leads and check the abstracts before relying on them.")
    st.caption("Use these papers as starting points. Check the abstracts and discuss scope and originality with your supervisor.")
    for pmid in suggestion["starting_pmids"]:
        paper = next(item for item in papers if item["pmid"] == pmid)
        st.link_button(f"PubMed · {pmid}", paper["url"])
