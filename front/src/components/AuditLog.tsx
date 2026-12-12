"use client";

import { useAudit } from "@/lib/api/queries";
import { actionColor } from "@/lib/audit";
import Panel, { Empty } from "./Panel";

export default function AuditLog() {
  const { data } = useAudit(50);

  return (
    <Panel title="Audit log">
      <div className="max-h-96 overflow-y-auto">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-zinc-100 text-zinc-600">
            <tr>
              <th className="px-3 py-2">Time</th>
              <th className="px-3 py-2">Who</th>
              <th className="px-3 py-2">IP</th>
              <th className="px-3 py-2">Action</th>
              <th className="px-3 py-2">Detail</th>
            </tr>
          </thead>
          <tbody>
            {data?.length === 0 && <Empty colSpan={5} text="no events yet" />}
            {data?.map((a, i) => (
              <tr key={`${a.time}-${i}`} className="border-t border-zinc-100">
                <td className="whitespace-nowrap px-3 py-1.5 text-zinc-500">{a.time}</td>
                <td className="px-3 py-1.5">{a.who}</td>
                <td className="px-3 py-1.5 font-mono text-xs">{a.ip}</td>
                <td className={`px-3 py-1.5 font-medium ${actionColor(a.action)}`}>{a.action}</td>
                <td className="px-3 py-1.5">{a.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
