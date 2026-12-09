import { Badge } from "@/components/ui/badge";
import type { EarningStatus, TransactionStatus } from "@/lib/api";

export function EarningBadge({ status }: { status: EarningStatus }) {
  const variant = status === "confirmed" ? "success" : status === "pending" ? "warning" : "danger";
  const label =
    status === "confirmed" ? "Confirmed" : status === "pending" ? "Pending" : "Reversed";
  return <Badge variant={variant}>{label}</Badge>;
}

export function TxBadge({ status }: { status: TransactionStatus }) {
  const variant = status === "completed" ? "success" : status === "pending" ? "warning" : "danger";
  return <Badge variant={variant}>{status}</Badge>;
}
