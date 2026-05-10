import { AnimatePresence, motion } from "framer-motion";
import { Clock3, FileText, Layers } from "lucide-react";
import { useMemo } from "react";
import type { Article, Digest, SortMode } from "../types";
import { ArticleCard } from "./ArticleCard";
import { DigestSummaryCard } from "./DigestSummaryCard";

type Props = {
  digest: Digest;
  search: string;
  sort: SortMode;
  selectedTopics: Set<string>;
  onToast?: (kind: "success" | "error" | "info", msg: string) => void;
};

function matchesSearch(a: Article, q: string): boolean {
  if (!q) return true;
  const needle = q.toLowerCase();
  if (a.title.toLowerCase().includes(needle)) return true;
  if (a.source.toLowerCase().includes(needle)) return true;
  for (const b of a.ai_summary) if (b.toLowerCase().includes(needle)) return true;
  return false;
}

function compare(a: Article, b: Article, sort: SortMode): number {
  if (sort === "relevance") return b.relevance - a.relevance;
  return (b.published_at ?? "").localeCompare(a.published_at ?? "");
}

function formatGenerated(iso?: string): string {
  if (!iso) return "";
  try {
    return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  } catch { return iso; }
}

const cardVariants = {
  hidden: { opacity: 0, y: 14 },
  visible: (i: number) => ({ opacity: 1, y: 0, transition: { delay: i * 0.04, duration: 0.25, ease: "easeOut" } }),
};

export function DigestView({ digest, search, sort, selectedTopics, onToast }: Props) {
  const visible = useMemo(() => {
    return digest.topics
      .filter((td) => selectedTopics.size === 0 || selectedTopics.has(td.topic))
      .map((td) => ({
        ...td,
        articles: td.articles
          .filter((a) => matchesSearch(a, search))
          .slice().sort((a, b) => compare(a, b, sort)),
      }))
      .filter((td) => td.articles.length > 0);
  }, [digest, search, sort, selectedTopics]);

  const totalVisible = visible.reduce((s, td) => s + td.articles.length, 0);

  if (digest.total_articles === 0)
    return <div className="empty">Digest vazio — nenhum artigo novo neste dia.</div>;

  return (
    <>
      <DigestSummaryCard
        date={digest.date}
        onError={(msg) => onToast?.("error", msg)}
      />

      <div className="digest-stats">
        <span><FileText size={13} /> {digest.total_articles} artigos</span>
        <span><Layers size={13} /> {digest.topics.length} tópicos</span>
        {digest.generated_at && (
          <span><Clock3 size={13} /> {formatGenerated(digest.generated_at)}</span>
        )}
        {totalVisible < digest.total_articles && (
          <span style={{ color: "var(--accent)" }}>{totalVisible} visíveis</span>
        )}
      </div>

      {totalVisible === 0 ? (
        <div className="empty">Nenhum artigo bate com os filtros atuais.</div>
      ) : (
        visible.map((td) => (
          <section key={td.topic} className="topic-section">
            <h2>{td.topic} <span className="count">({td.articles.length})</span></h2>
            <AnimatePresence>
              {td.articles.map((a, i) => (
                <motion.div key={a.hash} custom={i} variants={cardVariants} initial="hidden" animate="visible">
                  <ArticleCard article={a} />
                </motion.div>
              ))}
            </AnimatePresence>
          </section>
        ))
      )}
    </>
  );
}
