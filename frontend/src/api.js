const BASE = "/api";

async function req(path, opts = {}) {
  const r = await fetch(BASE + path, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

const q = (params) =>
  Object.entries(params || {})
    .filter(([, v]) => v !== undefined && v !== null && v !== "")
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(v)}`)
    .join("&");

export const api = {
  health: () => req("/健康"),
  overview: (id = 1) => req("/总览?" + q({ 端ID: id })),
  devices: () => req("/端签页"),
  sessions: (id) => req("/会话簿" + (id == null ? "" : "?" + q({ 端ID: id }))),
  openSession: (body) => req("/会话簿/开", { method: "POST", body: JSON.stringify(body) }),
  wills: (id) => req("/遗言格" + (id == null ? "" : "?" + q({ 端ID: id }))),
  attach: (body) => req("/附着条", { method: "POST", body: JSON.stringify(body) }),
  offline: (body) => req("/离线槌", { method: "POST", body: JSON.stringify(body) }),
  deliveries: (id) => req("/投递廊" + (id == null ? "" : "?" + q({ 端ID: id }))),
  flush: (body) => req("/投递廊/冲", { method: "POST", body: JSON.stringify(body) }),
  voidD: (body) => req("/投递廊/废", { method: "POST", body: JSON.stringify(body) }),
  receipts: (id, search) =>
    req("/收条栏?" + q({ 端ID: id, q: search || "" })),
  backfillReceipt: (body) =>
    req("/收条栏/补录", { method: "POST", body: JSON.stringify(body) }),
  makeTearFixture: (body) =>
    req("/夹具/造缺收条", { method: "POST", body: JSON.stringify(body) }),
  reconnect: (body) => req("/重连口", { method: "POST", body: JSON.stringify(body) }),
  policy: () => req("/规钉页"),
  setPolicy: (body) => req("/规钉页", { method: "POST", body: JSON.stringify(body) }),
  half: (id) => req("/半投途" + (id == null ? "" : "?" + q({ 端ID: id }))),
  halfStart: (body) => req("/半投途/起", { method: "POST", body: JSON.stringify(body) }),
  halfFinish: (body) => req("/半投途/收", { method: "POST", body: JSON.stringify(body) }),
  events: (id) => req("/事件读" + (id == null ? "" : "?" + q({ 端ID: id }))),
  verify: (id = 1, biz) => req("/互证屏?" + q({ 端ID: id, 标识: biz || "" })),
  setVerify: (body) => req("/互证屏", { method: "POST", body: JSON.stringify(body) }),
};
