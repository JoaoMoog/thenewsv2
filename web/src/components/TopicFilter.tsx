import { motion } from "framer-motion";

type Props = {
  topics: string[];
  selected: Set<string>;
  onChange: (next: Set<string>) => void;
};

export function TopicFilter({ topics, selected, onChange }: Props) {
  if (topics.length === 0) return null;

  const toggle = (t: string) => {
    const next = new Set(selected);
    if (next.has(t)) next.delete(t); else next.add(t);
    onChange(next);
  };

  return (
    <div className="topic-filter">
      <motion.span
        className={`chip ${selected.size === 0 ? "active" : ""}`}
        onClick={() => onChange(new Set())}
        whileTap={{ scale: 0.95 }}
        whileHover={{ scale: 1.03 }}
        transition={{ type: "spring", stiffness: 400, damping: 20 }}
      >
        Todos
      </motion.span>
      {topics.map((t) => (
        <motion.span
          key={t}
          className={`chip ${selected.has(t) ? "active" : ""}`}
          onClick={() => toggle(t)}
          whileTap={{ scale: 0.95 }}
          whileHover={{ scale: 1.03 }}
          transition={{ type: "spring", stiffness: 400, damping: 20 }}
        >
          {t}
        </motion.span>
      ))}
    </div>
  );
}
