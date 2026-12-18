import { useState } from "react";
import type { Cinema } from "../api/types";

type Props = {
  cinemas: Cinema[];
  selected: number[];
  onChange: (selected: number[]) => void;
};

export function CinemaPicker({ cinemas, selected, onChange }: Props) {
  const [search, setSearch] = useState("");
  const visible = cinemas.filter((c) =>
    c.name.toLowerCase().includes(search.toLowerCase()),
  );

  function toggle(id: number) {
    onChange(
      selected.includes(id)
        ? selected.filter((x) => x !== id)
        : [...selected, id],
    );
  }

  return (
    <div className="space-y-2">
      <label className="block">
        <span className="mb-1 block text-sm font-medium">Cinemas</span>
        <input
          type="search"
          placeholder="Search..."
          className="w-full rounded border border-slate-300 bg-white px-2 py-1"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </label>

      {selected.length > 0 && (
        <p className="flex items-center justify-between text-sm text-slate-500">
          {selected.length} selected
          <button
            type="button"
            onClick={() => onChange([])}
            className="cursor-pointer underline hover:text-slate-900"
          >
            Clear
          </button>
        </p>
      )}

      <ul className="max-h-80 space-y-1 overflow-y-auto rounded border border-slate-300 bg-white p-2">
        {visible.map((c) => (
          <li key={c.id}>
            <label className="flex cursor-pointer items-center gap-2 rounded px-1 hover:bg-slate-100">
              <input
                type="checkbox"
                className="accent-slate-800"
                checked={selected.includes(c.id)}
                onChange={() => toggle(c.id)}
              />
              {c.name}
            </label>
          </li>
        ))}
      </ul>
    </div>
  );
}
