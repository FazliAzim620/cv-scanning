from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from typing import Dict, List, Tuple
import io
import re
import math
import numpy as np
from datetime import datetime
from collections import defaultdict

# ---------- Text extraction deps ----------
import fitz  # PyMuPDF
from docx import Document  # python-docx
from PIL import Image
try:
    import pytesseract  # OCR fallback
    TESS_AVAILABLE = True
except Exception:
    TESS_AVAILABLE = False

# ---------- NLP / Scoring ----------
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.feature_extraction.text import TfidfVectorizer
from rapidfuzz import fuzz, process

# --------------------------------
# App & CORS
# --------------------------------
app = FastAPI(title="CV–JD Matcher", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------------------------------
# Models & Skill Hints
# --------------------------------
def load_st_model():
    # Prefer a stronger model; fall back to MiniLM if unavailable
    try:
        return SentenceTransformer("all-mpnet-base-v2")
    except Exception:
        return SentenceTransformer("all-MiniLM-L6-v2")

model = load_st_model()

TECHNICAL_SKILLS = [
    'python', 'java', 'javascript', 'react', 'angular', 'vue', 'node', 'node.js', 'django', 'flask',
    'mysql', 'postgresql', 'mongodb', 'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'git',
    'machine learning', 'data science', 'artificial intelligence', 'deep learning', 'nlp',
    'html', 'css', 'typescript', 'express', 'spring boot', 'microservices',
    'agile', 'scrum', 'devops', 'ci/cd', 'jenkins', 'terraform', 'pandas', 'numpy', 'sklearn',
    'next.js', 'redux', 'tailwind', 'graphql', 'rest', 'fastapi', 'opencv', 'pytorch', 'tensorflow',
    'spark', 'hadoop', 'airflow', 'serverless', 'lambda', 's3', 'ec2', 'rds', 'cloudformation'
]

# Skill aliases to catch wording variations
SKILL_ALIASES = {
    "node": ["nodejs", "node.js", "node js"],
    "react": ["reactjs", "react.js", "react js"],
    "next.js": ["nextjs", "next js"],
    "ci/cd": ["cicd", "ci cd"],
    "machine learning": ["ml"],
    "natural language processing": ["nlp"],
    "postgresql": ["postgres", "postgre sql"],
    "microservices": ["micro services"],
    "aws": ["amazon web services"],
    "gcp": ["google cloud", "google cloud platform"],
    "azure": ["microsoft azure"],
    "serverless": ["aws lambda", "lambda"],
    "sklearn": ["scikit-learn", "scikit learn"],
    "tailwind": ["tailwindcss", "tailwind css"],
}

STOP_SKILL_TERMS = set([
    'experience', 'years', 'year', 'requirement', 'requirements', 'responsibilities', 'responsibility',
    'role', 'roles', 'team', 'work', 'working', 'environment', 'ability', 'skills', 'skill', 'knowledge',
    'preferred', 'plus', 'benefit', 'benefits', 'qualification', 'qualifications', 'about', 'job',
    'description', 'company', 'our', 'we', 'you', 'us', 'strong', 'communication', 'problem', 'solving',
    'etc', 'including', 'must', 'should', 'will', 'good', 'great', 'excellent', 'understanding', 'familiar',
    'using', 'use', 'proficiency', 'proficient', 'required', 'capabilities', 'nice', 'have'
])

# --------------------------------
# Utilities
# --------------------------------
NUM_WORDS = {
    "zero":0, "one":1, "two":2, "three":3, "four":4, "five":5,
    "six":6, "seven":7, "eight":8, "nine":9, "ten":10, "eleven":11, "twelve":12,
}

SECTION_HEADERS = [
    "summary", "profile", "experience", "work experience", "professional experience",
    "projects", "skills", "technical skills", "education", "certifications", "achievements"
]

def safe_lower(s: str) -> str:
    return s.lower() if isinstance(s, str) else s

def normalize_text(s: str) -> str:
    s = re.sub(r'\s+', ' ', s or ' ')
    # keep tech punctuation but normalize case
    s = s.strip()
    return s

# --------------------------------
# Text Extraction
# --------------------------------
def extract_text_from_pdf(file_bytes: bytes) -> str:
    """
    Extract text from PDF with OCR fallback for scanned pages.
    """
    text_parts: List[str] = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            # Try layout-aware text first
            page_text = page.get_text("blocks")
            if page_text and len(page_text) > 0:
                # Reorder blocks by y, then x for more natural reading order
                blocks = sorted(page_text, key=lambda b: (b[1], b[0]))
                joined = " ".join(b[4] for b in blocks if isinstance(b, (list, tuple)) and len(b) >= 5)
                if joined.strip():
                    text_parts.append(joined)
                    continue

            # Fallback to plain text
            plain_text = page.get_text("text") or ""
            if plain_text.strip():
                text_parts.append(plain_text)
                continue

            # OCR fallback (scanned)
            if TESS_AVAILABLE:
                pix = page.get_pixmap()
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                ocr_text = pytesseract.image_to_string(img)
                if ocr_text.strip():
                    text_parts.append(ocr_text)

    text = normalize_text(" ".join(text_parts)).lower()
    # Keep important punctuation for tech terms
    text = re.sub(r'[^\w\s\-\+\#\.\,\/]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_text_from_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    parts = [p.text for p in doc.paragraphs]
    # Include tables text as well
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                parts.append(cell.text)
    text = normalize_text(" ".join(parts)).lower()
    text = re.sub(r'[^\w\s\-\+\#\.\,\/]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_text_from_txt(file_bytes: bytes) -> str:
    try:
        text = file_bytes.decode("utf-8", errors="ignore")
    except Exception:
        text = file_bytes.decode("latin-1", errors="ignore")
    text = normalize_text(text).lower()
    text = re.sub(r'[^\w\s\-\+\#\.\,\/]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

def extract_cv_text(file: UploadFile) -> str:
    name = (file.filename or "").lower()
    raw = file.file.read()
    file.file.seek(0)
    if name.endswith(".pdf"):
        return extract_text_from_pdf(raw)
    if name.endswith(".docx"):
        return extract_text_from_docx(raw)
    if name.endswith(".txt"):
        return extract_text_from_txt(raw)
    # Default: try PDF first, then DOCX, then TXT decoding
    try:
        return extract_text_from_pdf(raw)
    except Exception:
        try:
            return extract_text_from_docx(raw)
        except Exception:
            return extract_text_from_txt(raw)

# --------------------------------
# Sectioning (for contextual boosts)
# --------------------------------
def split_sections(text: str) -> Dict[str, str]:
    lower = text.lower()
    # Simple rule-based split by header keywords
    positions = []
    for header in SECTION_HEADERS:
        for m in re.finditer(rf'\b{re.escape(header)}\b', lower):
            positions.append((m.start(), header))
    positions.sort()
    if not positions:
        return {"full": text}
    sections = {}
    for i, (start, header) in enumerate(positions):
        end = positions[i + 1][0] if i + 1 < len(positions) else len(text)
        sections[header] = text[start:end].strip()
    return sections or {"full": text}

# --------------------------------
# Skill Extraction
# --------------------------------
def extract_candidate_skills_from_jd(jd_text: str, top_k: int = 40) -> List[str]:
    token_pattern = r"(?u)[a-zA-Z0-9][a-zA-Z0-9\+\#\.\-]{1,}"
    vectorizer = TfidfVectorizer(
        stop_words='english',
        ngram_range=(1, 2),
        token_pattern=token_pattern,
        max_features=1500,
    )
    tfidf = vectorizer.fit_transform([jd_text])
    feature_names = np.array(vectorizer.get_feature_names_out())
    scores = tfidf.toarray()[0]

    top_indices = scores.argsort()[::-1]
    candidates: List[str] = []
    for idx in top_indices:
        term = feature_names[idx].strip().lower()
        if len(candidates) >= top_k:
            break
        if term in STOP_SKILL_TERMS or len(term) < 2:
            continue
        looks_like_tech = any(ch in term for ch in ['.', '+', '#', '-', '/']) or term in TECHNICAL_SKILLS
        is_two_word = ' ' in term
        if looks_like_tech or is_two_word:
            candidates.append(term)

    # Fallback to known hints present in JD
    jd_lower = jd_text.lower()
    for hint in TECHNICAL_SKILLS:
        if hint in jd_lower and hint not in candidates:
            candidates.append(hint)
            if len(candidates) >= top_k:
                break

    # Expand aliases
    expanded = set(candidates)
    for base, aliases in SKILL_ALIASES.items():
        if base in expanded or any(a in jd_lower for a in aliases):
            expanded.add(base)
            expanded.update(aliases)
    return list(expanded)

def fuzzy_contains(haystack: str, needle: str, threshold: int = 86) -> bool:
    if needle in haystack:
        return True
    # Try partial/fuzzy
    return fuzz.partial_ratio(needle, haystack) >= threshold

def extract_skills(text: str, candidates: List[str]) -> List[str]:
    text_lower = text.lower()
    found = set()
    for skill in candidates:
        if not skill:
            continue
        skill_l = skill.lower()
        if fuzzy_contains(text_lower, skill_l):
            found.add(skill_l)
        else:
            # Check aliases
            for base, aliases in SKILL_ALIASES.items():
                if skill_l == base or skill_l in aliases:
                    if any(fuzzy_contains(text_lower, a) for a in [base] + aliases):
                        found.add(base)
                        break
    return list(found)

# --------------------------------
# Experience Extraction
# --------------------------------
DATE_PAT1 = r'(?P<mon1>(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*)?\s*(?P<yr1>(?:20|19)\d{2})'
DATE_PAT2 = r'(?P<mon2>(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*)?\s*(?P<yr2>(?:20|19)\d{2})'
def parse_year(s: str) -> int:
    try:
        y = int(s)
        if 1970 <= y <= datetime.now().year + 1:
            return y
    except Exception:
        pass
    return None

def extract_experience_years(text: str) -> int:
    t = text.lower()

    # 1) Explicit "X years" (numbers + words)
    years = []
    for m in re.findall(r'(\d+)\+?\s*(?:years?|yrs?)', t):
        try:
            years.append(int(m))
        except Exception:
            pass
    for m in re.findall(r'\b(' + '|'.join(NUM_WORDS.keys()) + r')\b\s*(?:years?|yrs?)', t):
        years.append(NUM_WORDS.get(m, 0))

    # 2) Date ranges: e.g., "Jan 2019 - Mar 2022", "2015 to Present"
    ranges = []
    range_regex = re.compile(rf'{DATE_PAT1}\s*(?:-|–|to)\s*(?:(?P<present>present|current)|{DATE_PAT2})', re.IGNORECASE)
    for m in range_regex.finditer(t):
        gd = m.groupdict()
        start_year = parse_year(gd.get('yr1'))
        if gd.get('present'):
            end_year = datetime.now().year
        else:
            end_year = parse_year(gd.get('yr2'))
        if start_year and end_year and end_year >= start_year:
            ranges.append(end_year - start_year)

    if ranges:
        years.append(sum(ranges))  # conservative: sum of ranges (can tweak to max(ranges))

    return max(years) if years else 0

# --------------------------------
# Similarity & Scoring
# --------------------------------
def compute_similarity_and_breakdown(cv_text: str, jd_text: str) -> Tuple[float, Dict]:
    # Embedding similarity
    embeddings = model.encode([cv_text, jd_text], normalize_embeddings=True)
    semantic_score = float(cosine_similarity([embeddings[0]], [embeddings[1]])[0][0])

    # Keyword / TF-IDF similarity
    try:
        vectorizer = TfidfVectorizer(stop_words='english', ngram_range=(1, 2), max_features=800)
        tfidf_matrix = vectorizer.fit_transform([cv_text, jd_text])
        keyword_score = float(cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0])
    except Exception:
        keyword_score = 0.0

    # JD-driven skills
    jd_skill_candidates = extract_candidate_skills_from_jd(jd_text, top_k=40)
    cv_sections = split_sections(cv_text)
    cv_skills_found_global = set(extract_skills(cv_text, jd_skill_candidates))

    # Section-aware boost: look specifically in "skills" and "experience" sections
    section_hits = defaultdict(set)
    for sec_name in ["skills", "technical skills", "experience", "work experience", "professional experience"]:
        sec_text = cv_sections.get(sec_name, "")
        if sec_text:
            section_hits[sec_name] = set(extract_skills(sec_text, jd_skill_candidates))

    jd_skills_set = set([s.lower() for s in jd_skill_candidates])
    if jd_skills_set:
        skills_match = len(cv_skills_found_global & jd_skills_set) / len(jd_skills_set)
    else:
        skills_match = 0.0

    # Experience
    cv_exp = extract_experience_years(cv_text)
    jd_exp = extract_experience_years(jd_text)
    if jd_exp > 0:
        if cv_exp >= jd_exp:
            exp_score = 1.0
        elif cv_exp >= jd_exp * 0.8:
            exp_score = 0.8
        else:
            exp_score = max(0.0, cv_exp / jd_exp)
    else:
        exp_score = 0.5  # neutral

    # Dynamic weights
    # If JD heavily lists skills, weigh skills more.
    jd_skill_density = min(1.0, len(jd_skills_set) / 30.0)  # heuristic
    has_exp_req = jd_exp > 0

    weights = {
        "semantic": 0.25,
        "keywords": 0.25,
        "skills": 0.35 + 0.10 * jd_skill_density,  # up to +0.10
        "experience": 0.15 if has_exp_req else 0.05
    }
    # Normalize weights to 1.0
    s = sum(weights.values())
    for k in weights:
        weights[k] /= s

    # Section bonus: if skills found in SKILLS section, give small bump
    skills_section_bonus = 0.0
    if section_hits["skills"] or section_hits["technical skills"]:
        # up to +0.03
        skills_section_bonus = min(0.03, 0.01 * len((section_hits["skills"] | section_hits["technical skills"]) & jd_skills_set))

    final_score = (
        semantic_score * weights["semantic"] +
        keyword_score * weights["keywords"] +
        skills_match * weights["skills"] +
        exp_score * weights["experience"]
    )
    final_score = min(1.0, final_score + skills_section_bonus)

    breakdown = {
        'semantic': semantic_score,
        'keywords': keyword_score,
        'skills': skills_match,
        'experience': exp_score,
        'matched_skills': sorted(list(cv_skills_found_global & jd_skills_set)),
        'missing_skills': sorted(list(jd_skills_set - cv_skills_found_global)),
        'cv_experience': cv_exp,
        'required_experience': jd_exp,
        'weights': weights,
        'skills_section_hits': sorted(list(section_hits["skills"] | section_hits["technical skills"])),
        'experience_section_hits': sorted(list(section_hits["experience"] | section_hits["work experience"] | section_hits["professional experience"])),
    }
    return final_score, breakdown

def generate_explanation(score: float, breakdown: Dict) -> str:
    if score > 0.82:
        base_msg = "Excellent match — the CV closely aligns with the job description."
    elif score > 0.68:
        base_msg = "Good match — the CV meets most core requirements."
    elif score > 0.52:
        base_msg = "Fair match — relevant overlap but with notable gaps."
    elif score > 0.38:
        base_msg = "Weak match — limited alignment with the JD."
    else:
        base_msg = "Poor match — minimal relevance to the JD."

    details = []
    if breakdown['matched_skills']:
        details.append(f"Matched skills: {', '.join(breakdown['matched_skills'][:6])}")
    if breakdown['missing_skills']:
        details.append(f"Missing key skills: {', '.join(breakdown['missing_skills'][:6])}")
    cvy = breakdown.get('cv_experience', 0)
    jdy = breakdown.get('required_experience', 0)
    if jdy > 0:
        if cvy >= jdy:
            details.append(f"Experience met ({cvy}y vs required {jdy}y)")
        else:
            details.append(f"Experience gap ({cvy}y vs required {jdy}y)")
    if breakdown.get("skills_section_hits"):
        details.append("Skills explicitly listed in CV skills section")

    return base_msg + (" | " + " | ".join(details) if details else "")

def build_detailed_analysis(similarity_score: float, breakdown: Dict) -> Dict:
    score_breakdown = {
        "Semantic Similarity": round(breakdown['semantic'] * 100),
        "Keyword Similarity": round(breakdown['keywords'] * 100),
        "Skills Match": round(breakdown['skills'] * 100),
        "Experience Match": round(breakdown['experience'] * 100),
    }

    strengths: List[str] = []
    weaknesses: List[str] = []
    recommendations: List[str] = []

    if breakdown['semantic'] >= 0.7:
        strengths.append("Strong semantic alignment between CV and job description")
    else:
        weaknesses.append("Low semantic similarity between CV and job description")
        recommendations.append("Tailor your summary and responsibilities bullets to mirror key JD phrases")

    if breakdown['skills'] >= 0.7:
        strengths.append("Good coverage of required technical skills")
    else:
        if breakdown['missing_skills']:
            weaknesses.append(f"Missing skills: {', '.join(breakdown['missing_skills'][:6])}")
            recommendations.append("Add projects/experience bullets demonstrating the missing skills")
        else:
            weaknesses.append("Skills coverage could be improved")
            recommendations.append("Add a dedicated ‘Technical Skills’ section listing key technologies from the JD")

    exp_score = breakdown['experience']
    if exp_score >= 1.0:
        strengths.append("Experience meets or exceeds requirement")
    elif exp_score >= 0.8:
        strengths.append("Experience is close to the requirement")
        recommendations.append("Emphasize total relevant years prominently (e.g., in the summary line)")
    else:
        weaknesses.append("Experience appears below the requirement")
        recommendations.append("Include quantifiable outcomes to offset experience gap (metrics, scale, impact)")

    if breakdown.get("skills_section_hits"):
        strengths.append("Key skills are explicitly visible in the Skills section")

    return {
        "score_breakdown": score_breakdown,
        "strengths": strengths,
        "weaknesses": weaknesses,
        "recommendations": recommendations,
    }

# --------------------------------
# API
# --------------------------------
@app.post("/score")
async def score_candidate(
    cv: UploadFile = File(...),
    job_description: UploadFile = File(...)
):
    try:
        # Read JD as text (support txt/pdf/docx)
        jd_bytes = await job_description.read()
        if (job_description.filename or "").lower().endswith(".pdf"):
            jd_text = extract_text_from_pdf(jd_bytes)
        elif (job_description.filename or "").lower().endswith(".docx"):
            jd_text = extract_text_from_docx(jd_bytes)
        else:
            jd_text = extract_text_from_txt(jd_bytes)

        # Read CV (any supported format)
        cv_text = extract_cv_text(cv)

        if not cv_text or not jd_text:
            return {
                "success": False,
                "score": 0,
                "explanation": "One or both inputs are empty. Please try again with valid files.",
            }

        # Compute similarity
        similarity_score, breakdown = compute_similarity_and_breakdown(cv_text, jd_text)

        final_score = round(similarity_score * 100)
        explanation = generate_explanation(similarity_score, breakdown)
        detailed_analysis = build_detailed_analysis(similarity_score, breakdown)

        return {
            "success": True,
            "score": final_score,
            "explanation": explanation,
            "detailed_analysis": detailed_analysis,
            "breakdown": {
                "semantic_similarity": round(breakdown['semantic'] * 100),
                "keyword_similarity": round(breakdown['keywords'] * 100),
                "skills_match": round(breakdown['skills'] * 100),
                "experience_match": round(breakdown['experience'] * 100),
                "weights_used": breakdown['weights'],
            },
            "details": {
                "matched_skills": breakdown['matched_skills'],
                "missing_skills": breakdown['missing_skills'][:8],
                "skills_section_hits": breakdown.get("skills_section_hits", []),
                "experience_section_hits": breakdown.get("experience_section_hits", []),
                "candidate_experience_years": breakdown['cv_experience'],
                "required_experience_years": breakdown['required_experience'],
                "ocr_used": TESS_AVAILABLE,  # indicates OCR capability available
            }
        }

    except Exception as e:
        return {
            "success": False,
            "score": 0,
            "explanation": f"Error processing files: {str(e)}"
        }
