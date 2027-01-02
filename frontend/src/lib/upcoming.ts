import type { Showtime } from "../api/types";

export function upcoming(showtimes: Showtime[], now: number): Showtime[] {
  return showtimes.filter((s) => new Date(s.starts_at).getTime() > now);
}
