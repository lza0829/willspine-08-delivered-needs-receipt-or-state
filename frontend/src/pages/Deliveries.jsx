import React, { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

export default function Deliveries() {
  const [did, setDid] = useState(1);
  const [list, setList] = useState([]);
  const [tid, setTid] = useState(1);
  const [filter, setFilter] = useState("");
  const [msg, setMsg] = useState("");
  const load = async () => setList((await api.deliveries(did)).列表 || []);
  useEffect(() => { load().catch(console.error); /* eslint-disable-next-line */ }, [did]);
  const flush = async () => {
    setMsg(formatResult(await api.flush({ 投递ID: tid })));
    await load();
  };
  const voidD = async () => {
    setMsg(formatResult(await api.voidD({ 投递ID: tid, 原因: "人工作废" })));
    await load();
  };
  const shown = useMemo(() => {
    const f = filter.trim();
    if (!f) return list;
    return list.filter((d) =>
      (d.biz_id || "").includes(f) || String(d.id).includes(f) || d.state.includes(f) || d.topic.includes(f)
    );
  }, [list, filter]);
  return (
    <div>
      <h1>投递廊</h1>
      <p className="lead">异常断开触发的遗言投递队列。可冲成已投，也可作废。本单走查只做已投旁读：逐字核对投递标识与状态字，不在本试验点「冲投」。</p>
      <div className="row">
        <label>端ID<input type="number" value={did} onChange={(e) => setDid(+e.target.value || 1)} /></label>
        <label>投递ID（冲/废用）<input type="number" value={tid} onChange={(e) => setTid(+e.target.value || 1)} /></label>
        <label className="biz-label">旁读筛选（标识/状态/主题）
          <input
            data-testid="delivery-filter"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            placeholder="例如 d-ack-gap"
            style={{ minWidth: 220 }}
          />
        </label>
        <button onClick={flush}>冲投</button>
        <button className="secondary" onClick={voidD}>作废</button>
        <button className="secondary" onClick={load}>刷新</button>
      </div>
      <div className="panel">
        <table data-testid="delivery-table">
          <thead><tr><th>ID</th><th>投递标识（与互证屏逐字一致）</th><th>遗言</th><th>会话</th><th>主题</th><th>状态字</th><th>原因</th><th>时间</th></tr></thead>
          <tbody>
            {shown.map((d) => (
              <tr key={d.id} data-testid={"delivery-row-" + (d.biz_id || d.id)}>
                <td>{d.id}</td>
                <td className="mono biz-cell" data-testid={"delivery-biz-" + (d.biz_id || d.id)}>{d.biz_id || "-"}</td>
                <td>{d.will_id}</td><td>{d.session_id}</td>
                <td>{d.topic}</td>
                <td><span className={"state-word state-" + d.state} data-testid={"delivery-state-" + (d.biz_id || d.id)}>{d.state}</span></td>
                <td>{d.reason}</td><td>{d.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
