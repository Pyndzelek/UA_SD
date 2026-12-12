"use client";

import { useOperators } from "@/lib/api/queries";
import Panel, { Empty } from "./Panel";

export default function OperatorsTable() {
  const { data } = useOperators();

  return (
    <Panel title="Field operators">
      <table className="w-full text-left text-sm">
        <thead className="bg-zinc-100 text-zinc-600">
          <tr>
            <th className="px-3 py-2">Operator</th>
            <th className="px-3 py-2">IP</th>
            <th className="px-3 py-2">Last request</th>
          </tr>
        </thead>
        <tbody>
          {data?.length === 0 && <Empty colSpan={3} text="no operators yet" />}
          {data?.map((o) => (
            <tr key={o.op_id} className="border-t border-zinc-100">
              <td className="px-3 py-2 font-medium">{o.op_id}</td>
              <td className="px-3 py-2 font-mono text-xs">{o.ip}</td>
              <td className="px-3 py-2 text-zinc-500">{o.last_request}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}
