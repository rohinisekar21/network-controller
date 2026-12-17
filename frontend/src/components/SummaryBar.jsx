const TILES = [
  { key: "total", label: "Devices" },
  { key: "online", label: "Online", className: "online" },
  { key: "offline", label: "Offline", className: "offline" },
  { key: "unknown", label: "Unknown" },
  { key: "out_of_sync", label: "Not synced", className: "unsynced" },
];

export default function SummaryBar({ summary }) {
  return (
    <section className="summary">
      {TILES.map((tile) => (
        <div key={tile.key} className={`tile ${tile.className ?? ""}`}>
          <div className="label">{tile.label}</div>
          <div className="value">{summary ? summary[tile.key] : "–"}</div>
        </div>
      ))}
    </section>
  );
}
