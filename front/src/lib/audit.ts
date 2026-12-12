// those names come from WM_Central
const BAD = new Set([
  "AUTH_FAIL",
  "ERROR",
  "DISCONNECTED",
  "FO_DENIED",
  "KEY_REVOKED",
  "LEAK",
  "REGISTRY_DENIED",
  "WATERING_DENIED",
  "WEATHER_ALERT",
  "WEATHER_ERROR",
]);
const GOOD = new Set([
  "AUTH_OK",
  "RECOVERED",
  "LEAK_CLEARED",
  "WEATHER_CLEARED",
  "WATERING_DONE",
]);

export function actionColor(action: string) {
  if (BAD.has(action)) return "text-red-600";
  if (GOOD.has(action)) return "text-green-700";
  return "text-zinc-700";
}
