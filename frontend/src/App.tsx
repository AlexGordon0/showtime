import { useState } from "react";
import { useCinemas } from "./api/queries";
import { todayInLondon } from "./lib/time";
import { DatePicker } from "./components/DatePicker";
import { CinemaPicker } from "./components/CinemaPicker";
import { ShowtimeList } from "./components/ShowtimeList";
import { loadCinemaIds, saveCinemaIds } from "./lib/selectedCinemas";

function App() {
  const cinemas = useCinemas();

  const [date, setDate] = useState(todayInLondon);
  const [cinemaIds, setCinemaIds] = useState(loadCinemaIds);

  function changeCinemas(ids: number[]) {
    setCinemaIds(ids);
    saveCinemaIds(ids);
  }

  if (cinemas.isPending)
    return <p className="p-4 text-slate-500">Loading...</p>;
  if (cinemas.isError)
    return <p className="p-4 text-red-700">Couldn't load cinemas.</p>;

  // Saved ids can outlive the cinema they refer to.
  const knownIds = new Set(cinemas.data.map((c) => c.id));
  const selectedIds = cinemaIds.filter((id) => knownIds.has(id));

  return (
    <main className="mx-auto max-w-5xl p-4">
      <h1 className="mb-4 text-2xl font-bold">Showtime</h1>
      <div className="grid gap-6 md:grid-cols-[18rem_1fr]">
        <aside className="space-y-4 md:sticky md:top-4 md:self-start">
          <DatePicker value={date} onChange={setDate} />
          <CinemaPicker
            cinemas={cinemas.data}
            selected={selectedIds}
            onChange={changeCinemas}
          />
        </aside>
        <ShowtimeList date={date} cinemaIds={selectedIds} />
      </div>
    </main>
  );
}

export default App;
