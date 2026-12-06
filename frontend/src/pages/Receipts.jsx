import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Receipts() {
  const [did, setDid] = useState(1);
  const [q, setQ] = useState("");
  const [list, setList] = useState([]);
  const [backfillBiz, setBackfillBiz] = useState("d-ack-gap");
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const load = async (device = did, search = q) =>
    setList((await api.receipts(device, search)).列表 || []);
  useEffect(() => { load().catch(console.error); /* eslint-disable-next-line */ }, [did]);
  const search = async () => {
    try { await load(did, q); } catch (e) { setMsg("搜索失败：" + e.message); }
  };
  const backfill = async () => {
    if (!backfillBiz.trim()) { setMsg("请填要补录的投递标识"); return; }
    setBusy(true);
    setMsg("");
    try {
      const r = await api.backfillReceipt({ 投递标识: backfillBiz.trim() });
      setMsg(formatResult(r));
      await load(did, q);
    } catch (e) {
      setMsg("补录被拒：" + e.message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div>
      <h1>收条栏</h1>
      <p className="lead">投递成功后落下的收条。可按投递标识 / 收条单号 / 码搜索；已投缺收条的撕裂件可用「补录」补一笔成功收条——补录只落收条与事件，不把投递廊状态字从已投退回待投。</p>
      <div className="row">
        <label>端ID<input type="number" value={did} onChange={(e) => setDid(+e.target.value || 1)} /></label>
        <label className="biz-label">搜投递标识 / 单号 / 码
          <input
            data-testid="receipt-search"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") search(); }}
            style={{ minWidth: 260 }}
            placeholder="例如 d-ack-gap / RCP-FULL-ACK-OK-0001"
          />
        </label>
        <button className="secondary" onClick={search}>搜收条</button>
        <button className="secondary" onClick={() => load()}>刷新</button>
      </div>

      <div className="panel backfill-panel" data-testid="backfill-entry">
        <div className="panel-title">补录入口（已投缺收条 → 补成功收条）</div>
        <div className="row" style={{ marginBottom: 0 }}>
          <label className="biz-label">投递标识
            <input
              data-testid="backfill-biz-input"
              value={backfillBiz}
              onChange={(e) => setBackfillBiz(e.target.value)}
              style={{ minWidth: 240 }}
            />
          </label>
          <button data-testid="btn-backfill" onClick={backfill} disabled={busy}>
            {busy ? "补录中…" : "补录成功收条"}
          </button>
          <span className="muted">补录后请到互证屏点「② 实测刷新」按当前送达权威档重算。</span>
        </div>
      </div>

      <div className="panel">
        <table data-testid="receipt-table">
          <thead><tr><th>ID</th><th>投递标识</th><th>投递ID</th><th>收条单号</th><th>码</th><th>明细</th><th>时间</th></tr></thead>
          <tbody>
            {list.length === 0 && (
              <tr><td colSpan={7} className="muted">搜不到收条——该标识在收条栏无成功收条（缺收条阶段的预期结果）。</td></tr>
            )}
            {list.map((r) => (
              <tr key={r.id}>
                <td>{r.id}</td>
                <td className="mono">{r.投递标识 || "-"}</td>
                <td>{r.delivery_id}</td>
                <td className="mono">{r.receipt_no || "-"}</td>
                <td><span className={"tag " + (r.code === "成功" ? "tag-ok" : "tag-ok")}>{r.code}</span></td>
                <td>{r.detail}</td>
                <td>{r.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {msg && <div className="msg" data-testid="receipt-msg">{msg}</div>}
    </div>
  );
}
