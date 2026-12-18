import { useState } from "react";
import { useCinemas } from "./api/queries";
import { todayInLondon } from "./lib/time";
import { DatePicker } from "./components/DatePicker";
import { CinemaPicker } from "./components/CinemaPicker";
import { ShowtimeList } from "./components/ShowtimeList";

function App() {
  const cinemas = useCinemas();

  const [date, setDate] = useState(todayInLondon);
  const [cinemaIds, setCinemaIds] = useState<number[]>([]);

  if (cinemas.isPending)
    return <p className="p-4 text-slate-500">Loading...</p>;
  if (cinemas.isError)
    return <p className="p-4 text-red-700">Couldn't load cinemas.</p>;

  return (
    <main className="mx-auto max-w-5xl p-4">
      <h1 className="mb-4 text-2xl font-bold">Showtime</h1>
      <div className="grid gap-6 md:grid-cols-[18rem_1fr]">
        <aside className="space-y-4 md:sticky md:top-4 md:self-start">
          <DatePicker value={date} onChange={setDate} />
          <CinemaPicker
            cinemas={cinemas.data}
            selected={cinemaIds}
            onChange={setCinemaIds}
          />
        </aside>
        <ShowtimeList date={date} cinemaIds={cinemaIds} />
      </div>
    </main>
  );
}

export default App;
