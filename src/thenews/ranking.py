from __future__ import annotations

import logging
from collections import defaultdict

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from .models import Article

logger = logging.getLogger(__name__)

SIMILARITY_THRESHOLD = 0.7


def cluster_articles(articles: list[Article]) -> list[Article]:
    """Agrupa artigos com títulos parecidos (TF-IDF + cosine).
    Retorna um representante por cluster, com `cluster_size` e `alternates` preenchidos.
    """
    if len(articles) <= 1:
        return articles

    titles = [a.title for a in articles]
    try:
        vectorizer = TfidfVectorizer(min_df=1, ngram_range=(1, 2), strip_accents="unicode")
        matrix = vectorizer.fit_transform(titles)
    except ValueError:
        # ex.: vocabulário vazio — nada para clusterizar
        return articles

    sim = cosine_similarity(matrix)
    n = len(articles)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(n):
        for j in range(i + 1, n):
            if sim[i, j] >= SIMILARITY_THRESHOLD:
                union(i, j)

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)

    representatives: list[Article] = []
    for indices in groups.values():
        # representante: artigo com fonte/título mais longo (heurística simples)
        indices.sort(key=lambda i: len(articles[i].title), reverse=True)
        rep = articles[indices[0]]
        rep.cluster_size = len(indices)
        rep.alternates = [
            {"title": articles[i].title, "url": articles[i].url, "source": articles[i].source}
            for i in indices[1:]
        ]
        representatives.append(rep)

    return representatives


def rank_topic(articles: list[Article], max_articles: int) -> list[Article]:
    articles.sort(key=lambda a: (a.relevance, a.cluster_size), reverse=True)
    return articles[:max_articles]
