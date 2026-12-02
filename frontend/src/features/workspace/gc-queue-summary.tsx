import { Text } from "react-native";

import { useWorkspace } from "./context";
import type { WorkspaceChange } from "./data";
import { Card } from "./ui";

function latestSendTime(change: WorkspaceChange) {
  let latest = -Infinity;
  for (const event of change.history) {
    if (event.kind !== "awaiting_gc" && event.kind !== "awaiting_client") continue;
    const time = Date.parse(event.time);
    if (time > latest) latest = time;
  }
  return latest;
}

function formatWait(milliseconds: number) {
  const minutes = Math.max(0, Math.floor(milliseconds / 60_000));
  if (minutes < 1) return "less than a minute";
  if (minutes < 60) return `${minutes} ${minutes === 1 ? "minute" : "minutes"}`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} ${hours === 1 ? "hour" : "hours"}`;
  const days = Math.floor(hours / 24);
  return `${days} ${days === 1 ? "day" : "days"}`;
}

export function GcQueueSummary() {
  const { changes, lastRefreshedAt } = useWorkspace();
  if (lastRefreshedAt === null) return null;

  const waiting = changes.filter(change => change.status === "awaiting_gc");
  const totals = new Map<string, number>();
  let oldest = Infinity;
  let dated = 0;
  for (const change of waiting) {
    const currency = change.currency ?? "USD";
    const cents = change.proposedCostCents ?? Math.round(change.amount * 100);
    totals.set(currency, (totals.get(currency) ?? 0) + cents);
    const sent = latestSendTime(change);
    if (Number.isFinite(sent)) {
      oldest = Math.min(oldest, sent);
      dated++;
    }
  }

  return (
    <Card className="min-w-[160px] flex-1 gap-1.5 border-[#D7E5D8] bg-mint p-4">
      <Text className="text-[12px] font-semibold text-forest">With the GC</Text>
      {waiting.length === 0 ? (
        <Text className="text-[14px] text-ink">No changes waiting on the GC.</Text>
      ) : (
        <>
          {Array.from(totals, ([currency, cents]) => (
            <Text key={currency} className="text-[23px] font-semibold text-ink">
              {(cents / 100).toLocaleString("en-US", {
                style: "currency", currency, minimumFractionDigits: 2, maximumFractionDigits: 2,
              })}
            </Text>
          ))}
          <Text className="text-[12px] font-medium text-ink">{waiting.length} waiting</Text>
          {dated > 0 && (
            <Text className="text-[12px] text-muted">
              {dated === waiting.length ? "Oldest wait" : "Oldest known wait"} · {formatWait(lastRefreshedAt - oldest)}
            </Text>
          )}
        </>
      )}
    </Card>
  );
}
