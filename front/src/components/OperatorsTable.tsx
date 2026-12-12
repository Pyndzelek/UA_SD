"use client";

import { useOperators } from "@/lib/api/queries";
import Panel, { Empty } from "./Panel";

export default function OperatorsTable() {
  const { data } = useOperators();
  const online = data?.filter((o) => o.connected).length ?? 0;

  return (
    <Panel title={`Field operators (${online} connected)`}>
      <table className="w-full text-left text-sm">
        <thead className="bg-zinc-100 text-zinc-600">
          <tr>
            <th className="px-3 py-2">Operator</th>
            <th className="px-3 py-2">Status</th>
            <th className="px-3 py-2">IP</th>
            <th className="px-3 py-2">Connected since</th>
            <th className="px-3 py-2">Last request</th>
          </tr>
        </thead>
        <tbody>
          {data?.length === 0 && <Empty colSpan={5} text="no operators yet" />}
          {data?.map((o) => (
            <tr key={o.op_id} className="border-t border-zinc-100">
              <td className="px-3 py-2 font-medium">{o.op_id}</td>
              <td className="px-3 py-2">
                <span
                  className={`inline-block rounded px-2 py-0.5 text-sm font-medium ${
                    o.connected ? "bg-green-400" : "bg-zinc-300"
                  }`}
                >
                  {o.connected ? "CONNECTED" : "DISCONNECTED"}
                </span>
              </td>
              <td className="px-3 py-2 font-mono text-xs">{o.ip}</td>
              <td className="px-3 py-2 text-zinc-500">{o.since ?? ""}</td>
              <td className="px-3 py-2 text-zinc-500">{o.last_request}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}
