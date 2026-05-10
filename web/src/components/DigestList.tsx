import { motion } from "framer-motion";

type Props = {
  dates: string[];
  selected: string | null;
  onSelect: (date: string) => void;
};

export function DigestList({ dates, selected, onSelect }: Props) {
  if (dates.length === 0)
    return <div className="empty" style={{ padding: 16, fontSize: 12 }}>Sem digests ainda.</div>;

  return (
    <div>
      {dates.map((d) => (
        <motion.a
          key={d}
          className={`digest-item ${d === selected ? "active" : ""}`}
          onClick={(e) => { e.preventDefault(); onSelect(d); }}
          href={`#${d}`}
          whileHover={{ x: 2 }}
          transition={{ type: "spring", stiffness: 400, damping: 25 }}
        >
          {d}
        </motion.a>
      ))}
    </div>
  );
}
