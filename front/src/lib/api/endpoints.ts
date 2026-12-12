import { apiGet } from "./client";
import type {
  AuditEntry,
  CentralStatus,
  Operator,
  Station,
  Waterings,
  Weather,
} from "./types";

export const getStations = () => apiGet<Station[]>("/stations");

export const getWaterings = () => apiGet<Waterings>("/waterings");

export const getOperators = () => apiGet<Operator[]>("/operators");

export const getWeather = () => apiGet<Weather[]>("/weather");

export const getAudit = (limit = 50) =>
  apiGet<AuditEntry[]>(`/audit?limit=${limit}`);

export const getCentralStatus = () => apiGet<CentralStatus>("/central");
