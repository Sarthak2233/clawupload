import hashlib
import os
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

import pandas as pd

ARTICLE_COLUMNS = [
    "article_id",
    "topic_key",
    "title",
    "link",
    "summary",
    "published_at",
    "source",
    "domain",
    "content",
    "fetched_at",
    "is_uploaded",
    "uploaded_at",
    "video_id",
]

TOPIC_HISTORY_COLUMNS = ["topic_key", "processed_at", "article_id", "video_id"]


def _default_output_dir() -> str:
    if os.path.isdir("/app"):
        return "/app/output"
    # Local development: two levels up from this file → project root / output
    this_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.abspath(os.path.join(this_dir, "..", "..", "..", "output"))


def ensure_storage_paths(output_dir: str | None = None) -> tuple[str, str]:
    base = output_dir or _default_output_dir()
    os.makedirs(base, exist_ok=True)
    return (
        os.path.join(base, "articles_active.csv"),
        os.path.join(base, "topics_processed.csv"),
    )


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    clean = parsed._replace(query="", fragment="")
    return urlunparse(clean)


def make_article_id(link: str) -> str:
    canonical = canonicalize_url(link)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def normalize_topic(title: str, domain: str) -> str:
    raw = f"{domain}:{title}".lower()
    normalized = "".join(ch if ch.isalnum() else " " for ch in raw)
    return " ".join(normalized.split())


def load_articles_df(output_dir: str | None = None) -> pd.DataFrame:
    articles_path, _ = ensure_storage_paths(output_dir)
    if not os.path.exists(articles_path):
        return pd.DataFrame(columns=ARTICLE_COLUMNS)
    df = pd.read_csv(articles_path)
    for col in ARTICLE_COLUMNS:
        if col not in df.columns:
            df[col] = None
    if "is_uploaded" in df.columns:
        df["is_uploaded"] = df["is_uploaded"].fillna(False).astype(bool)
    return df[ARTICLE_COLUMNS]


def save_articles_df(df: pd.DataFrame, output_dir: str | None = None) -> str:
    articles_path, _ = ensure_storage_paths(output_dir)
    safe_df = df.copy()
    for col in ARTICLE_COLUMNS:
        if col not in safe_df.columns:
            safe_df[col] = None
    safe_df = safe_df[ARTICLE_COLUMNS]
    safe_df.to_csv(articles_path, index=False)
    return articles_path


def load_topic_history_df(output_dir: str | None = None) -> pd.DataFrame:
    _, topics_path = ensure_storage_paths(output_dir)
    if not os.path.exists(topics_path):
        return pd.DataFrame(columns=TOPIC_HISTORY_COLUMNS)
    df = pd.read_csv(topics_path)
    for col in TOPIC_HISTORY_COLUMNS:
        if col not in df.columns:
            df[col] = None
    return df[TOPIC_HISTORY_COLUMNS]


def save_topic_history_df(df: pd.DataFrame, output_dir: str | None = None) -> str:
    _, topics_path = ensure_storage_paths(output_dir)
    safe_df = df.copy()
    for col in TOPIC_HISTORY_COLUMNS:
        if col not in safe_df.columns:
            safe_df[col] = None
    safe_df = safe_df[TOPIC_HISTORY_COLUMNS]
    safe_df.to_csv(topics_path, index=False)
    return topics_path


def build_articles_df(records: list[dict]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=ARTICLE_COLUMNS)
    df = pd.DataFrame(records)
    for col in ARTICLE_COLUMNS:
        if col not in df.columns:
            if col == "is_uploaded":
                df[col] = False
            else:
                df[col] = None
    df["is_uploaded"] = df["is_uploaded"].fillna(False).astype(bool)
    return df[ARTICLE_COLUMNS]


def deduplicate_articles(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    deduped = df.drop_duplicates(subset=["article_id"], keep="first")
    deduped = deduped.drop_duplicates(subset=["topic_key"], keep="first")
    return deduped.reset_index(drop=True)


def filter_processed_topics(df: pd.DataFrame, topic_history_df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or topic_history_df.empty:
        return df
    processed = set(topic_history_df["topic_key"].dropna().astype(str).tolist())
    return df[~df["topic_key"].astype(str).isin(processed)].reset_index(drop=True)


def has_unuploaded(df: pd.DataFrame) -> bool:
    if df.empty:
        return False
    return (~df["is_uploaded"]).any()


def all_uploaded(df: pd.DataFrame) -> bool:
    if df.empty:
        return False
    return bool(df["is_uploaded"].all())


def select_random_unuploaded(df: pd.DataFrame, domain: str | None = None) -> dict | None:
    """
    Select a random unuploaded article.
    If domain is specified, filter to that domain first.
    """
    if df.empty:
        return None
    candidates = df[df["is_uploaded"] == False]
    if candidates.empty:
        return None
    
    if domain:
        domain_candidates = candidates[candidates["domain"] == domain]
        if not domain_candidates.empty:
            candidates = domain_candidates
    
    return candidates.sample(1).iloc[0].to_dict()


def select_unuploaded_by_domain(df: pd.DataFrame, domain: str) -> dict | None:
    """
    Select an unuploaded article for a specific domain.
    Returns None if no unuploaded articles exist for that domain.
    """
    if df.empty:
        return None
    candidates = df[(df["is_uploaded"] == False) & (df["domain"] == domain)]
    if candidates.empty:
        return None
    return candidates.sample(1).iloc[0].to_dict()


def get_unuploaded_domains(df: pd.DataFrame) -> list[str]:
    """Return list of domains that have unuploaded articles."""
    if df.empty:
        return []
    unuploaded = df[df["is_uploaded"] == False]
    return unuploaded["domain"].dropna().unique().tolist()


def mark_uploaded(df: pd.DataFrame, article_id: str, video_id: str | None = None) -> pd.DataFrame:
    if df.empty:
        return df
    now = now_iso()
    mask = df["article_id"] == article_id
    df.loc[mask, "is_uploaded"] = True
    df.loc[mask, "uploaded_at"] = now
    df.loc[mask, "video_id"] = video_id
    return df


def append_processed_topic(
    topic_history_df: pd.DataFrame,
    topic_key: str,
    article_id: str,
    video_id: str | None,
) -> pd.DataFrame:
    if not topic_key:
        return topic_history_df
    new_row = pd.DataFrame(
        [
            {
                "topic_key": topic_key,
                "processed_at": now_iso(),
                "article_id": article_id,
                "video_id": video_id,
            }
        ]
    )
    out = pd.concat([topic_history_df, new_row], ignore_index=True)
    out = out.drop_duplicates(subset=["topic_key"], keep="first")
    return out.reset_index(drop=True)
