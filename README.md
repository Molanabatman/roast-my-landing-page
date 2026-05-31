# 🔥 Roast My Landing Page

**An AI-powered conversion (CRO) audit tool.** Paste any URL and get a brutally honest, structured breakdown of what's costing the page conversions — a score out of 100, categorized findings with concrete fixes, and ready-to-ship copy rewrites.

Runs **100% free on a local LLM** (via [Ollama](https://ollama.com)) — or flip a single env var to a fast cloud model for a snappy public demo. No vendor lock-in.

![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

---

## Why I built it

Most landing pages leak customers in the same few places: a vague headline, a weak call-to-action, no trust signals, too much friction. A good CRO consultant spots these in seconds — so I taught an LLM to do the same, structured it into a repeatable audit, and wrapped it in a clean UI anyone can use.

It's a practical demonstration of an **end-to-end AI product**: web scraping → structured prompt engineering → a provider-agnostic LLM layer → a polished, responsive frontend.

## What it does

- **Conversion score (0–100)** with a one-line verdict on the page's biggest problem.
- **Categorized findings** across Headline & Value Prop, CTA, Trust & Social Proof, Clarity, and Visual Structure — each tagged `critical` / `warning` / `good`, each with a specific fix.
- **Copy rewrites** — a stronger headline, subheadline, and CTA, written for *that* page.
- **Quick wins** — the fastest high-impact changes.

## How it works

```
URL ──▶ Scraper ──▶ Structured page snapshot ──▶ LLM (CRO prompt) ──▶ JSON audit ──▶ UI
        (httpx +     (headline, CTAs, trust       (Ollama OR Groq,
         BeautifulSoup) signals, copy, stats)       one-line switch)
```

The scraper extracts only conversion-relevant signals (not raw HTML), keeping the prompt tight and the analysis focused. The **LLM layer is provider-agnostic** — the analyzer never knows or cares whether it's talking to a local or cloud model.

## Tech stack

| Layer | Choice |
|-------|--------|
| Backend | Python, FastAPI, httpx (async) |
| Scraping | BeautifulSoup |
| AI | Ollama (local) or Groq (cloud) — swappable |
| Frontend | Vanilla HTML/CSS/JS (zero build step) |

## Quick start

**Prerequisites:** Python 3.11+ and [Ollama](https://ollama.com) installed.

```bash
# 1. Clone & enter
git clone https://github.com/Molanabatman/roast-my-landing-page.git
cd roast-my-landing-page

# 2. Create a virtual environment & install
python -m venv .venv
source .venv/Scripts/activate    # Windows (Git Bash)
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

# 3. Configure
cp .env.example .env

# 4. Pull the local model (free, ~2GB)
ollama pull qwen2.5:3b

# 5. Run
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** and paste a URL.

## Going faster (and public): Groq

A local model on a laptop is free but slow (and can't serve the public internet). For a fast, deployable demo, switch to Groq's free tier:

1. Get a free API key at [console.groq.com](https://console.groq.com) (no card required).
2. In `.env`:
   ```env
   LLM_PROVIDER=groq
   GROQ_API_KEY=your_key_here
   ```
3. Restart. Same audit, ~3 seconds instead of minutes.

## Project structure

```
app/
  config.py     # env-driven settings + active-engine label
  llm.py        # provider-agnostic LLM layer (Ollama / Groq)
  scraper.py    # fetch + extract conversion signals
  analyzer.py   # CRO prompt, JSON contract, defensive parsing
  main.py       # FastAPI routes + static serving
static/
  index.html    # UI
  style.css     # dark, responsive design
  app.js        # fetch + render (score ring, findings, rewrites)
```

## Roadmap

- [ ] PDF / shareable report export
- [ ] Side-by-side comparison of two URLs
- [ ] Screenshot capture for visual analysis
- [ ] Batch mode (audit a list of URLs)

## License

MIT — free to use, learn from, and build on.
