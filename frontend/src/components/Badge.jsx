const LABELS = {
  online: "Online",
  offline: "Offline",
  unknown: "Unknown",
  synced: "Synced",
  out_of_sync: "Out of sync",
  unreachable: "Unreachable",
  reply: "Reply",
  no_reply: "No reply",
};

export default function Badge({ value }) {
  return <span className={`badge ${value}`}>{LABELS[value] ?? value}</span>;
}

export function formatTime(iso) {
  return iso ? new Date(iso).toLocaleString() : "—";
}
