"""Build the included title dataset from the PubMed E-utilities."""
import csv
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
TOPICS = {
    "Pulmonary fibrosis": "Pulmonary Fibrosis",
    "Heart failure": "Heart Failure",
    "Type 2 diabetes": "Diabetes Mellitus, Type 2",
}
FILTERS = 'english[la] AND "pubmed pmc open access"[filter] AND 2018:2024[dp]'


def request(endpoint, **params):
    url = BASE + endpoint + "?" + urlencode(params)
    for attempt in range(4):
        time.sleep(0.4)
        try:
            with urlopen(url, timeout=25) as response:
                return response.read()
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def collect():
    rows = []
    for label, mesh in TOPICS.items():
        excluded = " OR ".join(
            f'"{other}"[Majr:noexp]' for other in TOPICS.values() if other != mesh
        )
        term = f'"{mesh}"[Majr:noexp] AND {FILTERS} NOT ({excluded})'
        search = json.loads(request("esearch.fcgi", db="pubmed", term=term,
                                    retmode="json", retmax=240))
        ids = search["esearchresult"]["idlist"]
        for start in range(0, len(ids), 80):
            records = ET.fromstring(request("efetch.fcgi", db="pubmed", retmode="xml",
                                            id=",".join(ids[start:start + 80])))
            for record in records.findall("PubmedArticle"):
                title = record.find("MedlineCitation/Article/ArticleTitle")
                pmid = record.findtext("MedlineCitation/PMID")
                if title is not None and pmid:
                    cleaned = " ".join("".join(title.itertext()).split())
                    if cleaned:
                        rows.append({"pmid": pmid, "title": cleaned, "topic": label})

    normalized = [re.sub(r"[^\w]+", " ", row["title"].casefold()).strip() for row in rows]
    counts = Counter(normalized)
    unique = [row for row, key in zip(rows, normalized) if counts[key] == 1]
    if min(Counter(row["topic"] for row in unique).get(topic, 0) for topic in TOPICS) < 100:
        raise RuntimeError("Retrieved fewer than 100 unique titles for a topic.")
    destination = Path(__file__).with_name("titles.csv")
    with destination.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=["pmid", "title", "topic"])
        writer.writeheader()
        writer.writerows(unique)
    print(Counter(row["topic"] for row in unique))


if __name__ == "__main__":
    collect()
