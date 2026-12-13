"""Fetch bibliographic records with NCBI E-utilities."""
import json
import os
import re
import time
import xml.etree.ElementTree as ET
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
_LOCK = Lock()
_LAST_REQUEST = 0.0


class PubMedUnavailable(Exception):
    pass


def fetch(endpoint, **params):
    global _LAST_REQUEST
    params.update(tool="thesis_literature_explorer")
    if email := os.environ.get("NCBI_EMAIL"):
        params["email"] = email
    url = BASE + endpoint + "?" + urlencode(params)
    for attempt in range(2):
        with _LOCK:
            time.sleep(max(0, 0.4 - (time.monotonic() - _LAST_REQUEST)))
            _LAST_REQUEST = time.monotonic()
        try:
            with urlopen(url, timeout=10) as response:
                return response.read()
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504):
                break
        except (URLError, TimeoutError):
            pass
        if attempt == 0:
            time.sleep(1)
    raise PubMedUnavailable("PubMed could not be reached. Please retry in a moment.")


def read_text(element):
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


def search(query, start_year, end_year):
    try:
        found = json.loads(fetch(
            "esearch.fcgi", db="pubmed", term=query, datetype="pdat",
            mindate=f"{start_year}/01/01", maxdate=f"{end_year}/12/31",
            retmode="json", retmax=20, sort="relevance",
        ))["esearchresult"]
        ids = found["idlist"]
        if not ids:
            return int(found["count"]), []
        records = ET.fromstring(fetch("efetch.fcgi", db="pubmed", id=",".join(ids), retmode="xml"))
    except (ValueError, KeyError, ET.ParseError) as error:
        raise PubMedUnavailable("PubMed returned an unreadable response. Please try again.") from error

    papers = {}
    for record in records.findall("PubmedArticle"):
        pmid = record.findtext("MedlineCitation/PMID", "")
        article = record.find("MedlineCitation/Article")
        if not pmid.isdigit() or article is None:
            continue
        title = read_text(article.find("ArticleTitle"))
        if not title:
            continue
        date = article.find("Journal/JournalIssue/PubDate")
        year_match = re.search(r"\b\d{4}\b", read_text(date.find("Year")) or read_text(date.find("MedlineDate"))) if date is not None else None
        if year_match is None:
            year_match = re.search(r"\b\d{4}\b", article.findtext("ArticleDate/Year", ""))
        abstract = " ".join(read_text(part) for part in article.findall("Abstract/AbstractText")).split()
        papers[pmid] = {
            "pmid": pmid,
            "title": title,
            "year": int(year_match.group()) if year_match else None,
            "journal": article.findtext("Journal/Title"),
            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
            "abstract_preview": " ".join(abstract[:25]) + ("…" if len(abstract) > 25 else ""),
        }
    return int(found["count"]), [papers[pmid] for pmid in ids if pmid in papers]
