# Landing Page Personalizer · Troopod Assignment

Aligns landing page copy to ad creatives using AI (Gemini 1.5 Flash).

## Setup (local)

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Add your Gemini API key to `.streamlit/secrets.toml`:
   ```
   GEMINI_API_KEY = "your-key-here"
   ```
   Get a free key at: https://aistudio.google.com/app/apikey

3. Run:
   ```
   streamlit run app.py
   ```

## Deploy to Streamlit Cloud (free)

1. Push this folder to a GitHub repo
2. Go to https://share.streamlit.io
3. Connect your repo, set `app.py` as the main file
4. In App Settings → Secrets, add:
   ```
   GEMINI_API_KEY = "your-key-here"
   ```
5. Deploy → you'll get a public URL

## How it works

```
Ad Image (upload/URL)
        ↓
[Agent 1: Ad Analyzer] — Gemini Vision
Extracts: headline, offer, CTA, tone, audience
        ↓
Landing Page URL
        ↓
[Agent 2: Page Fetcher] — requests + BeautifulSoup
Extracts: h1, h2, CTA button, first paragraph
        ↓
[Agent 3: CRO Personalizer] — Gemini (temp=0.3)
Rewrites ONLY: headline, subheadline, CTA, hero body
Returns structured JSON
        ↓
Side-by-side diff: Original vs Personalized
```
