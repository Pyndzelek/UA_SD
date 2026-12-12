import AuditLog from "@/components/AuditLog";
import OperatorsTable from "@/components/OperatorsTable";
import StationsTable from "@/components/StationsTable";
import StatusBanners from "@/components/StatusBanners";
import WateringsPanel from "@/components/WateringsPanel";
import WeatherPanel from "@/components/WeatherPanel";

export default function Home() {
  return (
    <main className="mx-auto max-w-7xl space-y-8 p-6">
      <h1 className="text-2xl font-semibold">WaterManagement</h1>
      <StatusBanners />
      <StationsTable />
      <WateringsPanel />
      <div className="grid gap-8 lg:grid-cols-2">
        <WeatherPanel />
        <OperatorsTable />
      </div>
      <AuditLog />
    </main>
  );
}
