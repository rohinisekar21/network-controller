const NAV = [
  { key: "devices", label: "Access points", icon: "◉" },
  { key: "health", label: "Health log", icon: "♥" },
];

// Left navigation: switches the main view and shows whether the controller answers.
export default function Sidebar({ view, onView, summary, connected, updatedAt }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span className="brand-mark">N</span>
        <div>
          <div className="brand-name">NetCtl</div>
          <div className="brand-sub">WLAN controller</div>
        </div>
      </div>

      <nav className="nav">
        {NAV.map((item) => (
          <button key={item.key} className={view === item.key ? "active" : ""} onClick={() => onView(item.key)}>
            <span className="nav-icon">{item.icon}</span>
            {item.label}
            {item.key === "devices" && summary && <span className="nav-count">{summary.total}</span>}
          </button>
        ))}
      </nav>

      <div className="sidebar-foot">
        <div className={`conn ${connected ? "up" : "down"}`}>
          {connected ? "Controller connected" : "Controller unreachable"}
        </div>
        <div className="muted">{updatedAt ? `Updated ${updatedAt.toLocaleTimeString()}` : "Loading…"}</div>
      </div>
    </aside>
  );
}
