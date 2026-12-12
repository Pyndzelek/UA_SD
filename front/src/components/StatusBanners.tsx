"use client";

import { useCentralStatus, useStations, useWeather } from "@/lib/api/queries";

function Banner({ tone, children }: { tone: "red" | "orange"; children: React.ReactNode }) {
  const colors = tone === "red" ? "bg-red-600 text-white" : "bg-orange-300 text-zinc-900";
  return <div className={`rounded px-4 py-2 font-semibold ${colors}`}>{children}</div>;
}

// connection and alarm messages on top of the page; they go away by themselves on the next good poll
export default function StatusBanners() {
  const central = useCentralStatus();
  const stations = useStations();
  const weather = useWeather();

  // the proxy answers 502 "API_Central not reachable", the api itself can answer "database not available"
  const apiError = central.error ?? stations.error;
  // /central only means something when API_Central answered
  const centralDown = !apiError && central.data && !central.data.alive;

  const leaks = (stations.data ?? []).filter((s) => s.state === "LEAK").map((s) => s.ws_id);
  // WM_W errors, e.g. "Unable to access the weather. Connection to OpenWeather not available."
  const weatherErrors = [...new Set((weather.data ?? []).map((w) => w.error).filter(Boolean))];

  const updated = central.dataUpdatedAt ? new Date(central.dataUpdatedAt).toLocaleTimeString() : "never";

  return (
    <div className="space-y-2">
      <p className="text-right text-sm text-zinc-500">
        {apiError ? "last data from " : "updated "}
        {updated}
      </p>
      {apiError && <Banner tone="red">{apiError.message}. Showing the last data received.</Banner>}
      {centralDown && (
        <Banner tone="red">
          {central.data!.message}
          {central.data!.age != null && ` (no news for ${Math.round(central.data!.age)} s)`}. Station states may be
          old.
        </Banner>
      )}
      {leaks.length > 0 && <Banner tone="red">LEAK detected at: {leaks.join(", ")}</Banner>}
      {weatherErrors.map((e) => (
        <Banner key={e} tone="orange">
          {e}
        </Banner>
      ))}
    </div>
  );
}
