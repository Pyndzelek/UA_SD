export type StationState =
  | "AVAILABLE"
  | "WATERING"
  | "OUT_OF_SERVICE"
  | "LEAK"
  | "DISCONNECTED";

// GET /stations: every registered watering station
export type Station = {
  ws_id: string;
  location: string;
  token: string;
  expires: string; // "YYYY-MM-DD HH:MM:SS" or ""
  expired: boolean;
  state: StationState;
  flow: string | null; // sqlite TEXT columns
  volume: string | null;
  operator: string | null;
  error: string | null;
  key_active: boolean;
  ip: string | null;
};

// GET /audit
export type AuditEntry = {
  time: string;
  who: string;
  ip: string | null;
  action: string;
  detail: string;
};

// GET /waterings
export type ActiveWatering = {
  ws_id: string;
  location: string;
  operator: string | null;
  flow: string | null;
  volume: string | null;
};

export type Waterings = {
  active: ActiveWatering[];
  history: AuditEntry[];
};

// GET /operators
export type Operator = {
  op_id: string;
  ip: string | null;
  last_request: string;
  connected: 0 | 1; // sqlite boolean, 1 while central gets its heartbeats
  since: string | null; // when it connected, null if disconnected
};

// GET /weather
export type Weather = {
  ws_id: string;
  city: string;
  temp: number | null; // null when OpenWeather couldn't be reached
  description: string;
  alert: boolean;
  error: string;
  updated: string;
  ip: string | null;
};

// GET /central
export type CentralStatus = {
  alive: boolean;
  age: number | null; // seconds since the last snapshot
  message: string;
};
