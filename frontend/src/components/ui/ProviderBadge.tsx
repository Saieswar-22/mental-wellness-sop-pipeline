import type { ProviderMode } from "../../types/common";

interface ProviderBadgeProps {
  provider?: ProviderMode | string | null;
  model?: string | null;
  isSimulated?: boolean;
}

export function ProviderBadge({ provider, model, isSimulated }: ProviderBadgeProps) {
  const simulated = isSimulated ?? provider === "mock";
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${
        simulated
          ? "bg-amber-50 text-amber-800 ring-amber-200"
          : "bg-teal-50 text-teal-800 ring-teal-200"
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${simulated ? "bg-amber-500" : "bg-teal-500"}`}
      />
      <span>{simulated ? "Simulated Mock Output" : "Live Provider Output"}</span>
      {provider && (
        <span className="text-[11px] opacity-80">
          ({provider}
          {model ? ` / ${model}` : ""})
        </span>
      )}
    </span>
  );
}
