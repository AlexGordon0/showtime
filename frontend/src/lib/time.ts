const LONDON = "Europe/London";

const isoDate = new Intl.DateTimeFormat("en-CA", { timeZone: LONDON });
export function todayInLondon(): string {
  return isoDate.format(new Date());
}

const hhmm = new Intl.DateTimeFormat("en-GB", {
  timeZone: LONDON,
  hour: "2-digit",
  minute: "2-digit",
});
export function formatTime(iso: string): string {
  return hhmm.format(new Date(iso));
}
