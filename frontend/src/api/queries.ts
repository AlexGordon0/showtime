import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { api } from "./client";

export function useCinemas() {
  return useQuery({
    queryKey: ["cinemas"],
    queryFn: async () => {
      const { data, error } = await api.GET("/cinemas");
      if (error) throw error;
      return data;
    },
  });
}

export function useFilms(date: string) {
  return useQuery({
    queryKey: ["films", date],
    queryFn: async () => {
      const { data, error } = await api.GET("/films", {
        params: { query: { date } },
      });
      if (error) throw error;
      return data;
    },
  });
}

export function useShowtimes(date: string, cinemaIds: number[]) {
  const ids = [...cinemaIds].sort((a, b) => a - b);
  return useQuery({
    queryKey: ["showtimes", date, ids],
    queryFn: async () => {
      const { data, error } = await api.GET("/showtimes", {
        params: { query: { date, cinema_id: ids } },
      });
      if (error) throw error;
      return data;
    },
    enabled: ids.length > 0,
    placeholderData: keepPreviousData,
  });
}
