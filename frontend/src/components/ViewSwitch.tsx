export type View = "film" | "cinema";

const OPTIONS: { value: View; label: string }[] = [
  { value: "film", label: "By film" },
  { value: "cinema", label: "By cinema" },
];

type Props = { value: View; onChange: (view: View) => void };

export function ViewSwitch({ value, onChange }: Props) {
  return (
    <fieldset className="inline-flex rounded border border-slate-300 bg-white p-0.5 text-sm">
      <legend className="sr-only">Group showings</legend>
      {OPTIONS.map((option) => (
        <label
          key={option.value}
          className="relative cursor-pointer rounded px-3 py-1 has-checked:bg-slate-800 has-checked:text-white has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-slate-800"
        >
          <input
            type="radio"
            name="view"
            className="sr-only"
            checked={value === option.value}
            onChange={() => onChange(option.value)}
          />
          {option.label}
        </label>
      ))}
    </fieldset>
  );
}
