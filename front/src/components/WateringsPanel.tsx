"use client";

import { useWaterings } from "@/lib/api/queries";
import { actionColor } from "@/lib/audit";
import Panel, { Empty } from "./Panel";

export default function WateringsPanel() {
  const { data } = useWaterings();

  return (
    <div className="grid gap-8 lg:grid-cols-2">
      <Panel title="Waterings in progress">
        <table className="w-full text-left text-sm">
          <thead className="bg-zinc-100 text-zinc-600">
            <tr>
              <th className="px-3 py-2">WS</th>
              <th className="px-3 py-2">Location</th>
              <th className="px-3 py-2">Operator</th>
              <th className="px-3 py-2">Flow</th>
              <th className="px-3 py-2">Volume</th>
            </tr>
          </thead>
          <tbody>
            {data?.active.length === 0 && <Empty colSpan={5} text="nothing is watering" />}
            {data?.active.map((w) => (
              <tr key={w.ws_id} className="border-t border-zinc-100 animate-blink">
                <td className="px-3 py-2 font-medium">{w.ws_id}</td>
                <td className="px-3 py-2">{w.location}</td>
                <td className="px-3 py-2">{w.operator}</td>
                <td className="px-3 py-2">{w.flow ?? 0} l/min</td>
                <td className="px-3 py-2">{w.volume ?? 0} l</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Panel>

      <Panel title="Last waterings">
        <div className="max-h-72 overflow-y-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-zinc-100 text-zinc-600">
              <tr>
                <th className="px-3 py-2">Time</th>
                <th className="px-3 py-2">Who</th>
                <th className="px-3 py-2">Action</th>
                <th className="px-3 py-2">Detail</th>
              </tr>
            </thead>
            <tbody>
              {data?.history.length === 0 && <Empty colSpan={4} text="no waterings yet" />}
              {data?.history.map((h, i) => (
                <tr key={`${h.time}-${i}`} className="border-t border-zinc-100">
                  <td className="whitespace-nowrap px-3 py-1.5 text-zinc-500">{h.time}</td>
                  <td className="px-3 py-1.5">{h.who}</td>
                  <td className={`px-3 py-1.5 font-medium ${actionColor(h.action)}`}>{h.action}</td>
                  <td className="px-3 py-1.5">{h.detail}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
