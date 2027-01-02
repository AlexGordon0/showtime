import type { Showtime } from "../api/types";
import { formatRuntime } from "./time";

export function filmMeta(film: Showtime["film"]): string {
  return [
    film.certificate,
    film.runtime_minutes != null ? formatRuntime(film.runtime_minutes) : null,
  ]
    .filter((x) => x != null)
    .join(" · ");
}
