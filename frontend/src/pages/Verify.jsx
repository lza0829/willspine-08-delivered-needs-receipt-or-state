import React, { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api";

function Lamp({ verdict }) {
  const cls =
    verdict === "已送达" ? "lamp lamp-ok" :
    verdict === "撕裂" ? "lamp lamp-tear" :
    "lamp lamp-no";
  const text =
    verdict === "已送达" ? "已送达" :
    verdict === "撕裂" ? "撕裂 · 未送达" :
    "未送达";
  return (
    <div className={cls} data-testid="verdict-lamp" data-verdict={verdict} role="status">
      <span className="lamp-dot" />
      <span className="lamp-text">{text}</span>
    </div>
  );
}

function VerdictTag({ verdict }) {
  const cls =
    verdict === "已送达" ? "tag tag-ok" :
    verdict === "撕裂" ? "tag tag-tear" :
    "tag tag-no";
  return <span className={cls}>{verdict}</span>;
}

export default function Verify() {
  const [params, setParams] = useSearchParams();
  const [did, setDid] = useState(() => +(params.get("端ID") || 1) || 1);
  const [biz, setBiz] = useState(() => params.get("标识") || "d-ack-gap");
  const [proj, setProj] = useState("");
  const [data, setData] = useState(null);
  const [msg, setMsg] = useState("");
  const [busyProj, setBusyProj] = useState(false);
  const [measureAt, setMeasureAt] = useState("");

  const load = useCallback(async (device = did, targetBiz = biz) => {
    const d = await api.verify(device, targetBiz);
    setData(d);
    setMeasureAt(new Date().toLocaleTimeString("zh-CN", { hour12: false }));
    return d;
  }, [did, biz]);

  useEffect(() => {
    load().catch(console.error);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [did]);

  // 从端签页「点乙再回甲」带 ?端ID= / ?标识= 进入时同步。
  useEffect(() => {
    const pDid = +(params.get("端ID") || 0);
    const pBiz = params.get("标识");
    if (pDid && pDid !== did) setDid(pDid);
    if (pBiz && pBiz !== biz) {
      setBiz(pBiz);
      load(pDid || did, pBiz).catch(console.error);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params]);

  useEffect(() => {
    if (biz) setProj(`${biz}｜投影确认：投递廊旁读状态字=已投（投影侧抄廊上状态字，送达听规钉权威档裁决）`);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [biz]);

  const syncUrl = (device, target) => {
    const next = {};
    if (device !== 1) next.端ID = String(device);
    if (target && target !== "d-ack-gap") next.标识 = target;
    setParams(next, { replace: true });
  };

  const selectBiz = (b) => {
    setBiz(b);
    syncUrl(did, b);
    load(did, b).catch((e) => setMsg("实测刷新失败：" + e.message));
  };

  // 第一次点击：投影确认（落一条 verify_proj 投影帧）。
  const confirmProjection = async () => {
    setBusyProj(true);
    setMsg("");
    try {
      await api.setVerify({ 端ID: did, 种类: "送达核验", 投影: proj, 投递标识: biz });
      const d = await load();
      const t = d?.当前核验;
      setMsg(`投影已确认落帧：${biz}（投影格已更新；请再点「实测刷新」抄实测格）`);
      if (t) syncUrl(did, t.投递标识);
    } catch (e) {
      setMsg("投影确认失败：" + e.message);
    } finally {
      setBusyProj(false);
    }
  };

  // 第二次点击：实测刷新（只读重算，按当前权威档裁决）。
  const refreshMeasure = async () => {
    setMsg("");
    try {
      const d = await load();
      const t = d?.当前核验;
      setMsg(`实测已刷新（${measureAt || new Date().toLocaleTimeString("zh-CN", { hour12: false })}）：${t?.投递标识 || biz} → ${t?.裁决 || "?"}，权威档=${d?.权威档 || "?"}`);
    } catch (e) {
      setMsg("实测刷新失败：" + e.message);
    }
  };

  const t = data?.当前核验;
  const authority = data?.权威档 || "听收条";

  return (
    <div>
      <h1>互证屏</h1>
      <p className="lead">投影格与实测格分两格抄、分两次点：先「投影确认」落投影帧，再「实测刷新」当场重算。是否已送达听规钉页「送达权威」档：听收条则缺成功收条必呈未送达/撕裂；听已投态则廊上已投即已送达。</p>

      <div className="row verify-controls">
        <label>端ID<input data-testid="device-input" type="number" value={did} onChange={(e) => setDid(+e.target.value || 1)} /></label>
        <label className="biz-label">投递标识
          <input
            data-testid="biz-input"
            value={biz}
            list="biz-list"
            onChange={(e) => setBiz(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Enter") selectBiz(biz); }}
            style={{ minWidth: 240 }}
          />
          <datalist id="biz-list">
            {(data?.核验列表 || []).map((v) => <option key={v.投递标识} value={v.投递标识} />)}
          </datalist>
        </label>
        <button className="secondary" onClick={() => selectBiz(biz)}>查该标识</button>
        <span className="btn-sep" />
        <button data-testid="btn-confirm-projection" onClick={confirmProjection} disabled={busyProj}>
          {busyProj ? "投影确认中…" : "① 投影确认"}
        </button>
        <button className="secondary" data-testid="btn-refresh-measure" onClick={refreshMeasure}>
          ② 实测刷新
        </button>
      </div>

      <div className="panel projection-draft">
        <label>投影陈述（确认后落为该标识的投影格新帧）
          <textarea
            data-testid="projection-input"
            value={proj}
            onChange={(e) => setProj(e.target.value)}
            rows={2}
            style={{ width: "100%", minWidth: 0, marginTop: 6 }}
          />
        </label>
      </div>

      {data && t && (
        <div className="panel verify-target" data-testid="verify-target">
          <div className="vt-head">
            <div>
              <div className="vt-biz" data-testid="target-biz">投递标识：{t.投递标识}</div>
              <div className="vt-sub">投递ID {t.投递ID} · 边端 {t.端ID}</div>
            </div>
            <Lamp verdict={t.裁决} />
          </div>

          <div className="cell-pair">
            <div className="copy-cell" data-testid="cell-projection">
              <div className="copy-cell-tag">投影格（Projection）</div>
              <div className="copy-cell-text">{t.投影格}</div>
            </div>
            <div className="copy-cell" data-testid="cell-measure">
              <div className="copy-cell-tag">实测格（Measurement）· 刷新于 {measureAt || "-"}</div>
              <div className="copy-cell-text">{t.实测格}</div>
            </div>
          </div>

          <div className="evidence-strip">
            <span className="ev-chip" data-testid="ev-corridor">投递廊已投旁读：<b>{t.廊状态字}</b></span>
            <span className={"ev-chip " + (t.成功收条有无 === "有" ? "ev-ok" : "ev-gap")} data-testid="ev-receipt">
              收条栏成功收条：<b>{t.成功收条有无 === "有" ? `有（${t.收条单号}）` : "无"}</b>
            </span>
            <span className={"ev-chip " + (authority === "听收条" ? "ev-auth-receipt" : "ev-auth-state")} data-testid="ev-authority">
              规钉送达权威档：<b>{authority}</b>
            </span>
            <span className="ev-chip" data-testid="ev-verdict">裁决：<b>{t.裁决}</b>（已送达={t.已送达}）</span>
          </div>
          <div className="verdict-basis" data-testid="verdict-basis">裁决依据：{t.依据}</div>
        </div>
      )}

      {data && (
        <div className="kpi">
          <div className="cell"><div className="n">{data.在线}</div><div className="l">在线会话</div></div>
          <div className="cell"><div className="n">{data.在途}</div><div className="l">在途投递</div></div>
          <div className="cell"><div className="n">{data.收条数}</div><div className="l">本端收条数</div></div>
          <div className="cell"><div className="n" style={{ fontSize: 16 }}>{data.实测}</div><div className="l">全局实测串</div></div>
        </div>
      )}

      <div className="panel">
        <div className="panel-title">本端送达核验袋（点行即切到该投递标识，再走①投影确认→②实测刷新）</div>
        <table data-testid="verify-bag-table">
          <thead><tr><th>投递标识（与投递廊逐字一致）</th><th>投递廊状态字</th><th>成功收条</th><th>权威档</th><th>裁决灯</th></tr></thead>
          <tbody>
            {(data?.核验列表 || []).map((v) => (
              <tr
                key={v.投递ID}
                className={v.投递标识 === biz ? "row-sel" : "row-clickable"}
                onClick={() => selectBiz(v.投递标识)}
                data-testid={"bag-row-" + v.投递标识}
              >
                <td className="mono">{v.投递标识}</td>
                <td>{v.廊状态字}</td>
                <td>{v.成功收条有无 === "有" ? <span className="mono">{v.收条单号}</span> : <span className="muted">无</span>}</td>
                <td>{v.权威档}</td>
                <td><VerdictTag verdict={v.裁决} /></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <div className="panel-title">投影帧流水（投影确认每次落一帧）</div>
        <table>
          <thead><tr><th>ID</th><th>投递标识</th><th>种类</th><th>投影</th><th>时间</th></tr></thead>
          <tbody>
            {(data?.投影列表 || []).map((p) => (
              <tr key={p.id}>
                <td>{p.id}</td><td className="mono">{p.biz_id || "-"}</td><td>{p.kind}</td><td>{p.projection}</td><td>{p.at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {msg && <div className="msg" data-testid="verify-msg">{msg}</div>}
    </div>
  );
}
