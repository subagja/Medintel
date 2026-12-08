"""Crawler pengganti pada mode UAT: memutar ulang korpus artikel beku.

Tidak ada permintaan jaringan. Artikel yang dihasilkan tetap melewati
ingestion sungguhan (validasi URL sumber, deduplikasi, pembersihan teks),
sehingga jumlah baru/duplikat/ditolak pada sesi koleksi selalu sama.
"""
from __future__ import annotations


from django.utils import timezone

from apps.crawlers.base import BaseCrawler
from apps.ingestion.dto import ArticlePayload

from .corpus import INCOMING_ARTICLES, article_content, published_at_for


class FrozenCorpusCrawler(BaseCrawler):
    discovery_channel = "uat_frozen_corpus"

    def __init__(self, *, source_code: str, job_type: str, limit=None,
                 candidate_limit=None, global_discovery: bool = False):
        self.source_code = source_code
        self.job_type = job_type
        self.limit = limit
        self.candidate_limit = candidate_limit
        self.global_discovery = global_discovery
        self.max_age_days = None

    def crawl(self):
        if self.global_discovery:
            # Google News global tidak diputar ulang: semua artikel korpus
            # sudah dikirim lewat kanal sumbernya masing-masing.
            return
        now = timezone.now()
        produced = 0
        for spec in INCOMING_ARTICLES:
            if spec["source"] != self.source_code:
                continue
            if self.limit and produced >= self.limit:
                break
            produced += 1
            yield ArticlePayload(
                source_code=spec["source"],
                url=spec["url"],
                title=spec["title"],
                content=article_content(spec),
                published_at=published_at_for(spec, now=now),
                metadata={"uat_fixture": spec["key"], "collection_channel": "uat_frozen_corpus"},
            )

    def get_execution_metadata(self):
        return {"uat_frozen_corpus": True}


def build_frozen_crawler(job):
    from apps.collection.models import CollectionJob

    session = job.session
    limit = session.article_limit if session else job.metadata.get("article_limit")
    return FrozenCorpusCrawler(
        source_code=job.source.code if job.source_id else "",
        job_type=job.job_type,
        limit=limit,
        global_discovery=job.job_type == CollectionJob.JobType.GOOGLE_NEWS,
    )



