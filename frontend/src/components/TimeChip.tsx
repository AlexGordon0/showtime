import type { Showtime, Format } from "../api/types";
import { formatTime } from "../lib/time";

const FORMAT_LABELS: Record<Format, string> = {
  "3d": "3D",
  subtitled: "Subtitled",
  "audio-described": "AD",
  "autism-friendly": "Autism friendly",
  "over-18": "18+",
};

export function TimeChip({ showtime: s }: { showtime: Showtime }) {
  const time = formatTime(s.starts_at);
  const badges = s.formats.map((f) => (
    <small key={f}> {FORMAT_LABELS[f]}</small>
  ));

  if (s.booking_url == null) {
    return (
      <span>
        {time}
        {badges}
      </span>
    );
  }

  return (
    <a
      href={s.booking_url}
      target="_blank"
      rel="noopener noreferrer"
      title={s.screen ?? undefined}
    >
      {time}
      {badges}
    </a>
  );
}
