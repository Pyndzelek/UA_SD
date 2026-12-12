"use client";

import { useStations, useWeather } from "@/lib/api/queries";
import Panel, { Empty } from "./Panel";
import StateBadge from "./StateBadge";

export default function StationsTable() {
  const stations = useStations();
  const weather = useWeather();

  // weather rows come from WM_W, joined to the station by ws_id
  const weatherByWs = new Map((weather.data ?? []).map((w) => [w.ws_id, w]));

  return (
    <Panel title="Watering stations">
        <table className="w-full text-left text-sm">
          <thead className="bg-zinc-100 text-zinc-600">
            <tr>
              <th className="px-3 py-2">WS</th>
              <th className="px-3 py-2">Location</th>
              <th className="px-3 py-2">Token</th>
              <th className="px-3 py-2">Key</th>
              <th className="px-3 py-2">State</th>
              <th className="px-3 py-2">Flow</th>
              <th className="px-3 py-2">Volume</th>
              <th className="px-3 py-2">Operator</th>
              <th className="px-3 py-2">IP</th>
              <th className="px-3 py-2">Weather</th>
              <th className="px-3 py-2">Error</th>
            </tr>
          </thead>
          <tbody>
            {stations.data?.length === 0 && <Empty colSpan={11} text="no stations registered" />}
            {stations.data?.map((s) => {
              const watering = s.state === "WATERING";
              const w = weatherByWs.get(s.ws_id);
              return (
                <tr key={s.ws_id} className="border-t border-zinc-100">
                  <td className="px-3 py-2 font-medium">{s.ws_id}</td>
                  <td className="px-3 py-2">{s.location}</td>
                  <td className="px-3 py-2">
                    <div className="max-w-[12ch] truncate font-mono text-xs" title={s.token}>
                      {s.token}
                    </div>
                    <div className={`text-xs ${s.expired ? "font-semibold text-red-600" : "text-zinc-500"}`}>
                      {s.expired ? "expired " : "until "}
                      {s.expires}
                    </div>
                  </td>
                  <td className="px-3 py-2">
                    {s.key_active ? (
                      <span className="text-green-700">active</span>
                    ) : (
                      <span className="text-zinc-400">none</span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    <StateBadge state={s.state} />
                  </td>
                  <td className="px-3 py-2">{watering ? `${s.flow ?? 0} l/min` : ""}</td>
                  {/* while watering the current volume, otherwise the total of the last watering */}
                  <td className="px-3 py-2">{s.volume == null ? "" : `${watering ? "" : "last: "}${s.volume} l`}</td>
                  <td className="px-3 py-2">{watering ? s.operator : ""}</td>
                  <td className="px-3 py-2 font-mono text-xs">{s.ip}</td>
                  <td className="px-3 py-2">
                    {w && (
                      <>
                        <div>
                          {w.city} {w.temp != null && `${w.temp.toFixed(1)} °C`}
                        </div>
                        {w.alert && (
                          <span className="rounded bg-red-600 px-1.5 text-xs font-semibold text-white">ALERT</span>
                        )}
                      </>
                    )}
                  </td>
                  <td className="px-3 py-2 text-red-600">{s.error}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
    </Panel>
  );
}
