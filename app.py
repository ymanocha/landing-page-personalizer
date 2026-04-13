import streamlit as st
import streamlit.components.v1 as components
import google.generativeai as genai
import requests
from bs4 import BeautifulSoup
import json
import base64
import copy
import time
from urllib.parse import urlparse

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Landing Page Personalizer · Troopod",
    page_icon="🎯",
    layout="wide"
)

# ── Gemini setup ──────────────────────────────────────────────────────────────
try:
    genai.configure(api_key=st.secrets["GEMINI_API_KEY"])
    model = genai.GenerativeModel("gemini-2.5-flash-lite")
except Exception:
    st.error("Add GEMINI_API_KEY to your Streamlit secrets.")
    st.stop()

# ── Core helpers ──────────────────────────────────────────────────────────────

def fetch_page_elements(url: str) -> dict:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; TroopodBot/1.0)"}
    try:
        resp = requests.get(url, headers=headers, timeout=12)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise RuntimeError(f"Could not fetch page: {e}")

    soup = BeautifulSoup(resp.text, "html.parser")

    parsed   = urlparse(url)
    base_url = f"{parsed.scheme}://{parsed.netloc}"
    if not soup.head:
        soup.insert(0, soup.new_tag("head"))
    soup.head.insert(0, soup.new_tag("base", href=base_url))

    def first_el(tags):
        for t in tags:
            el = soup.find(t)
            if el and el.get_text(strip=True):
                return el
        return None

    h1_el  = first_el(["h1"])
    h2_el  = first_el(["h2", "h3"])
    p_el   = first_el(["p"])
    cta_el = None
    for el in soup.find_all(["button", "a"]):
        t = el.get_text(strip=True)
        if 2 < len(t) < 60 and t.lower() not in ("menu", "home", "logo", "skip"):
            cta_el = el
            break

    return {
        "headline":    h1_el.get_text(" ", strip=True)        if h1_el  else "(not found)",
        "subheadline": h2_el.get_text(" ", strip=True)        if h2_el  else "(not found)",
        "cta_text":    cta_el.get_text(strip=True)            if cta_el else "(not found)",
        "hero_body":   p_el.get_text(" ", strip=True)[:350]   if p_el   else "(not found)",
        "_soup": soup,
    }


def _clean_soup(page_data: dict):
    soup = copy.deepcopy(page_data["_soup"])
    for tag in soup(["script", "noscript", "iframe"]):
        tag.decompose()
    return soup


def _find_elements(soup):
    def first_el(tags):
        for t in tags:
            el = soup.find(t)
            if el and el.get_text(strip=True):
                return el
        return None
    h1  = first_el(["h1"])
    h2  = first_el(["h2", "h3"])
    p   = first_el(["p"])
    cta = None
    for el in soup.find_all(["button", "a"]):
        t = el.get_text(strip=True)
        if 2 < len(t) < 60 and t.lower() not in ("menu", "home", "logo", "skip"):
            cta = el
            break
    return h1, h2, p, cta


def _banner(rows: list, bg: str, label: str) -> str:
    cells = "".join(
        f"<tr>"
        f"<td style='padding:3px 12px 3px 0;color:#666;font-size:12px;white-space:nowrap;vertical-align:top'>{k}</td>"
        f"<td style='padding:3px 0;font-size:13px;color:#111'>{v}</td>"
        f"</tr>"
        for k, v in rows
    )
    return (
        f'<div style="position:sticky;top:0;z-index:9999;background:{bg};'
        f'border-bottom:2px solid #ccc;padding:10px 16px;font-family:sans-serif">'
        f'<strong style="font-size:13px">{label}</strong>'
        f'<table style="margin-top:6px;border-collapse:collapse">{cells}</table>'
        f'</div>'
    )


def get_original_html(page_data: dict) -> str:
    soup = _clean_soup(page_data)
    h1, h2, p, cta = _find_elements(soup)
    banner = _banner([
        ("Headline",    h1.get_text(strip=True)[:100]  if h1  else "(not found)"),
        ("Subheadline", h2.get_text(strip=True)[:100]  if h2  else "(not found)"),
        ("CTA",         cta.get_text(strip=True)[:80]  if cta else "(not found)"),
        ("Hero body",   p.get_text(strip=True)[:120]+"…" if p else "(not found)"),
    ], bg="#f0f0f0", label="📄 ORIGINAL PAGE")
    if soup.body:
        soup.body.insert(0, BeautifulSoup(banner, "html.parser"))
    return str(soup)


def inject_copy(page_data: dict, result: dict) -> str:
    soup = _clean_soup(page_data)
    h1_el, h2_el, p_el, cta_el = _find_elements(soup)

    hl = "outline:3px solid #f5a623;outline-offset:4px;border-radius:4px;background:#fffbe6;"

    def safe_replace(el, new_text):
        if el and new_text and new_text not in ("", "(not found)"):
            el.clear()
            el.append(new_text)
            el["style"] = el.get("style", "") + hl

    safe_replace(h1_el,  result.get("headline"))
    safe_replace(h2_el,  result.get("subheadline"))
    safe_replace(p_el,   result.get("hero_body"))
    safe_replace(cta_el, result.get("cta_text"))

    body_preview = result.get("hero_body", "")
    if len(body_preview) > 120:
        body_preview = body_preview[:120] + "…"

    banner = _banner([
        ("Headline",    result.get("headline",    "(not found)")),
        ("Subheadline", result.get("subheadline", "(not found)")),
        ("CTA",         result.get("cta_text",    "(not found)")),
        ("Hero body",   body_preview),
    ], bg="#fff8e1", label="✅ PERSONALIZED — orange outline = changed element")
    if soup.body:
        soup.body.insert(0, BeautifulSoup(banner, "html.parser"))
    return str(soup)


def analyze_ad(image_b64: str, mime: str) -> dict:
    prompt = """Analyze this ad creative. Return ONLY valid JSON, no markdown, no backticks:
{"headline":"","offer":"","cta":"","tone":"","target_audience":"","key_message":""}"""
    response = model.generate_content(
        [prompt, {"mime_type": mime, "data": image_b64}]
    )
    raw = response.text.strip().replace("```json","").replace("```","").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError(f"Gemini returned invalid JSON.\nRaw: {raw[:300]}")


def personalize(ad: dict, page: dict) -> dict:
    prompt = f"""You are a senior CRO copywriter. A visitor clicked this ad and landed on this page.
Rewrite ONLY the 4 fields so the page matches the ad's offer and tone.
Apply CRO best practices: clarity, specificity, benefit-led copy, intent match.

AD: {json.dumps(ad)}

PAGE COPY:
- headline: {page['headline']}
- subheadline: {page['subheadline']}
- cta_text: {page['cta_text']}
- hero_body: {page['hero_body']}

Return ONLY valid JSON, no markdown:
{{"headline":"","subheadline":"","cta_text":"","hero_body":"","changes_rationale":""}}"""
    response = model.generate_content(
        prompt,
        generation_config=genai.types.GenerationConfig(temperature=0.3)
    )
    raw = response.text.strip().replace("```json","").replace("```","").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        raise ValueError(f"Gemini returned invalid JSON.\nRaw: {raw[:300]}")


# ── UI ────────────────────────────────────────────────────────────────────────
st.title("🎯 Landing Page Personalizer")
st.caption("Align landing page copy to your ad creative — powered by AI")
st.divider()

left, right = st.columns(2, gap="large")

with left:
    st.subheader("Step 1 · Ad Creative")
    mode = st.radio("Input method", ["Upload image", "Image URL"], horizontal=True)
    image_b64, image_mime = None, "image/jpeg"

    if mode == "Upload image":
        f = st.file_uploader("Upload your ad", type=["jpg","jpeg","png","webp"])
        if f:
            image_b64  = base64.b64encode(f.read()).decode()
            image_mime = f.type or "image/jpeg"
            st.image(f, use_container_width=True)
    else:
        ad_url = st.text_input("Ad image URL", placeholder="https://...")
        if ad_url:
            try:
                r = requests.get(ad_url, timeout=10)
                image_b64  = base64.b64encode(r.content).decode()
                image_mime = r.headers.get("Content-Type","image/jpeg").split(";")[0]
                st.image(ad_url, use_container_width=True)
            except Exception as e:
                st.warning(f"Couldn't load image: {e}")

with right:
    st.subheader("Step 2 · Landing Page")
    page_url = st.text_input("Landing page URL", placeholder="https://brand.com/page")

st.divider()

ready = bool(image_b64 and page_url)
if st.button("✨  Personalize this page", type="primary", disabled=not ready, use_container_width=True):

    with st.spinner("Analyzing ad creative…"):
        try:
            ad_data = analyze_ad(image_b64, image_mime)
        except Exception as e:
            st.error(f"Ad analysis failed: {e}")
            st.stop()

    with st.spinner("Fetching landing page…"):
        try:
            page_data = fetch_page_elements(page_url)
        except RuntimeError as e:
            st.error(str(e))
            st.stop()

    with st.spinner("Generating personalized copy…"):
        time.sleep(4)
        try:
            result = personalize(ad_data, page_data)
        except Exception as e:
            st.error(f"Personalization failed: {e}")
            st.stop()

    original_html    = get_original_html(page_data)
    personalized_html = inject_copy(page_data, result)

    st.success("Done! Compare original vs personalized below 👇")

    tab1, tab2 = st.tabs(["✅ Personalized page", "📄 Original page"])
    with tab1:
        components.html(personalized_html, height=720, scrolling=True)
    with tab2:
        components.html(original_html, height=720, scrolling=True)

    st.divider()

    st.subheader("📝 Copy changes at a glance")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Original**")
        st.markdown(f"**H1:** {page_data['headline']}")
        st.markdown(f"**H2:** {page_data['subheadline']}")
        st.markdown(f"**CTA:** {page_data['cta_text']}")
        st.markdown(f"**Body:** {page_data['hero_body']}")
    with col2:
        st.markdown("**Personalized**")
        st.markdown(f"**H1:** {result['headline']}")
        st.markdown(f"**H2:** {result['subheadline']}")
        st.markdown(f"**CTA:** {result['cta_text']}")
        st.markdown(f"**Body:** {result['hero_body']}")

    with st.expander("💡 Why these changes"):
        st.write(result["changes_rationale"])

    with st.expander("🔍 Ad analysis"):
        st.json(ad_data)