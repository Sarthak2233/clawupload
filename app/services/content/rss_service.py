import feedparser
from bs4 import BeautifulSoup

from core.logger import get_logger
from services.storage.metadata_store import (
    build_articles_df,
    deduplicate_articles,
    filter_processed_topics,
    load_topic_history_df,
    make_article_id,
    normalize_topic,
    now_iso,
    save_articles_df,
)

logger = get_logger(__name__)

RSS_FEEDS = [
    {"name": "BBC News", "url": "https://feeds.bbci.co.uk/news/rss.xml", "domain": "general"},
    {"name": "Reuters World", "url": "https://feeds.reuters.com/reuters/worldNews", "domain": "general"},
    {"name": "Reuters Technology", "url": "https://feeds.reuters.com/reuters/technologyNews", "domain": "techy"},
    {"name": "TechCrunch", "url": "https://techcrunch.com/feed/", "domain": "techy"},
    {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/index", "domain": "techy"},
    {"name": "NASA", "url": "https://www.nasa.gov/rss/dyn/breaking_news.rss", "domain": "space"},
    {"name": "WHO", "url": "https://www.who.int/feeds/entity/csr/don/en/rss.xml", "domain": "health"},
    {"name": "Yahoo Finance", "url": "https://finance.yahoo.com/news/rssindex", "domain": "finance"},
]

MAX_ARTICLES_PER_FEED = 8
MAX_TOTAL_ARTICLES = 40


def _entry_text(entry, *keys) -> str:
    for key in keys:
        value = entry.get(key)
        if value:
            return str(value)
    return ""


def fetch_trending_articles_batch():
    """Fetch trending articles from all configured RSS feeds in one run."""
    fetched_records = []

    for feed_cfg in RSS_FEEDS:
        source_name = feed_cfg["name"]
        url = feed_cfg["url"]
        domain = feed_cfg["domain"]
        logger.info("Fetching feed: %s (%s)", source_name, url)

        try:
            feed = feedparser.parse(url)
            entries = feed.entries[:MAX_ARTICLES_PER_FEED]
            if not entries:
                logger.warning("No entries found for feed: %s", source_name)
                continue

            for entry in entries:
                title = _entry_text(entry, "title").strip()
                link = _entry_text(entry, "link").strip()
                if not title or not link:
                    continue

                summary_html = _entry_text(entry, "summary", "description", "subtitle")
                summary = BeautifulSoup(summary_html, "html.parser").get_text(" ", strip=True)
                published_at = _entry_text(entry, "published", "updated")
                topic_key = normalize_topic(title, domain)

                fetched_records.append(
                    {
                        "article_id": make_article_id(link),
                        "topic_key": topic_key,
                        "title": title,
                        "link": link,
                        "summary": summary,
                        "published_at": published_at,
                        "source": source_name,
                        "domain": domain,
                        "content": summary,
                        "fetched_at": now_iso(),
                        "is_uploaded": False,
                        "uploaded_at": None,
                        "video_id": None,
                    }
                )

                if len(fetched_records) >= MAX_TOTAL_ARTICLES:
                    break
        except Exception as e:
            logger.error("Error parsing feed %s: %s", source_name, e)

        if len(fetched_records) >= MAX_TOTAL_ARTICLES:
            break

    return build_articles_df(fetched_records)


def refresh_active_article_queue(output_dir=None):
    """Hard-refresh active queue using new feed data filtered by topic history."""
    topic_history_df = load_topic_history_df(output_dir)
    fresh_df = fetch_trending_articles_batch()
    fresh_df = deduplicate_articles(fresh_df)
    fresh_df = filter_processed_topics(fresh_df, topic_history_df)
    save_articles_df(fresh_df, output_dir)
    logger.info(
        "Queue refresh complete: fetched=%d, processed_topics=%d",
        len(fresh_df),
        len(topic_history_df),
    )
    return fresh_df, topic_history_df
