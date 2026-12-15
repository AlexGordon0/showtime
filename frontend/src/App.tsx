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

  if (cinemas.isPending) return <p>Loading...</p>;
  if (cinemas.isError) return <p>Error: {String(cinemas.error)}</p>;

  return (
    <>
      <h1>Showtime</h1>
      <div>
        <DatePicker value={date} onChange={setDate} />
      </div>
      <div>
        <CinemaPicker
          cinemas={cinemas.data}
          selected={cinemaIds}
          onChange={setCinemaIds}
        />
      </div>
      <ShowtimeList date={date} cinemaIds={cinemaIds} />
    </>
  );
}

export default App;
