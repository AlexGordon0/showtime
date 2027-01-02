import { useState } from "react";
import { useShowtimes } from "../api/queries";
import { useNow } from "../hooks/useNow";
import { groupByFilm } from "../lib/groupByFilm";
import { groupByCinema } from "../lib/groupByCinema";
import { upcoming } from "../lib/upcoming";
import { FilmCard } from "./FilmCard";
import { CinemaCard } from "./CinemaCard";
import { ViewSwitch, type View } from "./ViewSwitch";

// constant taken from .limit(2000) in backend/src/showtime/api/showtimes.py
const SHOWTIME_LIMIT = 2000;

type Props = { date: string; cinemaIds: number[] };

export function ShowtimeList({ date, cinemaIds }: Props) {
  const showtimes = useShowtimes(date, cinemaIds);
  const now = useNow();
  const [view, setView] = useState<View>("film");

  if (cinemaIds.length === 0)
    return <p className="text-slate-500">Pick at least one cinema.</p>;
  if (showtimes.isPending) return <p className="text-slate-500">Loading...</p>;
  if (showtimes.isError)
    return (
      <div className="rounded border border-red-200 bg-red-50 p-3 text-red-800">
        Couldn't load showtimes.{" "}
        <button
          type="button"
          onClick={() => showtimes.refetch()}
          className="cursor-pointer font-medium underline"
        >
          Try again
        </button>
      </div>
    );
  if (showtimes.data.length === 0)
    return <p className="text-slate-500">No showings on this date.</p>;

  const visible = upcoming(showtimes.data, now);

  return (
    <section
      className={`space-y-4 transition-opacity ${showtimes.isPlaceholderData ? "opacity-50" : ""}`}
    >
      {showtimes.data.length >= SHOWTIME_LIMIT && (
        <p className="rounded border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
          Only the first {SHOWTIME_LIMIT} showings are shown. Select fewer
          cinemas.
        </p>
      )}
      {visible.length === 0 ? (
        <p className="text-slate-500">No more showings on this date.</p>
      ) : (
        <ViewSwitch value={view} onChange={setView} />
      )}
      {view === "film"
        ? groupByFilm(visible).map((group) => (
            <FilmCard key={group.film.id} group={group} />
          ))
        : groupByCinema(visible).map((listing) => (
            <CinemaCard key={listing.cinema.id} listing={listing} />
          ))}
    </section>
  );
}
