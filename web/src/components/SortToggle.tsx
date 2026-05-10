import type { SortMode } from "../types";

type Props = {
  value: SortMode;
  onChange: (v: SortMode) => void;
};

export function SortToggle({ value, onChange }: Props) {
  return (
    <div className="sort">
      <button
        className={value === "relevance" ? "active" : ""}
        onClick={() => onChange("relevance")}
      >
        Relevância
      </button>
      <button className={value === "date" ? "active" : ""} onClick={() => onChange("date")}>
        Data
      </button>
    </div>
  );
}
