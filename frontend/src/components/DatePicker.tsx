type Props = { value: string; onChange: (date: string) => void };

export function DatePicker({ value, onChange }: Props) {
  return (
    <input
      type="date"
      value={value}
      onChange={(e) => {
        if (e.target.value) onChange(e.target.value);
      }}
    />
  );
}
