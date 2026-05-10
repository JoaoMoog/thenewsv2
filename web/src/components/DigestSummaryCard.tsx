import { AnimatePresence, motion } from "framer-motion";
import { BrainCircuit, RefreshCw, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import type { DigestSummary } from "../types";

type Props = {
  date: string;
  onError?: (msg: string) => void;
};

type State = "idle" | "loading" | "ready" | "error";

export function DigestSummaryCard({ date, onError }: Props) {
  const [state, setState] = useState<State>("idle");
  const [summary, setSummary] = useState<DigestSummary | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Try fetching cached summary when date changes
  useEffect(() => {
    setState("idle");
    setSummary(null);
    setErrorMsg(null);
    api.fetchSummary(date).then((s) => {
      setSummary(s);
      setState("ready");
    }).catch(() => {
      // 404 = not generated yet, stay idle
      setState("idle");
    });
  }, [date]);

  const generate = async () => {
    setState("loading");
    setErrorMsg(null);
    try {
      const s = await api.generateSummary(date);
      setSummary(s);
      setState("ready");
    } catch (e) {
      const msg = (e as Error).message;
      setErrorMsg(msg);
      setState("error");
      onError?.(msg);
    }
  };

  return (
    <AnimatePresence mode="wait">
      {state === "idle" && (
        <motion.div
          key="idle"
          className="summary-card summary-card--idle"
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0 }}
        >
          <BrainCircuit size={18} className="summary-icon-accent" />
          <span>Gerar resumo executivo das notícias do dia com IA</span>
          <button className="btn-primary summary-generate-btn" onClick={generate}>
            <BrainCircuit size={14} /> Gerar Resumo IA
          </button>
        </motion.div>
      )}

      {state === "loading" && (
        <motion.div
          key="loading"
          className="summary-card"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <div className="summary-skeleton-header">
            <RefreshCw size={15} className="spin" />
            <span>Gerando resumo com IA…</span>
          </div>
          <div className="summary-skeleton-line w-70" />
          <div className="summary-skeleton-line w-50" />
          <div className="summary-skeleton-dots">
            {[...Array(4)].map((_, i) => (
              <motion.div
                key={i}
                className="summary-skeleton-line"
                animate={{ opacity: [0.3, 0.7, 0.3] }}
                transition={{ duration: 1.4, delay: i * 0.2, repeat: Infinity }}
              />
            ))}
          </div>
        </motion.div>
      )}

      {state === "error" && (
        <motion.div
          key="error"
          className="summary-card summary-card--error"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
        >
          <span className="summary-error-msg">{errorMsg}</span>
          <button className="btn-secondary" onClick={generate}>
            <RefreshCw size={13} /> Tentar novamente
          </button>
        </motion.div>
      )}

      {state === "ready" && summary && (
        <motion.div
          key="ready"
          className="summary-card"
          initial={{ opacity: 0, y: -12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ type: "spring", damping: 24, stiffness: 260 }}
        >
          <div className="summary-header">
            <span className="summary-label">
              <BrainCircuit size={14} /> Resumo do Dia
            </span>
            <button className="summary-refresh-btn" onClick={generate} title="Regenerar resumo">
              <RefreshCw size={13} />
            </button>
          </div>

          <h2 className="summary-headline">{summary.headline}</h2>

          <ul className="summary-points">
            {summary.key_points.map((p, i) => (
              <motion.li
                key={i}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.06 }}
              >
                <Sparkles size={11} />
                {p}
              </motion.li>
            ))}
          </ul>

          {summary.topic_summaries.filter((t) => t.summary).length > 0 && (
            <div className="summary-topics">
              {summary.topic_summaries
                .filter((t) => t.summary)
                .map((t, i) => (
                  <motion.div
                    key={t.topic}
                    className="summary-topic-chip"
                    initial={{ opacity: 0, scale: 0.95 }}
                    animate={{ opacity: 1, scale: 1 }}
                    transition={{ delay: 0.3 + i * 0.07 }}
                  >
                    <strong>{t.topic}</strong>
                    <p>{t.summary}</p>
                  </motion.div>
                ))}
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
