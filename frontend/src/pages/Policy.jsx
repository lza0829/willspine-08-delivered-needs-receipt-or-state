import React, { useEffect, useState } from "react";
import { api } from "../api";
import { formatResult } from "../format";

const AUTHORITIES = ["听收条", "听已投态"];

export default function Policy() {
  const [pol, setPol] = useState(null);
  const [ttl, setTtl] = useState(300);
  const [auto, setAuto] = useState("是");
  const [voidR, setVoidR] = useState("否");
  const [freeze, setFreeze] = useState("否");
  const [authority, setAuthority] = useState("听收条");
  const [msg, setMsg] = useState("");
  const [saving, setSaving] = useState(false);
  const load = async () => {
    const p = await api.policy();
    setPol(p);
    setTtl(p.ttl_sec);
    setAuto(p.auto_fire);
    setVoidR(p.void_on_reconnect);
    setFreeze(p.freeze);
    setAuthority(p.delivery_authority || "听收条");
  };
  useEffect(() => { load().catch(console.error); }, []);
  const save = async () => {
    setSaving(true);
    try {
      setMsg(formatResult(await api.setPolicy({
        TTL秒: ttl, 自动投递: auto, 重连作废: voidR, 冻结: freeze, 送达权威: authority,
      })));
      await load();
    } catch (e) {
      setMsg("保存被拒：" + e.message);
    } finally {
      setSaving(false);
    }
  };
  return (
    <div>
      <h1>规钉页</h1>
      <p className="lead">遗嘱 TTL、异常是否自动投递、重连是否作废、全局冻结。半投途会把当时快照钉住。「送达权威」专管互证屏的投影与实测如何裁决「是否已送达」。</p>

      <div className="panel authority-panel" data-testid="送达权威档">
        <div className="authority-head">
          <div>
            <div className="authority-title">送达权威（本单钉的是已送达到底听哪边）</div>
            <div className="authority-sub">选定后整个窗口同一种口径；收条以后补不补不写进规则，补录后一律按当前档重算。</div>
          </div>
          <div className={"authority-badge " + (authority === "听收条" ? "badge-receipt" : "badge-state")} data-testid="当前权威档">
            当前档：{authority}
          </div>
        </div>
        <div className="authority-options">
          {AUTHORITIES.map((a) => (
            <label key={a} className={"authority-option " + (authority === a ? "sel" : "")}>
              <input
                type="radio"
                name="delivery_authority"
                value={a}
                checked={authority === a}
                onChange={() => setAuthority(a)}
              />
              <span className="ao-name">{a}</span>
              <span className="ao-desc">
                {a === "听收条"
                  ? "没有成功收条时，互证不得写已送达：须呈未送达或撕裂（d-ack-gap 这类已投缺收条 → 撕裂红灯）。"
                  : "投递廊状态字=已投即可给已送达；不得只因缺收条判未送达（同构缺收条件亮绿灯）。"}
              </span>
            </label>
          ))}
        </div>
      </div>

      <div className="row">
        <label>TTL秒<input type="number" value={ttl} onChange={(e) => setTtl(+e.target.value || 0)} /></label>
        <label>自动投递
          <select value={auto} onChange={(e) => setAuto(e.target.value)}>
            <option value="是">是</option><option value="否">否</option>
          </select>
        </label>
        <label>重连作废
          <select value={voidR} onChange={(e) => setVoidR(e.target.value)}>
            <option value="否">否</option><option value="是">是</option>
          </select>
        </label>
        <label>冻结
          <select value={freeze} onChange={(e) => setFreeze(e.target.value)}>
            <option value="否">否</option><option value="是">是</option>
          </select>
        </label>
        <button onClick={save} disabled={saving}>保存规钉</button>
        <button className="secondary" onClick={load}>刷新</button>
      </div>
      {pol && (
        <div className="kpi">
          <div className="cell"><div className="n">{pol.ttl_sec}</div><div className="l">TTL秒</div></div>
          <div className="cell"><div className="n">{pol.auto_fire}</div><div className="l">自动投递</div></div>
          <div className="cell"><div className="n">{pol.void_on_reconnect}</div><div className="l">重连作废</div></div>
          <div className="cell"><div className="n">{pol.freeze}</div><div className="l">冻结</div></div>
          <div className="cell"><div className="n authority-kpi">{pol.delivery_authority || "听收条"}</div><div className="l">送达权威档</div></div>
        </div>
      )}
      {msg && <div className="msg">{msg}</div>}
    </div>
  );
}
