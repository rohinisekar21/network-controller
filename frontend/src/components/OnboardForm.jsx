import { useState } from "react";
import { api } from "../api.js";

const IPV4 = "^((25[0-5]|2[0-4]\\d|1?\\d?\\d)\\.){3}(25[0-5]|2[0-4]\\d|1?\\d?\\d)$";

export default function OnboardForm({ onOnboarded }) {
  const [ip, setIp] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const device = await api.onboardDevice(ip.trim(), name.trim());
      setMessage({ type: "success", text: `Onboarded ${device.device_id} at ${device.ip}.` });
      setIp("");
      setName("");
      onOnboarded(device);
    } catch (error) {
      setMessage({ type: "error", text: `${error.status ?? ""} ${error.message}`.trim() });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <div className="card-header">
        <h2>Onboard a device</h2>
        <span className="muted">The controller contacts the device over gRPC to read its identity.</span>
      </div>
      <form className="form-row" onSubmit={submit}>
        <label className="field">
          <span>Management IP</span>
          <input value={ip} onChange={(e) => setIp(e.target.value)} placeholder="172.20.0.11"
                 pattern={IPV4} title="An IPv4 address, e.g. 172.20.0.11" required />
        </label>
        <label className="field">
          <span>Name (optional)</span>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="lobby-ap" maxLength={64} />
        </label>
        <button className="primary" type="submit" disabled={busy}>
          {busy ? "Contacting device…" : "Onboard"}
        </button>
      </form>
      {message && <div className={`alert ${message.type}`}>{message.text}</div>}
    </section>
  );
}
