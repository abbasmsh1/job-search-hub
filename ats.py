"""ATS keyword score: how many of a posting's skill terms the tailored CV contains.

Posting text is fetched once and cached as cvs/<n>_<company>/jd.txt; the score is cached as ats.json beside it.
ponytail: fixed skill vocabulary, no stemming or synonyms beyond the aliases below; swap for an LLM screen
(the hiring-panel's automated screen) if keyword coverage stops tracking real callbacks.
"""
import html
import ipaddress
import json
import re
import socket
import urllib.parse
import urllib.request
from pathlib import Path

APPS = Path.home() / "applications"
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"}

# term -> regex alternatives (lowercase text). Kept to skills an ATS would actually filter on.
VOCAB = {
    "python": r"python", "typescript": r"typescript", "javascript": r"javascript|\bjs\b", "java": r"\bjava\b",
    "go": r"\bgolang\b", "rust": r"\brust\b", "c++": r"c\+\+", "sql": r"\bsql\b", "bash": r"\bbash\b|shell script",
    "pytorch": r"pytorch", "tensorflow": r"tensorflow", "keras": r"\bkeras\b", "scikit-learn": r"scikit|sklearn",
    "hugging face": r"hugging ?face", "transformers": r"transformer", "pandas": r"\bpandas\b",
    "numpy": r"\bnumpy\b", "spark": r"\bspark\b|pyspark", "airflow": r"airflow", "dbt": r"\bdbt\b",
    "llm": r"\bllms?\b|large language model", "rag": r"\brag\b|retrieval.augmented", "agents": r"\bagents?\b|agentic",
    "prompt engineering": r"prompt", "fine-tuning": r"fine.?tun", "lora": r"\blora\b|qlora|peft", "rlhf": r"rlhf|\bdpo\b",
    "evaluation": r"\bevals?\b|evaluation", "embeddings": r"embedding",
    "vector database": r"vector (db|database|store)|pinecone|weaviate|qdrant|pgvector|faiss|chroma",
    "langchain": r"langchain", "langgraph": r"langgraph", "llamaindex": r"llama.?index", "openai": r"openai|\bgpt",
    "claude": r"claude|anthropic", "mcp": r"\bmcp\b|model context protocol", "nlp": r"\bnlp\b|natural language",
    "computer vision": r"computer vision|opencv|image segmentation", "deep learning": r"deep learning",
    "machine learning": r"machine learning|\bml\b", "time series": r"time.series|forecast",
    "mlops": r"mlops|ml ops", "mlflow": r"mlflow", "kubeflow": r"kubeflow", "model serving": r"model serving|inference|vllm|triton",
    "fastapi": r"fastapi", "flask": r"\bflask\b", "django": r"django", "node.js": r"node\.?js", "nestjs": r"nest\.?js",
    "react": r"\breact\b", "rest api": r"\brest\b|restful|\bapis?\b", "graphql": r"graphql", "microservices": r"microservice",
    "docker": r"docker|container", "kubernetes": r"kubernetes|\bk8s\b", "terraform": r"terraform",
    "ci/cd": r"ci/cd|gitlab ci|github actions|jenkins|continuous integration",
    "git": r"\bgit\b|gitlab|github", "linux": r"linux", "aws": r"\baws\b|amazon web services|sagemaker",
    "gcp": r"\bgcp\b|google cloud|vertex", "azure": r"azure", "postgresql": r"postgres", "mongodb": r"mongo",
    "redis": r"redis", "elasticsearch": r"elasticsearch", "kafka": r"kafka", "security": r"security|cyber|sécurité",
    "soc": r"\bsoc\b|siem", "iso 27001": r"27001", "scraping": r"scrap", "data pipelines": r"pipeline|\betl\b",
    "statistics": r"statisti", "a/b testing": r"a/b test", "agile": r"agile|scrum",
    "french": r"french|français", "english": r"english|anglais",
}
_RX = {k: re.compile(v) for k, v in VOCAB.items()}


def terms(text):
    t = text.lower()
    return {k for k, rx in _RX.items() if rx.search(t)}


def score(cv_text, jd_text):
    want = terms(jd_text)
    if len(want) < 4:
        return None  # posting too thin (or the fetch hit a login wall) to score fairly
    have = terms(cv_text)
    return {"score": round(100 * len(want & have) / len(want)), "matched": sorted(want & have), "missing": sorted(want - have)}


def strip_html(h):
    h = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", " ", h)
    return re.sub(r"\s+", " ", html.unescape(h)).strip()


def tex_text(tex):
    tex = re.sub(r"(?m)(?<!\\)%.*$", "", tex)
    tex = re.sub(r"\\[a-zA-Z@]+\*?(\[[^\]]*\])?", " ", tex)
    return re.sub(r"[{}\\$&]", " ", tex)


def _public(url):
    """Tracker URLs are untrusted: only http(s) to hosts that resolve to public addresses (no file://, ftp://,
    localhost, LAN or cloud-metadata targets). ponytail: checks at resolve time, a DNS rebind between check and
    connect is not covered; pin the resolved IP if that ever matters."""
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError(f"not an http(s) URL: {url[:80]}")
    host = urllib.parse.urlsplit(url).hostname or ""
    try:
        addrs = {ipaddress.ip_address(a[4][0].split("%")[0]) for a in socket.getaddrinfo(host, None)}
    except (socket.gaierror, ValueError) as e:
        raise ValueError(f"cannot resolve {host}: {e}")
    if not addrs or not all(a.is_global for a in addrs):
        raise ValueError(f"refusing non-public host {host}")


class _HttpOnlyRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _public(newurl)  # redirects get the same check, or a public page could bounce the fetch inward
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = urllib.request.build_opener(_HttpOnlyRedirect)


def _get(url, timeout=15):
    _public(url)
    req = urllib.request.Request(url, headers=UA)
    with _OPENER.open(req, timeout=timeout) as r:
        return r.read(3_000_000).decode("utf-8", errors="replace")


def fetch_posting(url):
    """Posting text for an apply URL, using the board's public API where there is one."""
    m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        board = json.loads(_get(f"https://api.ashbyhq.com/posting-api/job-board/{m[1]}"))
        for j in board.get("jobs", []):
            if j.get("id") == m[2] or m[2] in (j.get("jobUrl") or ""):
                return j.get("descriptionPlain") or strip_html(j.get("descriptionHtml") or "")
        return ""
    m = re.search(r"jobs\.(eu\.)?lever\.co/([^/?#]+)/([0-9a-f-]{36})", url)
    if m:
        host = "api.eu.lever.co" if m[1] else "api.lever.co"
        j = json.loads(_get(f"https://{host}/v0/postings/{m[2]}/{m[3]}"))
        lists = " ".join(f'{x.get("text", "")} {strip_html(x.get("content", ""))}' for x in j.get("lists", []))
        return f'{j.get("text", "")} {j.get("descriptionPlain", "")} {lists} {j.get("additionalPlain", "")}'
    m = re.search(r"greenhouse\.io/([^/?#&]+)/jobs/(\d+)", url)
    if m:
        j = json.loads(_get(f"https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}"))
        return f'{j.get("title", "")} {strip_html(html.unescape(j.get("content", "")))}'
    m = re.search(r"linkedin\.com/jobs/view/(?:[^/?#]*-)?(\d+)", url)
    if m:
        return strip_html(_get(f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{m[1]}"))
    return strip_html(_get(url))


def cv_text_for(cv_file):
    """Text of a tracker row's tailored CV, from the .tex beside its PDF."""
    tex = (APPS / cv_file).with_suffix(".tex") if cv_file else None
    return tex_text(tex.read_text(errors="replace")) if tex and tex.exists() else ""


def ats_for(row, fetch=True):
    """Cached score dict for a tracker row; computes it (one network fetch) when allowed. None when not scorable."""
    if not row.get("CV file"):
        return None
    folder = (APPS / row["CV file"]).parent
    if folder.name == "moderncv":  # the alternate CV sits one level down; posting and score live beside the cvgen.py CV
        folder = folder.parent
    cache = folder / "ats.json"
    jd = folder / "jd.txt"
    stale = cache.exists() and jd.exists() and jd.stat().st_mtime > cache.stat().st_mtime  # agent saved a newer posting
    if cache.exists() and not stale:
        try:
            return json.loads(cache.read_text())
        except ValueError:
            pass
    if not fetch or not folder.exists() or not cv_text_for(row["CV file"]):
        return None
    try:
        if not jd.exists() or not jd.read_text().strip():
            if not row.get("Apply URL"):
                return None
            jd.write_text(fetch_posting(row["Apply URL"]))
        res = score(cv_text_for(row["CV file"]), jd.read_text(errors="replace")) or {"score": None, "error": "posting too thin to score"}
    except Exception as e:  # dead link, login wall, API change: cache it so the worker does not refetch forever
        res = {"score": None, "error": str(e)[:200]}
    cache.write_text(json.dumps(res))
    return res


if __name__ == "__main__":
    cv = "Python FastAPI LangGraph RAG Docker PyTorch LLM agents MongoDB English French"
    jd = "We need Python, FastAPI, Kubernetes, LLM and RAG experience. Docker and AWS a plus. English required."
    s = score(cv, jd)
    assert s["missing"] == ["aws", "kubernetes"], s
    assert s["score"] == 75, s  # 6 of 8 posting terms
    assert score(cv, "Great team, apply now") is None
    assert "python" in terms(tex_text(r"\textbf{Python} \& \emph{FastAPI} % kubernetes"))
    assert "kubernetes" not in terms(tex_text(r"% kubernetes only in a comment"))
    f = APPS / "cvs" / "x_test" / "moderncv" / "CV.pdf"
    assert ats_for({"CV file": str(f.relative_to(APPS)), "Apply URL": ""}, fetch=False) is None  # no folder, no crash
    for bad in ("file:///etc/passwd", "http://127.0.0.1:8765/api/state", "http://localhost/", "http://169.254.169.254/", "http://10.0.0.1/"):
        try:
            _public(bad)
            raise AssertionError(f"allowed {bad}")
        except ValueError:
            pass
    print("ats: OK")
