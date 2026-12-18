type Props = { value: string; onChange: (date: string) => void };

export function DatePicker({ value, onChange }: Props) {
  return (
    <label className="block">
      <span className="mb-1 block text-sm font-medium">Date</span>
      <input
        type="date"
        className="w-full rounded border border-slate-300 bg-white px-2 py-1"
        value={value}
        onChange={(e) => {
          if (e.target.value) onChange(e.target.value);
        }}
      />
    </label>
  );
}
