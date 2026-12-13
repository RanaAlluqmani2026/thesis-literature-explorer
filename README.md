# Thesis Literature Explorer

## 1. What it does

This prototype helps biomedical thesis students find papers for an early idea. It searches PubMed by keywords and publication years, reorders up to 20 candidate records using a trained title-match model, and shows the top 10 with links and brief abstract previews when available. A chart compares model scores. A template suggests a working review title and question with links to candidate starting papers. The app flags suggestions based on weak title matches.

## 2. Where it runs

FastAPI runs locally at http://127.0.0.1:8000 and Streamlit at http://localhost:8501. You need internet access for live PubMed searches. Set `THESIS_API_URL` in the client environment to use a different API URL.

## 3. What is in the repository

- `client/app.py` is the Streamlit interface.
- `server/main.py` and `server/pubmed.py` handle validation, search, and ranking.
- `server/train.py` trains a logistic regression model on title overlap and TF–IDF cosine similarity.
- `data/titles.csv` contains 720 PubMed titles and labels for pulmonary fibrosis, heart failure, and type 2 diabetes. `data/collect.py` documents how the training corpus was collected through the [NCBI E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25499/).

The training script splits titles before building pairs. It samples a short query from each title and pairs it with its source title, two alternatives from the same topic, and one from a different topic. The held-out synthetic-pair average precision is a sanity check for this task.

## 4. How to run it locally

Open a terminal in the folder containing this README. On Windows PowerShell, with Python 3.12:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r server/requirements.txt -r client/requirements.txt
.\.venv\Scripts\python.exe -m server.train
.\.venv\Scripts\python.exe -m uvicorn server.main:app --host 127.0.0.1 --port 8000
```

In a second terminal in the same folder:

```powershell
.\.venv\Scripts\python.exe -m streamlit run client/app.py
```

On macOS/Linux, create the venv with `python3.12 -m venv .venv` and use `./.venv/bin/python` for each remaining command.

Open [Streamlit](http://localhost:8501) or [FastAPI interactive docs](http://127.0.0.1:8000/docs). In the API docs, choose **POST /search → Try it out** and send:

```json
{"topic":"BAFF pulmonary fibrosis","start_year":2020,"end_year":2026}
```

If PubMed returns few records, try fewer keywords. Set `NCBI_EMAIL` in the API environment to include your contact email in requests to NCBI. Training generates `server/ranker.joblib` and `server/evaluation.json` locally. The repository ignores both generated artifacts.

## 5. Limits

PubMed selects the initial candidates and filters publication years. A displayed journal year can differ from an electronic publication year used by PubMed. The model ranks only those candidates and uses title wording. Synonyms and articles whose relevance is explained only in the abstract can be missed. The training corpus covers three topics and the evaluation uses generated query pairs rather than relevance judgments from thesis students. The scores have not been calibrated for real searches. Draft suggestions use a template, the user's topic, and matching papers as reading anchors. They do not establish novelty, feasibility, or scientific validity. Abstracts are linked to their PubMed records.

## 6. AI use

I proposed building a tool to help thesis students find papers for an early research idea. I used ChatGPT to refine the idea, help with translation, and coding and generate the initial README draft. 