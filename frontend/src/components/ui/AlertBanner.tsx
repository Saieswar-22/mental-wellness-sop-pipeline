import React from "react";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";

type AlertVariant = "info" | "warning" | "error" | "success";

const VARIANT_STYLES: Record<AlertVariant, string> = {
  info: "border-sky-200 bg-sky-50 text-sky-900",
  warning: "border-amber-200 bg-amber-50 text-amber-900",
  error: "border-rose-200 bg-rose-50 text-rose-900",
  success: "border-emerald-200 bg-emerald-50 text-emerald-900",
};

const VARIANT_ICONS: Record<AlertVariant, React.ReactNode> = {
  info: <Info className="h-4 w-4 shrink-0 text-sky-700" />,
  warning: <TriangleAlert className="h-4 w-4 shrink-0 text-amber-700" />,
  error: <AlertCircle className="h-4 w-4 shrink-0 text-rose-700" />,
  success: <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-700" />,
};

interface AlertBannerProps {
  variant?: AlertVariant;
  title?: string;
  children: React.ReactNode;
  className?: string;
}

export function AlertBanner({
  variant = "info",
  title,
  children,
  className = "",
}: AlertBannerProps) {
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`rounded-lg border px-4 py-3 text-sm ${VARIANT_STYLES[variant]} ${className}`}
    >
      <div className="flex items-start gap-2.5">
        <div className="mt-0.5">{VARIANT_ICONS[variant]}</div>
        <div className="min-w-0 flex-1">
          {title && <p className="font-semibold">{title}</p>}
          <div className={title ? "mt-0.5" : ""}>{children}</div>
        </div>
      </div>
    </div>
  );
}
