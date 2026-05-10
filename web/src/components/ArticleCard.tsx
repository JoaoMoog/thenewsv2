import * as Tooltip from "@radix-ui/react-tooltip";
import { animate, motion, useMotionValue, useTransform } from "framer-motion";
import { Clock3, Globe, Languages, Layers, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Article } from "../types";

function scoreClass(rel: number): string {
  if (rel >= 7) return "high";
  if (rel >= 4) return "mid";
  return "low";
}

function formatDate(iso: string | null): string | null {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  } catch { return iso; }
}

function AnimatedScore({ value }: { value: number }) {
  const motionVal = useMotionValue(0);
  const display = useTransform(motionVal, (v) => v.toFixed(1));
  const hasAnimated = useRef(false);

  useEffect(() => {
    if (hasAnimated.current) return;
    hasAnimated.current = true;
    animate(motionVal, value, { duration: 0.8, ease: "easeOut" });
  }, [motionVal, value]);

  const cls = scoreClass(value);
  const barWidth = `${(value / 10) * 100}%`;

  return (
    <Tooltip.Provider delayDuration={300}>
      <Tooltip.Root>
        <Tooltip.Trigger asChild>
          <div className={`score ${cls}`}>
            <motion.span>{display}</motion.span>
            <div className="score-bar" style={{ width: barWidth }} />
          </div>
        </Tooltip.Trigger>
        <Tooltip.Portal>
          <Tooltip.Content className="tooltip-content" sideOffset={5}>
            Relevância: {value.toFixed(1)} / 10
            <Tooltip.Arrow className="tooltip-arrow" />
          </Tooltip.Content>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}

export function ArticleCard({ article }: { article: Article }) {
  const [showAlts, setShowAlts] = useState(false);
  const date = formatDate(article.published_at);

  return (
    <div className="card">
      <div className="card-head">
        <div className="title">
          <a href={article.url} target="_blank" rel="noreferrer noopener">
            {article.title}
          </a>
        </div>
        <AnimatedScore value={article.relevance} />
      </div>
      <div className="meta">
        <span className="icon-inline"><Globe size={11} /> {article.source}</span>
        {date && <span className="icon-inline"><Clock3 size={11} /> {date}</span>}
        <span className="icon-inline"><Languages size={11} /> {article.language?.toUpperCase()}</span>
        {article.cluster_size > 1 && (
          <span className="icon-inline"><Layers size={11} /> +{article.cluster_size - 1} similar(es)</span>
        )}
      </div>
      {article.ai_summary.length > 0 ? (
        <ul className="summary-bullets">
          {article.ai_summary.map((b, i) => (
            <li key={i} className="icon-inline">
              <Sparkles size={10} style={{ flexShrink: 0, color: "var(--accent)", marginTop: 2 }} />
              {b}
            </li>
          ))}
        </ul>
      ) : (
        <div className="meta">(sem resumo)</div>
      )}
      {article.alternates.length > 0 && (
        <div className="alternates">
          <a href="#" onClick={(e) => { e.preventDefault(); setShowAlts((v) => !v); }}>
            {showAlts ? "Ocultar" : "Ver"} {article.alternates.length} fonte(s) similar(es)
          </a>
          {showAlts && (
            <motion.ul initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} transition={{ duration: 0.2 }}>
              {article.alternates.map((a, i) => (
                <li key={i}><a href={a.url} target="_blank" rel="noreferrer noopener">{a.source}</a></li>
              ))}
            </motion.ul>
          )}
        </div>
      )}
      {article.error && <div className="error">Erro: {article.error}</div>}
    </div>
  );
}
