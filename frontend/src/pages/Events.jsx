import React, { useEffect, useMemo, useState } from "react";
import { api } from "../api";

export default function Events() {
  const [did, setDid] = useState(1);
  const [list, setList] = useState([]);
  const [kind, setKind] = useState("全部");
  const [kw, setKw] = useState("");
  const load = async () => setList((await api.events(did)).列表 || []);
  useEffect(() => { load().catch(console.error); /* eslint-disable-next-line */ }, [did]);
  const kinds = useMemo(() => ["全部", ...Array.from(new Set(list.map((e) => e.kind)))], [list]);
  const shown = useMemo(() => {
    return list.filter((e) => {
      if (kind !== "全部" && e.kind !== kind) return false;
      const f = kw.trim();
      if (f && !(`${e.kind} ${e.detail}`.includes(f))) return false;
      return true;
    });
  }, [list, kind, kw]);
  return (
    <div>
      <h1>事件读</h1>
      <p className="lead">附着、离线、投递态改态、收条落下、补收条、重连、规钉变更等流水。已投改态（投递态）与收条落账（收条/补收条）是两笔分开的事件，可按种类分轨抄录。</p>
      <div className="row">
        <label>端ID<input type="number" value={did} onChange={(e) => setDid(+e.target.value || 1)} /></label>
        <label>种类
          <select value={kind} onChange={(e) => setKind(e.target.value)} data-testid="event-kind-filter">
            {kinds.map((k) => <option key={k} value={k}>{k}</option>)}
          </select>
        </label>
        <label className="biz-label">明细关键字
          <input value={kw} onChange={(e) => setKw(e.target.value)} placeholder="例如 d-ack-gap / 收条" style={{ minWidth: 220 }} />
        </label>
        <button className="secondary" onClick={load}>刷新</button>
      </div>
      <div className="panel">
        <table data-testid="event-table">
          <thead><tr><th>ID</th><th>种类（轨迹）</th><th>明细</th><th>时间</th></tr></thead>
          <tbody>
            {shown.map((e) => (
              <tr key={e.id} data-testid={"event-row-" + e.id}>
                <td>{e.id}</td>
                <td><span className={"kind-tag kind-" + e.kind}>{e.kind}</span></td>
                <td className="event-detail">{e.detail}</td>
                <td>{e.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
