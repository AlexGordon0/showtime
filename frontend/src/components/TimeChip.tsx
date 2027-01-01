import type { Showtime, Format } from "../api/types";
import { formatTime } from "../lib/time";

const FORMAT_LABELS: Record<Format, string> = {
  "3d": "3D",
  subtitled: "Subtitled",
  "audio-described": "AD",
  "autism-friendly": "Autism friendly",
  "over-18": "18+",
  epic: "EPIC",
  imax: "IMAX",
};

export function TimeChip({ showtime: s }: { showtime: Showtime }) {
  const time = formatTime(s.starts_at);

  const base =
    "inline-flex items-center gap-1 rounded border px-2 py-1 text-sm tabular-nums";

  const event = s.formats.includes("autism-friendly") ? null : s.event;

  const eventBadge = event != null && (
    <span className="rounded bg-amber-100 px-1 text-xs text-amber-900">
      {event}
    </span>
  );

  const badges = s.formats.map((f) => (
    <span key={f} className="rounded bg-slate-200 px-1 text-xs text-slate-700">
      {FORMAT_LABELS[f]}
    </span>
  ));

  if (s.booking_url == null) {
    return (
      <span className={`${base} border-dashed border-slate-300 text-slate-400`}>
        {time}
        {eventBadge}
        {badges}
      </span>
    );
  }

  return (
    <a
      className={`${base} border-slate-300 bg-white hover:border-slate-800 hover:bg-slate-800 hover:text-white`}
      href={s.booking_url}
      target="_blank"
      rel="noopener noreferrer"
      title={s.screen ?? undefined}
    >
      {time}
      {eventBadge}
      {badges}
    </a>
  );
}
