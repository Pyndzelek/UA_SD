import { useQuery } from "@tanstack/react-query";
import {
  getAudit,
  getCentralStatus,
  getOperators,
  getStations,
  getWaterings,
  getWeather,
} from "./endpoints";

export const POLL_MS = 1000;

export const queryKeys = {
  stations: ["stations"] as const,
  waterings: ["waterings"] as const,
  operators: ["operators"] as const,
  weather: ["weather"] as const,
  audit: (limit: number) => ["audit", limit] as const,
  central: ["central"] as const,
};

export const useStations = () =>
  useQuery({
    queryKey: queryKeys.stations,
    queryFn: getStations,
    refetchInterval: POLL_MS,
  });

export const useWaterings = () =>
  useQuery({
    queryKey: queryKeys.waterings,
    queryFn: getWaterings,
    refetchInterval: POLL_MS,
  });

export const useOperators = () =>
  useQuery({
    queryKey: queryKeys.operators,
    queryFn: getOperators,
    refetchInterval: POLL_MS,
  });

export const useWeather = () =>
  useQuery({
    queryKey: queryKeys.weather,
    queryFn: getWeather,
    refetchInterval: POLL_MS,
  });

export const useAudit = (limit = 50) =>
  useQuery({
    queryKey: queryKeys.audit(limit),
    queryFn: () => getAudit(limit),
    refetchInterval: POLL_MS,
  });

export const useCentralStatus = () =>
  useQuery({
    queryKey: queryKeys.central,
    queryFn: getCentralStatus,
    refetchInterval: POLL_MS,
  });
