import { usePathname } from "expo-router";
import type { ImagePickerAsset } from "expo-image-picker";
import {
  createContext,
  type ReactNode,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

import { useSession } from "@/features/auth/session";
import { submitChange } from "@/features/change-orders/api";
import type { ChangeOrder, Severity } from "@/features/change-orders/types";
import { API_URL, requestJson } from "@/lib/api";

import {
  type ChangeStatus,
  type Event,
  type Mode,
  type Role,
  type WorkspaceChange,
  canViewChange,
  isSubmitterRole,
  roles,
  visibleHistory,
} from "./data";

type NewChange = {
  title: string;
  description: string;
  severity: Severity;
  projectId: string;
  photos: ImagePickerAsset[];
};
type Workspace = {
  role: Role;
  setRole: (role: Role) => void;
  mode: Mode;
  setMode: (mode: Mode) => void;
  changes: WorkspaceChange[];
  events: Event[];
  unread: number;
  markRead: () => void;
  create: (input: NewChange) => Promise<WorkspaceChange>;
  review: (
    id: string,
    amount: number,
    days: number,
    scope: string,
  ) => Promise<void>;
  authorize: (id: string) => Promise<void>;
  decide: (id: string, approved: boolean) => Promise<void>;
  reset: () => void;
  syncError: string;
  lastRefreshedAt: number | null;
  refresh: () => Promise<void>;
};
const WorkspaceContext = createContext<Workspace | null>(null);

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const { user, signOut } = useSession();
  const publicPage = usePathname() === "/approve";
  const role: Role = user?.role === "field" ? "subcontractor" : user?.role === "estimator" ? "office" : "manager";
  const mode: Mode = "connected";
  // Kept in the workspace interface while old preview components are removed.
  const setRole = () => {};
  const setMode = () => {};
  const [changes, setChanges] = useState<WorkspaceChange[]>([]);
  const [syncError, setSyncError] = useState("");
  const [lastRefreshedAt, setLastRefreshedAt] = useState<number | null>(null);
  const modeRef = useRef(mode);
  useEffect(() => {
    modeRef.current = mode;
  }, [mode, publicPage]);
  const syncSequence = useRef(0);
  function fromServer(c: ChangeOrder): WorkspaceChange {
    const photoUris = c.photo_keys.map(
      (key) => API_URL + "/uploads/" + encodeURIComponent(key),
    );
    return {
      id: c.id,
      code: c.code,
      title: c.title,
      description: c.description,
      projectId: c.project_id,
      severity: c.severity,
      status: ({ awaiting_client: "awaiting_gc", rejected: "declined" } as Record<string, ChangeStatus>)[c.status] ?? c.status,
      amount: c.proposed_cost_cents != null ? c.proposed_cost_cents / 100 : c.amount,
      proposedCostCents: c.proposed_cost_cents,
      currency: c.currency,
      approvedScope: c.approved_scope,
      impactDays: c.requested_timeline_days ?? c.impact_days,
      author: c.author || "Field",
      submittedBy: c.submitted_by === "field" ? "subcontractor" : c.submitted_by,
      sentForApproval: c.sent_for_approval,
      createdAt: c.created_at,
      source: "connected",
      photoUri: photoUris[0],
      photoUris,
      history: c.history,
      suggestion: c.suggestion,
    };
  }
  async function refresh() {
    const sequence = ++syncSequence.current;
    try {
      const records = await requestJson<ChangeOrder[]>("/api/v1/changes");
      if (
        modeRef.current === "connected" &&
        sequence === syncSequence.current
      ) {
        setChanges((items) => [
          ...records.map(fromServer),
          ...items.filter((c) => c.source === "demo"),
        ]);
        setSyncError("");
        setLastRefreshedAt(Date.now());
      }
    } catch (cause) {
      if (modeRef.current === "connected" && sequence === syncSequence.current)
        setSyncError(
          cause instanceof Error
            ? cause.message
            : "Could not refresh workspace.",
        );
    }
  }
  useEffect(() => {
    if (mode !== "connected" || publicPage) return;
    const initial = setTimeout(() => {
      void refresh();
    }, 0);
    const timer = setInterval(() => {
      void refresh();
    }, 5000);
    return () => {
      clearTimeout(initial);
      clearInterval(timer);
    };
    // refresh deliberately reads the current mode through modeRef.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, publicPage]);
  const [readEvents, setReadEvents] = useState<
    Partial<Record<Role, Set<string>>>
  >({});
  const visibleChanges = changes.filter(
    (change) => change.source === mode && canViewChange(role, change),
  );
  const events = visibleChanges
    .flatMap((change) => visibleHistory(role, change))
    .sort((a, b) => Date.parse(b.time) - Date.parse(a.time));
  const unread = events.filter(
    (event) => !readEvents[role]?.has(event.id),
  ).length;

  function update(
    id: string,
    status: ChangeStatus,
    title: string,
    extras: Partial<WorkspaceChange> = {},
  ) {
    const event: Event = {
      id: `${id}-${status}`,
      changeId: id,
      title,
      person: roles[role].person,
      time: new Date().toISOString(),
      kind: status,
    };
    setChanges((items) =>
      items.map((change) =>
        change.id === id
          ? {
              ...change,
              ...extras,
              status,
              history: [...change.history, event],
            }
          : change,
      ),
    );
  }

  async function create(input: NewChange) {
    if (!isSubmitterRole(role))
      throw new Error(
        "Only a field user can submit a change.",
      );
    // Connected mode uses the same upload contract as the existing workspace.
    const result =
      mode === "connected"
        ? await submitChange(input.description, input.severity, input.photos, {
            title: input.title,
            projectId: input.projectId,
            submittedBy: role,
          })
        : null;
    if (result) {
      const record = fromServer(result);
      setChanges((items) => [
        record,
        ...items.filter((item) => item.id !== record.id),
      ]);
      return record;
    }
    const id = "demo-" + Date.now().toString(36);
    const time = new Date().toISOString();
    const record: WorkspaceChange = {
      id,
      code: "CO-" + (1049 + Math.max(0, changes.length - 8)),
      title: input.title.trim(),
      description: input.description.trim(),
      projectId: input.projectId,
      severity: input.severity,
      status: "submitted",
      amount: 0,
      impactDays: 0,
      author: roles[role].person,
      submittedBy: role,
      sentForApproval: false,
      createdAt: time,
      source: mode,
      photoUri: input.photos[0].uri,
      photoUris: input.photos.map((photo) => photo.uri),
      history: [
        {
          id: id + "-submitted",
          changeId: id,
          title: "Change request submitted",
          person: roles[role].person,
          time,
          kind: "submitted",
        },
      ],
    };
    setChanges((items) => [record, ...items]);
    return record;
  }

  async function review(
    id: string,
    amount: number,
    days: number,
    scope: string,
  ) {
    if (role !== "office") throw new Error("Only an estimator can review a change.");
    const record = changes.find((change) => change.id === id);
    if (!record || !["submitted", "in_review", "authorized_to_proceed"].includes(record.status))
      throw new Error("This change is no longer open for review.");
    if (record.source === "connected") {
      const result = await requestJson<ChangeOrder>(
        "/api/v1/changes/" + encodeURIComponent(id) + "/review",
        { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ proposed_cost_cents: amount, requested_timeline_days: days, scope, currency: "USD" }) },
      );
      setChanges(items => items.map(item => item.id === id ? fromServer(result) : item));
      return;
    }
    update(id, "awaiting_gc", "Estimate saved and sent to the GC", {
      proposedCostCents: amount,
      amount: amount / 100, impactDays: days, approvedScope: scope, sentForApproval: true,
    });
  }

  async function authorize(id: string) {
    if (role !== "manager") throw new Error("Only a manager can authorize work.");
    const record = changes.find(change => change.id === id);
    if (!record || record.severity !== "high" || !["submitted", "in_review"].includes(record.status))
      throw new Error("Only an open high-priority change can be authorized.");
    if (record.source === "connected") {
      const result = await requestJson<ChangeOrder>("/api/v1/changes/" + encodeURIComponent(id) + "/authorize", { method: "POST" });
      setChanges(items => items.map(item => item.id === id ? fromServer(result) : item));
      return;
    }
    update(id, "authorized_to_proceed", "Manager authorized work; estimate and GC decision still required");
  }

  async function decide(id: string, approved: boolean) {
    if (role !== "approver")
      throw new Error("The GC records a decision through the approval link.");
    const record = changes.find((change) => change.id === id);
    if (!record?.sentForApproval || record.status !== "awaiting_gc")
      throw new Error("This request is no longer awaiting a decision.");
    if (record.source === "connected") {
      throw new Error("The GC decides through the emailed approval link, without signing in.");
    }

    update(
      id,
      approved ? "approved" : "declined",
      approved ? "Change approved" : "Change declined",
    );
  }

  function reset() { signOut(); }

  return (
    <WorkspaceContext.Provider
      value={{
        role,
        setRole,
        mode,
        setMode,
        changes: visibleChanges,
        events,
        unread,
        markRead: () =>
          setReadEvents((current) => ({
            ...current,
            [role]: new Set(events.map((event) => event.id)),
          })),
        create,
        review,
        authorize,
        decide,
        reset,
        syncError,
        lastRefreshedAt,
        refresh,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

export function useWorkspace() {
  const value = useContext(WorkspaceContext);
  if (!value) throw new Error("WorkspaceProvider is required.");
  return value;
}
