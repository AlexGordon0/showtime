import { useShowtimes } from "../api/queries";
import { groupByFilm } from "../lib/groupByFilm";
import { FilmCard } from "./FilmCard";

// constant taken from .limit(2000) in backend/src/showtime/api/showtimes.py
const SHOWTIME_LIMIT = 2000;

type Props = { date: string; cinemaIds: number[] };

export function ShowtimeList({ date, cinemaIds }: Props) {
  const showtimes = useShowtimes(date, cinemaIds);

  if (cinemaIds.length === 0) return <p>Pick at least one cinema.</p>;
  if (showtimes.isPending) return <p>Loading...</p>;
  if (showtimes.isError)
    return (
      <p>
        Couldn't load showtimes.{" "}
        <button onClick={() => showtimes.refetch()}>Try again</button>
      </p>
    );
  if (showtimes.data.length === 0) return <p>No showings on this date.</p>;

  const groups = groupByFilm(showtimes.data);

  return (
    <section style={{ opacity: showtimes.isPlaceholderData ? 0.5 : 1 }}>
      {showtimes.data.length >= SHOWTIME_LIMIT && (
        <p>
          Only the first {SHOWTIME_LIMIT} showings are shown. Select fewer
          cinemas.
        </p>
      )}
      {groups.map((group) => (
        <FilmCard key={group.film.id} group={group} />
      ))}
    </section>
  );
}
