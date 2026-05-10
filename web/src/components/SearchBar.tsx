type Props = {
  value: string;
  onChange: (v: string) => void;
};

export function SearchBar({ value, onChange }: Props) {
  return (
    <input
      className="search"
      type="search"
      placeholder="Buscar título ou resumo..."
      value={value}
      onChange={(e) => onChange(e.target.value)}
    />
  );
}
