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
    <>
      <label>
        Cinemas:{" "}
        <input
          type="search"
          placeholder="Search..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </label>
      {visible.map((c) => (
        <div key={c.id}>
          <label>
            <input
              type="checkbox"
              checked={selected.includes(c.id)}
              onChange={() => toggle(c.id)}
            />
            {c.name}
          </label>
        </div>
      ))}
    </>
  );
}
