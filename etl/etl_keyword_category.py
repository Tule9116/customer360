"""
ETL: Keyword → Category Mapping
================================
Tách riêng pipeline mapping keyword sang category.
Output: dim_keyword_category (CSV + Supabase)

Chạy độc lập, kết quả được tái sử dụng bởi etl_log_search.py.
"""

import json
import logging
import os
import re
import time
from typing import Optional

import pandas as pd
import requests

# ─── Config ───────────────────────────────────────────────────────────────────
OUTPUT_PATH    = os.getenv("OUTPUT_PATH", "/Users/TuLe/Data_Engineer/customer360/data")
OLLAMA_API_URL = os.getenv("OLLAMA_API_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL   = os.getenv("OLLAMA_MODEL", "llama3:8b")
OLLAMA_BATCH   = int(os.getenv("OLLAMA_BATCH", "25"))
MAX_BATCHES    = int(os.getenv("MAX_OLLAMA_BATCHES", "10"))
OLLAMA_TIMEOUT = 300

VALID_CATEGORIES = [
    "Action", "Romance", "Comedy", "Horror", "Animation",
    "Drama", "C Drama", "K Drama", "Sports", "Music",
    "Reality Show", "TV Channel", "News", "Other",
]

os.makedirs(OUTPUT_PATH, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.FileHandler(os.path.join(OUTPUT_PATH, "etl_keyword_category.log"), encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
log = logging.getLogger(__name__)

# ─── Dictionary & Regex ───────────────────────────────────────────────────────
KEYWORD_DICT: dict[str, str] = {
    "vtv": "TV Channel", "vtv1": "TV Channel", "vtv2": "TV Channel",
    "vtv3": "TV Channel", "vtv4": "TV Channel", "vtv6": "TV Channel",
    "htv": "TV Channel", "htv7": "TV Channel", "htv9": "TV Channel",
    "thvl": "TV Channel", "thvl1": "TV Channel", "thvl2": "TV Channel",
    "bóng đá": "Sports", "world cup": "Sports", "euro": "Sports",
    "champions league": "Sports", "la liga": "Sports", "premier league": "Sports",
    "tennis": "Sports", "sea games": "Sports", "chung kết": "Sports",
    "tin tức": "News", "thời sự": "News", "covid": "News",
    "running man": "Reality Show", "rap việt": "Reality Show",
    "the voice": "Reality Show", "masterchef": "Reality Show",
    "thử thách thần tượng": "Reality Show", "amazing race": "Reality Show",
    "nhạc": "Music", "mv": "Music", "concert": "Music", "ost": "Music",
    "chàng hậu": "K Drama", "kinnporche": "K Drama", "kdrama": "K Drama",
    "hàn quốc": "K Drama",
    "tinh hà xán lạn": "C Drama", "cô vợ bắt buộc": "C Drama",
    "cdrama": "C Drama", "trung quốc": "C Drama", "hoa ngữ": "C Drama",
    "cuộc chiến thượng lưu": "Drama", "thiên nga bóng đêm": "Drama",
    "tình yêu": "Romance", "love": "Romance", "romantic": "Romance",
    "anime": "Animation", "hoạt hình": "Animation",
    "fairy tail": "Animation", "one piece": "Animation",
    "naruto": "Animation", "doraemon": "Animation",
    "avatar": "Action", "marvel": "Action", "avengers": "Action",
    "liên minh công lý": "Action",
    "kinh dị": "Horror", "horror": "Horror", "zombie": "Horror",
    "hài": "Comedy", "comedy": "Comedy",
}

REGEX_PATTERNS: list[tuple[str, str]] = [
    (r"vtv\d|htv\d|thvl\d", "TV Channel"),
    (r"\b(bóng đá|football|world cup|champions|premier|sea games|chung kết)\b", "Sports"),
    (r"\b(running man|masterchef|rap việt|thần tượng|amazing race|the voice)\b", "Reality Show"),
    (r"\b(anime|hoạt hình|fairy tail|one piece|naruto|doraemon|pokemon)\b", "Animation"),
    (r"\b(cdrama|c-drama|hoa ngữ|trung quốc)\b", "C Drama"),
    (r"\b(kdrama|k-drama|hàn quốc)\b", "K Drama"),
    (r"\b(tình yêu|love|romantic|romance)\b", "Romance"),
    (r"\b(kinh dị|horror|zombie)\b", "Horror"),
    (r"\b(hài|comedy)\b", "Comedy"),
    (r"\b(nhạc|music|mv|concert|ost)\b", "Music"),
    (r"\b(tin tức|thời sự|news|covid)\b", "News"),
    (r"\b(action|marvel|avengers|avatar|liên minh)\b", "Action"),
]


def dict_lookup(keyword: str) -> Optional[str]:
    return KEYWORD_DICT.get(keyword.lower().strip())


def regex_lookup(keyword: str) -> Optional[str]:
    kw = keyword.lower().strip()
    for pattern, cat in REGEX_PATTERNS:
        if re.search(pattern, kw):
            return cat
    return None


def apply_tier1(keywords: list[str]) -> tuple[dict[str, str], list[str], list[str]]:
    """Dict + Regex. Trả về (mapped, remaining, sources)."""
    mapped, remaining, sources = {}, [], {}
    for kw in keywords:
        if d := dict_lookup(kw):
            mapped[kw] = d
            sources[kw] = "dictionary"
        elif r := regex_lookup(kw):
            mapped[kw] = r
            sources[kw] = "regex"
        else:
            remaining.append(kw)
    log.info(f"Tier 1: {len(mapped):,} mapped | {len(remaining):,} remaining")
    return mapped, remaining, sources


def ollama_batch(keywords: list[str]) -> dict[str, str]:
    prompt = f"""Phân loại các từ khoá sau vào thể loại phim/nội dung giải trí Việt Nam.
Thể loại: Action, Romance, Comedy, Horror, Animation, Drama, C Drama, K Drama, Sports, Music, Reality Show, TV Channel, News, Other
Trả về CHỈ JSON object. Key = từ khoá gốc, value = thể loại.
Từ khoá: {keywords}"""
    try:
        resp = requests.post(
            OLLAMA_API_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False, "temperature": 0},
            timeout=OLLAMA_TIMEOUT,
        )
        text = resp.json().get("response", "")
        s, e = text.find("{"), text.rfind("}")
        if s == -1: return {kw: "Other" for kw in keywords}
        return {kw: json.loads(text[s:e+1]).get(kw, "Other") for kw in keywords}
    except Exception as exc:
        log.warning(f"Ollama error: {exc}")
        return {kw: "Other" for kw in keywords}


def apply_tier2(keywords: list[str]) -> tuple[dict[str, str], dict[str, str]]:
    """Ollama với giới hạn batch. Trả về (mapped, sources)."""
    if not keywords:
        return {}, {}
    limit = OLLAMA_BATCH * MAX_BATCHES
    to_process, skipped = keywords[:limit], keywords[limit:]
    total = -(-len(to_process) // OLLAMA_BATCH)
    log.info(f"Tier 2 (Ollama): {len(to_process):,} keywords | {total} batches | {len(skipped):,} skipped→Other")

    result, sources = {}, {}
    for i in range(0, len(to_process), OLLAMA_BATCH):
        batch = to_process[i:i+OLLAMA_BATCH]
        log.info(f"  Batch {i//OLLAMA_BATCH+1}/{total}: {len(batch)} keywords")
        for kw, cat in ollama_batch(batch).items():
            result[kw] = cat
            sources[kw] = "ollama"
        if i + OLLAMA_BATCH < len(to_process):
            time.sleep(1)

    for kw in skipped:
        result[kw] = "Other"
        sources[kw] = "ollama"

    log.info(f"Tier 2 done: {len(result):,} keywords processed")
    return result, sources


def build_mapping(keywords: list[str]) -> pd.DataFrame:
    """
    Pipeline chính: nhận list keyword → trả về DataFrame [keyword, category, source].
    """
    log.info(f"Building keyword-category mapping for {len(keywords):,} keywords")
    t1_mapped, remaining, t1_sources = apply_tier1(keywords)
    t2_mapped, t2_sources = apply_tier2(remaining)

    all_sources = {**t2_sources, **t1_sources}
    final = {**t2_mapped, **t1_mapped}

    for kw in final:
        if final[kw] not in VALID_CATEGORIES:
            final[kw] = "Other"

    rows = [{"keyword": kw, "category": cat, "source": all_sources.get(kw, "ollama")}
            for kw, cat in final.items()]
    df = pd.DataFrame(rows)

    dist = df["category"].value_counts().to_dict()
    log.info(f"Category distribution: {dist}")
    return df


def run(keywords: list[str]) -> pd.DataFrame:
    """Entry point: nhận keywords, build mapping, lưu CSV."""
    mapping_df = build_mapping(keywords)
    out = os.path.join(OUTPUT_PATH, "dim_keyword_category.csv")
    mapping_df.to_csv(out, index=False)
    log.info(f"Saved: {out} ({len(mapping_df):,} rows)")
    return mapping_df


if __name__ == "__main__":
    # Standalone test với sample keywords
    sample = ["fairy tail", "running man", "vtv3", "tình yêu", "bóng đá", "avatar"]
    run(sample)
