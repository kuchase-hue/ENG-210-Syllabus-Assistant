import os
from flask import Flask, request, jsonify, render_template_string, send_from_directory, abort
from PyPDF2 import PdfReader
from rapidfuzz import process, fuzz
import pathlib

app = Flask(__name__)

DATA_DIR = pathlib.Path(__file__).parent / "data"
SYLLABUS_FILENAME = os.environ.get("SYLLABUS_FILENAME", "ENG_210_Syllabus.pdf")
SYLLABUS_PATH = DATA_DIR / SYLLABUS_FILENAME

def load_pdf_pages(path):
    if not path.exists():
        return []
    reader = PdfReader(str(path))
    pages = []
    for i, p in enumerate(reader.pages):
        text = p.extract_text() or ""
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        pages.append({
            "page_number": i + 1,
            "lines": lines,
        })
    return pages

PAGES = load_pdf_pages(SYLLABUS_PATH)
INDEX = []

for pg in PAGES:
    for idx, line in enumerate(pg["lines"]):
        prev_line = pg["lines"][idx-1] if idx-1 >= 0 else ""
        next_line = pg["lines"][idx+1] if idx+1 < len(pg["lines"]) else ""
        context = " ".join([prev_line, line, next_line]).strip()
        INDEX.append({
            "text": line,
            "context": context,
            "page": pg["page_number"]
        })

def search_syllabus(query, limit=6):
    choices = [item["context"] for item in INDEX]
    results = process.extract(query, choices, scorer=fuzz.token_set_ratio, limit=limit)
    hits = []
    for _, score, idx in results:
        if score >= 45:
            item = INDEX[idx]
            hits.append({
                "score": int(score),
                "matched_line": item["text"],
                "context": item["context"],
                "page": item["page"]
            })
    return hits

@app.route("/")
def ui():
    return render_template_string("""
    <h2>ENG 210 — Syllabus Q&A</h2>
    <p>This tool searches the official syllabus and returns exact quotes.</p>
    <input id="q" style="width:70%" placeholder="Ask a syllabus question..." />
    <button onclick="ask()">Search</button>
    <a href="/download" target="_blank">Open full syllabus</a>
    <div id="out"></div>
    <script>
    async function ask(){
        const q=document.getElementById('q').value;
        const r=await fetch('/api/search',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:q})});
        const js=await r.json();
        document.getElementById('out').innerHTML = js.results?.length
          ? js.results.map(r=>`<p><strong>Page ${r.page}</strong>: ${r.context}</p>`).join('')
          : '<p>No relevant syllabus text found.</p>';
    }
    </script>
    """)

@app.route("/api/search", methods=["POST"])
def api_search():
    q = request.json.get("query","").strip()
    return jsonify({"results": search_syllabus(q)})

@app.route("/download")
def download():
    return send_from_directory(str(DATA_DIR), SYLLABUS_PATH.name, as_attachment=False)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
