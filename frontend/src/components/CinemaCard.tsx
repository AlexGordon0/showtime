import { filmMeta } from "../lib/filmMeta";
import type { CinemaListing } from "../lib/groupByCinema";
import { TimeChip } from "./TimeChip";

type Props = { listing: CinemaListing };

export function CinemaCard({ listing: { cinema, films } }: Props) {
  return (
    <article className="rounded-lg border border-slate-200 bg-white p-4">
      <h2 className="text-lg font-semibold">
        {cinema.name}{" "}
        <span className="text-sm font-normal text-slate-500">
          {cinema.chain.name}
        </span>
      </h2>
      <ul>
        {films.map(({ film, showtimes }) => (
          <li key={film.id}>
            <h3 className="mt-3 text-sm font-medium">
              {film.title}{" "}
              <span className="font-normal text-slate-500">
                {filmMeta(film)}
              </span>
            </h3>
            <ul className="mt-1 flex flex-wrap gap-2">
              {showtimes.map((s) => (
                <li key={s.id}>
                  <TimeChip showtime={s} />
                </li>
              ))}
            </ul>
          </li>
        ))}
      </ul>
    </article>
  );
}
