import { useState } from "react";
import { api } from "../api.js";
import { formatTime } from "./Badge.jsx";

export default function DetailsTab({ device, onChanged }) {
  const [form, setForm] = useState({
    name: device.name ?? "",
    location: device.location ?? "",
    device_type: device.device_type ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      // Empty boxes clear the field. The management IP is never sent: it cannot change.
      const fields = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]));
      await api.updateDevice(device.id, fields);
      setMessage({ type: "success", text: "Device details saved." });
      onChanged();
    } catch (error) {
      setMessage({ type: "error", text: error.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={save}>
      <div className="form-grid">
        <label className="field">
          <span>Management IP</span>
          <input value={device.ip} readOnly />
          <small>Set at onboarding; cannot be changed.</small>
        </label>
        <label className="field">
          <span>Device ID</span>
          <input value={device.device_id} readOnly />
          <small>Reported by the device over gRPC.</small>
        </label>
        <label className="field">
          <span>Name</span>
          <input value={form.name} onChange={set("name")} maxLength={64} />
        </label>
        <label className="field">
          <span>Location</span>
          <input value={form.location} onChange={set("location")} maxLength={128} placeholder="Floor 2" />
        </label>
        <label className="field">
          <span>Device type</span>
          <input value={form.device_type} onChange={set("device_type")} maxLength={32} />
        </label>
        <label className="field">
          <span>Onboarded</span>
          <input value={formatTime(device.created_at)} readOnly />
        </label>
      </div>
      <button className="primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save details"}</button>
      {message && <div className={`alert ${message.type}`}>{message.text}</div>}
    </form>
  );
}
