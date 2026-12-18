# IssueTwin
## Live Demo

[Launch IssueTwin](https://issuetwin-wea4qycamzbzpqegxzj3tl.streamlit.app)

Try duplicate issue detection, semantic search,
hybrid ranking, and AI-assisted troubleshooting
directly in your browser.
**Duplicate issue detection and troubleshooting for VS Code**

Describe a problem in your own words. IssueTwin ranks potentially related reports in [microsoft/vscode](https://github.com/microsoft/vscode/issues) and surfaces passages where someone described the symptom, suggested a workaround or reported a fix. Each passage links to its source so you can check whether the same steps and software version apply.

Built with Python, Streamlit, SQLite, NumPy and MiniLM through FastEmbed. The model runs on the machine hosting the app. No paid model API key is required.

## From search to a workaround

In [VS Code issue #307824](https://github.com/microsoft/vscode/issues/307824), the clone wizard skipped the destination folder picker. IssueTwin pulled out the symptom and a [comment suggesting a terminal workaround](https://github.com/microsoft/vscode/issues/307824#issuecomment-7158037103). The original report and discussion remain available below the summary.

![IssueTwin showing the symptom and the linked workaround for VS Code issue 307824](docs/discussion.jpg)

## Run on Windows

Open PowerShell in the folder containing `app.py`. The tested environment used 64-bit Python 3.14.7 on Windows. The first run needs internet access for the dependencies and the model weights.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Use the local URL printed by Streamlit. Press **Ctrl+C** to stop the app.

| Page | Try it |
| --- | --- |
| GitHub issues | Click **Refresh recent issues**, then **Git clone**. To widen the search, enter `git clone` under **Public keywords** and click **Search GitHub**. |
| Troubleshoot | Choose a match or enter `307824` and click **Load discussion**. Follow the source link to check the original wording. |
| TripMate demo and benchmark | Choose **Double charge**, compare the results and open **Benchmark**. This demo uses a fixed dataset and can run without GitHub once the model is cached. |

## Which search worked best?

MiniLM placed the expected report first in **19 of 20** queries. Keyword overlap did so in 10. Combining their rankings improved on keyword overlap but reduced first-place matches compared with MiniLM alone.

| Method | First result (Hit@1) | Within five results (Hit@5) |
| --- | ---: | ---: |
| Keyword · Jaccard | 10/20 (50%) | 14/20 (70%) |
| Semantic · MiniLM | **19/20 (95%)** | **20/20 (100%)** |
| Hybrid · reciprocal rank fusion | 14/20 (70%) | 18/20 (90%) |

The [benchmark](compare.py) searches [30 synthetic TripMate issue titles](demo.csv) with 20 hand-written paraphrases, each paired with one expected issue. The four clickable examples have separate targets. The index contains only titles. A hit means the intended issue appeared within the first *k* results. Review the [rank for every query](ranks.csv). An empty field means the method omitted the target.

**Scope.** Every query has a known match. This experiment measures ranking on one small, synthetic dataset. It does not establish accuracy on GitHub, the rate of false alarms on new problems, or the quality of troubleshooting advice. The live GitHub shortlist also applies filters that the benchmark does not use.

### Why a hybrid search can miss

Try the query *Suddenly online again and my bill was recorded twice*. The intended report is #101 about a duplicated offline payment. The query and title have no exact words in common. MiniLM ranks #101 first. Jaccard finds only #112 about saving a trip, because both texts contain *twice*. Fusion rewards #112 for appearing in both rankings and pushes #101 down to second.

![Comparison of keyword, semantic and hybrid results for the double-charge example](docs/comparison.jpg)

There is also a case where combining rankings helps. For the repeated sign-in query, both methods placed #107 second behind different issues. Their agreement on #107 moved it to first in the hybrid result.

## How it works

```mermaid
flowchart TD
    CSV["TripMate sample"] --> DB[("SQLite")]
    GH["Public VS Code issues"] -->|"Refresh titles"| DB
    GH -->|"Optional keyword search"| Extra["Session titles"]
    DB --> Pool["Candidate titles"]
    Extra --> Pool
    Pool --> K["Jaccard overlap"]
    Pool --> S["MiniLM similarity"]
    Q["Problem description"] --> K
    Q --> S
    K --> R["Compare rankings and fuse"]
    S --> R
    R --> Pick["Select an issue"]
    Pick --> T["Load report and comments"]
    T --> E["Filter and rank passages"]
    E --> A["Summary with source links"]
```

- **Search.** Jaccard divides shared words by all distinct words. Semantic search compares normalized 384-dimensional [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) vectors using cosine similarity. Hybrid search adds `1 / (60 + rank)` for each list in which a title appears. Ties favor the lower issue number. These scores use different scales.
- **GitHub.** The app saves one page of recent titles, filters out pull requests and can add up to 30 results per public keyword search. Search results change as new issues arrive. The description goes to the Streamlit server. Only the separate keyword request sends search terms to GitHub. The discussion lookup sends the selected issue number. Avoid entering private data.
- **Troubleshooting.** The app considers the report and up to the latest 100 comments, flags missing replies and caches complete responses for 10 minutes. English rules filter candidate passages. MiniLM ranks them using similarity to the title (65%) and a question about the category (35%). These weights are heuristics. The summary extracts passages and links to the originals. It can miss negations or later corrections. Check the linked context before using a suggestion.

## Reproduce the results

Run these commands from the same folder after setup.

```powershell
.\.venv\Scripts\python.exe evaluate.py
.\.venv\Scripts\python.exe -m unittest -v
```

The evaluator reads the fixed CSV and writes `ranks.csv` without touching saved GitHub titles. The tests check rankings, page controls, incomplete discussions, source isolation and other edge cases. They use mocked GitHub replies and the real local embedding model.

## Code map

| Files | Responsibility |
| --- | --- |
| `app.py`, `discussion.py`, `summary.py` | Page navigation, public discussions and passage ranking |
| `github_api.py`, `github_search.py` | GitHub title requests, filtering and search interface |
| `db.py`, `search.py`, `semantic.py` | SQLite storage, token matching and embeddings |
| `compare.py`, `evaluate.py` | Fixed demo, ranking comparison and reproducible benchmark |
| `test_compare.py`, `test_discussion.py` | Automated regression tests |

A useful next experiment is to collect independently labeled GitHub duplicate pairs and reports with no match. That would test how often the app finds a real duplicate and how often it suggests unrelated issues.
