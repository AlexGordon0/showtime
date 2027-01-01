const KEY = "showtime.selectedCinemas";

export function parseCinemaIds(raw: string | null): number[] {
  if (raw == null) return [];
  try {
    const value: unknown = JSON.parse(raw);
    return Array.isArray(value) ? value.filter((x) => Number.isInteger(x)) : [];
  } catch {
    return [];
  }
}

export function loadCinemaIds(): number[] {
  try {
    return parseCinemaIds(localStorage.getItem(KEY));
  } catch {
    return [];
  }
}

export function saveCinemaIds(ids: number[]): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(ids));
  } catch {
    // Storage is blocked or full, continue without saving.
  }
}
