// titled white card used by every section of the dashboard
export default function Panel({
  title,
  children,
  className = "",
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={className}>
      <h2 className="mb-2 text-lg font-semibold">{title}</h2>
      <div className="overflow-x-auto rounded border border-zinc-200 bg-white">{children}</div>
    </section>
  );
}

export function Empty({ colSpan, text }: { colSpan: number; text: string }) {
  return (
    <tr>
      <td colSpan={colSpan} className="px-3 py-4 text-center text-zinc-500">
        {text}
      </td>
    </tr>
  );
}
