# GitHub Analyser — Submission for Q1

A GUI application developed using PySide6 for the task of internship candidate screening via their
GitHub repositories, with an embedded Gemini AI chatbot for analysis.

## Features

- Scrapes all public repositories for a given GitHub username (it can handle pagination)
- Displays results in an in-app table
- Exports an Excel spreadsheet (`.xlsx`) to any file location specified by the user
- AI chatbot using Gemini 3.5 Flash — ask questions about the repos (the question scope is defined in the task brief)
- Non-blocking UI — the scraping runs on a thread in the background

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure your Gemini API key

> Required only for the AI chatbot (Q1.2).  The scraper and Excel export work
> without a key.

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and replace `your_gemini_api_key_here` with your real key.
3. Get a free key at: https://aistudio.google.com/app/apikey

### 3. Run

---