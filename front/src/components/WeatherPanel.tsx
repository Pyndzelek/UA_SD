"use client";

import { useWeather } from "@/lib/api/queries";
import Panel, { Empty } from "./Panel";

export default function WeatherPanel() {
  const { data } = useWeather();

  return (
    <Panel title="Weather (WM_W)">
      <table className="w-full text-left text-sm">
        <thead className="bg-zinc-100 text-zinc-600">
          <tr>
            <th className="px-3 py-2">WS</th>
            <th className="px-3 py-2">City</th>
            <th className="px-3 py-2">Temp</th>
            <th className="px-3 py-2">Sky</th>
            <th className="px-3 py-2">Status</th>
            <th className="px-3 py-2">Updated</th>
          </tr>
        </thead>
        <tbody>
          {data?.length === 0 && <Empty colSpan={6} text="WM_W hasn't sent anything yet" />}
          {data?.map((w) => (
            <tr key={w.ws_id} className="border-t border-zinc-100">
              <td className="px-3 py-2 font-medium">{w.ws_id}</td>
              <td className="px-3 py-2">{w.city}</td>
              <td className="px-3 py-2">{w.temp != null ? `${w.temp.toFixed(1)} °C` : "–"}</td>
              <td className="px-3 py-2">{w.description}</td>
              <td className="px-3 py-2">
                {/* WM_W messages: openweather errors, then alert / ok */}
                {w.error ? (
                  <span className="text-red-600">{w.error}</span>
                ) : w.alert ? (
                  <span className="rounded bg-red-600 px-1.5 text-xs font-semibold text-white">ALERT</span>
                ) : (
                  <span className="text-green-700">ok</span>
                )}
              </td>
              <td className="whitespace-nowrap px-3 py-2 text-zinc-500">{w.updated}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}
