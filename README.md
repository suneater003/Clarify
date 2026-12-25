<h1 align="center">
<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/hero-mobile.svg">
  <img src="docs/assets/hero.svg" width="100%" alt="Clarify. Text, links and screenshots lead to Supported, Refuted or Uncertain.">
</picture>
</h1>

<p align="center"><b>A fact-checking prototype for the claims that arrive in forwards and screenshots.</b></p>

<p align="center">
  <img src="docs/assets/badges/1-python.svg" height="26" alt="Python: FastAPI">
  <img src="docs/assets/badges/2-react.svg" height="26" alt="React: 18">
  <img src="docs/assets/badges/3-search.svg" height="26" alt="Search: FAISS + MiniLM">
  <img src="docs/assets/badges/4-ocr.svg" height="26" alt="OCR: Tesseract">
  <img src="docs/assets/badges/5-status.svg" height="26" alt="Status: prototype">
</p>

<p align="center">
  <a href="#the-verification-desk"><img src="docs/assets/nav/demo.svg" height="42" alt="Demo"></a>
  <a href="#three-possible-answers"><img src="docs/assets/nav/features.svg" height="42" alt="Features"></a>
  <a href="#how-it-works"><img src="docs/assets/nav/architecture.svg" height="42" alt="Architecture"></a>
  <a href="#run-it-locally"><img src="docs/assets/nav/setup.svg" height="42" alt="Setup"></a>
  <a href="#roadmap"><img src="docs/assets/nav/roadmap.svg" height="42" alt="Roadmap"></a>
</p>

Paste a claim, a link or a screenshot. Clarify returns a verdict, a confidence value and a short explanation, so you have a reason to pause before sharing.

> [!NOTE]
> A verdict is a starting point, not proof. Clarify doesn’t search live news, doesn’t show sources, and can be wrong. Please read [what a verdict really means](#what-a-verdict-really-means).

## The verification desk

<p align="center">
  <a href="docs/assets/screens/desk.png"><img src="docs/assets/screens/desk.png" width="92%" alt="Verification desk with inputs for text, an image and a link"></a><br>
  <sub>The real interface before a claim is entered. No result is shown because none was checked.</sub>
</p>

**Try the interactive version:** follow a claim through each step and see who really decides. Clone or download the repository, then open [`showcase/index.html`](showcase/index.html) in a browser. GitHub shows that file as code and doesn’t run it.

## Three possible answers

<table>
<tr>
<td width="33%" valign="top">

**✓ Supported**

The model thinks the claim is right.

</td>
<td width="33%" valign="top">

**✕ Refuted**

The model thinks the claim is wrong.

</td>
<td width="33%" valign="top">

**– Uncertain**

It couldn’t decide, or something failed.

</td>
</tr>
</table>

## The problem

False claims are quick to share and slow to check. They also arrive in awkward formats: a screenshot, a link, or a line of text with no context.

Clarify accepts all three and turns them into one simple check. It is meant for everyday readers who want a prompt to think twice, and for students exploring how retrieval and language models fit into fact-checking.

## Example

```http
POST /verify-text
Content-Type: application/json

{ "text": "The Earth orbits the Sun." }
```

Every check returns the same three fields. The values below only show the format:

```json
{
  "status": "Supported",
  "confidence": 95,
  "summary": "Short explanation of the verdict."
}
```

## How it works

<picture>
  <source media="(max-width: 640px)" srcset="docs/assets/flow-mobile.svg">
  <img src="docs/assets/flow.svg" width="100%" alt="Workflow. Claim: Text, a page link or a screenshot. Read: Clean the page, or use OCR on the image. Retrieve: Find four similar statements with FAISS. Judge: Gemini by default, or a local model if enabled. Answer: Status, confidence and a short reason.">
</picture>

<details>
<summary><b>See every branch</b></summary>

```mermaid
flowchart TD
    A[Text] --> D[Clean text]
    B[Image] -->|Tesseract OCR| D
    C[URL] -->|First 4,000 characters<br/>of page text| D
    D --> E[Find 4 similar statements<br/>MiniLM + FAISS]
    E --> F{Local model<br/>switched on?}
    F -- Yes --> G[TinyLlama judges the claim<br/>using those statements]
    F -- No, default --> H[No local verdict]
    G -- Clear verdict --> R[Status, confidence, summary]
    G -- Uncertain --> I
    H --> I[Gemini judges the claim<br/>on its own]
    I --> R
```

</details>

1. **Read the input.** OCR handles images. For links, scripts, menus and headers are removed first.
2. **Look for evidence.** The claim is compared with 3,784 stored statements in a local FAISS index.
3. **Decide.** If the local model is on and reaches a clear verdict, that is used. Otherwise the claim goes to Gemini, which tries several models and keys in turn.
4. **Tidy the answer.** Every result is converted to the same three fields.

### What a verdict really means

**With the default settings, Gemini decides almost every verdict, and it sees only the claim, not the stored evidence.**

There are two reasons. The local model is off by default because it can be unstable on small machines. The stored statements also have no true/false label that the verdict rules can read. I tested 40 stored statements with an ideal search result for each, and all 40 still went to the cloud fallback.

So today:

- a verdict is mainly **a language model's opinion**, based on what it learned in training;
- **confidence** is a number the model gives, not a measured chance of being right;
- **Uncertain** can also mean that every model failed.

The retrieval step is real, but it needs labelled evidence before it can carry the decision. That is the first item on the roadmap.

## Tech stack

| Part | Built with |
|---|---|
| Interface | React 18, Vite |
| API | Python, FastAPI |
| Retrieval | Sentence Transformers (`all-MiniLM-L6-v2`), FAISS, LangChain |
| Image and web input | Tesseract, Requests, Beautiful Soup |
| Models | Gemini, or optional TinyLlama on your own machine |

## Run it locally

You need Python 3.11, Node.js, and [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) if you want to check images.

<details>
<summary><b>1. Start the backend (Windows PowerShell)</b></summary>

```powershell
cd backend/back
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install "langchain-community==0.0.32" "langchain-core==0.1.53" "langchain-huggingface==0.0.3" "faiss-cpu==1.13.2"
Copy-Item .env.example .env
uvicorn main:app --reload
```

> The second `pip install` matters. Those packages are missing from `requirements.txt`, and without them the search step fails and every claim goes straight to Gemini. The versions are the ones in my working environment.

Run it from `backend/back`, because the index path is relative. The first check downloads the embedding model. Interactive API docs are at `http://127.0.0.1:8000/docs`.

</details>

<details>
<summary><b>2. Start the frontend, in a second terminal</b></summary>

```powershell
cd frontend/front
npm install
npm run dev
```

</details>

Open `http://127.0.0.1:5173`.

| Variable | Used by | Purpose |
|---|---|---|
| `GEMINI_API_KEY_1` to `GEMINI_API_KEY_4` | Backend | At least one is needed with the default settings |
| `TESSERACT_CMD` | Backend | Path to Tesseract if it isn't found automatically |
| `ENABLE_LOCAL_GENERATOR` | Backend | Set to `1` to use the local model |
| `FACT_CHECK_MODEL` | Backend | Local model name; TinyLlama 1.1B Chat by default |
| `VITE_API_BASE_URL` | Frontend | Backend address |

## API

| Method | Path | Input |
|---|---|---|
| GET | `/` | None; confirms the API is running |
| POST | `/verify-text` | `{ "text": "..." }` |
| POST | `/verify-url` | `{ "url": "https://..." }` |
| POST | `/verify-image` | Image upload in the `file` field |
| POST | `/verify` | Older name for `/verify-text` |

If a page can't be read or an image has no text, the API returns `Uncertain` with a reason.

## Limits

- No live web search, so recent events are a weak spot.
- No citations and no scoring of how reliable a source is.
- A long page is treated as one claim, although it may contain many.
- Claims are sent to Google when Gemini is used. Don't submit private text.
- The API has no login or rate limit, and it fetches any URL it is given. Don't expose it publicly without adding protection.
- There are no automated tests and no accuracy figures yet.

## Data

`train.tsv`, `test.tsv` and `valid.tsv` hold 12,836 claims in six truth ratings, and `data.txt` holds the indexed statements. **The original source and licence of this data still need to be recorded** before the project is shared publicly.

The saved index includes a `.pkl` file. Loading a pickle can run code, so only use an index you built or trust.

## Roadmap

- [x] Check text, links and screenshots
- [x] Search a local index and fall back between models
- [ ] Store a label and source with every statement, then rebuild the index
- [ ] Give Gemini the retrieved evidence, and show that evidence to the user
- [ ] Add the missing packages to `requirements.txt` with fixed versions
- [ ] Measure accuracy on the labelled test file
- [ ] Split long pages into separate claims
- [ ] Add trusted live sources with links
- [ ] Add rate limits, URL safety checks and tests

## Repository structure

```
backend/back/main.py               API routes
backend/back/rag.py                Search and verdict rules
backend/back/ingest.py             Builds or loads the index
backend/back/multi_ai_fallback.py  Gemini fallback
backend/back/utils.py              OCR, web text and response clean-up
frontend/front/src/                React interface
```

## Licence

The code is under the [MIT License](LICENSE).

The licence doesn't cover the claims data (`train.tsv`, `test.tsv`, `valid.tsv`, `data.txt`) or the index built from it. Those belong to their original owners. Google Gemini is a separate service with its own terms, and you need your own API key.
