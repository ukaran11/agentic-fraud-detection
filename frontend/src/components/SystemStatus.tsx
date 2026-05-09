import type { HealthResponse } from "@/types/api";

interface Props {
  health: HealthResponse | null;
}

function Dot({ ok }: { ok: boolean }) {
  return (
    <span
      className={`inline-block w-2 h-2 rounded-full ${ok ? "bg-green-500" : "bg-red-500"}`}
    />
  );
}

export function SystemStatus({ health }: Props) {
  if (!health) {
    return (
      <div className="flex items-center gap-2 text-sm text-red-500">
        <Dot ok={false} />
        Backend unreachable
      </div>
    );
  }

  return (
    <div className="flex items-center gap-4 flex-wrap text-xs text-gray-600">
      <span className="flex items-center gap-1.5">
        <Dot ok={health.status === "healthy"} />
        {health.status === "healthy" ? "System Healthy" : "Degraded"}
      </span>
      <span className="flex items-center gap-1.5">
        <Dot ok={health.ml_model_loaded} />
        ML Model
      </span>
      <span className="flex items-center gap-1.5">
        <Dot ok={health.database_connected} />
        Database
      </span>
      <span className="flex items-center gap-1.5">
        <Dot ok={health.knowledge_base_ready} />
        Knowledge Base
      </span>
      <span className="text-gray-400">v{health.version}</span>
    </div>
  );
}
