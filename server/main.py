"""API for discovering and prioritizing PubMed literature."""
import re
from contextlib import asynccontextmanager
from datetime import date

import joblib
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator, model_validator

from server import pubmed
from server.train import MODEL_PATH, pair_features

MAX_YEAR = date.today().year + 1
LOW_OVERLAP = 0.35


@asynccontextmanager
async def lifespan(app):
    if not MODEL_PATH.exists():
        raise RuntimeError("Run python -m server.train before starting FastAPI.")
    app.state.ranker = joblib.load(MODEL_PATH)
    yield


app = FastAPI(title="Thesis Literature Explorer", lifespan=lifespan)


class SearchInput(BaseModel):
    topic: str = Field(min_length=2, max_length=220)
    start_year: int = Field(ge=1900, le=MAX_YEAR)
    end_year: int = Field(ge=1900, le=MAX_YEAR)

    @field_validator("topic")
    @classmethod
    def normalize_topic(cls, value):
        terms = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", value)
        if not terms or not re.search(r"[A-Za-z]", " ".join(terms)):
            raise ValueError("Enter an English research topic or keywords.")
        return " ".join(terms)

    @model_validator(mode="after")
    def check_years(self):
        if self.start_year > self.end_year:
            raise ValueError("Start year must be before or equal to end year.")
        return self


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/search")
def search(payload: SearchInput, request: Request):
    try:
        total, papers = pubmed.search(payload.topic, payload.start_year, payload.end_year)
    except pubmed.PubMedUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    result = {"count": total, "papers": [], "suggestion": None}
    if not papers:
        return result

    ranker = request.app.state.ranker
    vectorizer = ranker["vectorizer"]
    features = pair_features(vectorizer, payload.topic, [paper["title"] for paper in papers])
    scores = ranker["model"].predict_proba(features)[:, 1]
    tokenize = vectorizer.build_analyzer()
    query_terms = set(tokenize(payload.topic))
    for paper, score, (_, coverage) in zip(papers, scores, features):
        paper["score"] = float(score)
        paper["matched_terms"] = sorted(query_terms.intersection(tokenize(paper["title"])))
        paper["limited_evidence"] = coverage < LOW_OVERLAP
    papers.sort(key=lambda item: item["score"], reverse=True)
    result["papers"] = papers[:10]

    anchors = [paper for paper in result["papers"] if not paper["limited_evidence"]][:3]
    topic = payload.topic
    result["suggestion"] = {
        "title": f"{topic[0].upper() + topic[1:]}: a focused review of the biomedical literature",
        "question": f"What does the biomedical literature report about {topic}, and how do findings differ across studies?",
        "starting_pmids": [paper["pmid"] for paper in (anchors or result["papers"][:2])],
        "limited_evidence": not anchors,
    }
    return result
