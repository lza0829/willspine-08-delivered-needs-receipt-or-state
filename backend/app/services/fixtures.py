"""ack-gap 送达权威场景夹具。

所有夹具都直接落库成「既定事实」，不经过投递廊「冲投」按钮——
冲投在现网逻辑里会同时落收条，造不出「已投缺收条」的撕裂；
本单明确禁止在试验里点冲投，撕裂只能以夹具方式钉死。

初始主袋（seed 时幂等落库）：
- d-ack-gap      边端甲：状态=已投，无成功收条（主撕裂件）
- full-ack-ok    边端甲：状态=已投，有成功收条 RCP-FULL-ACK-OK-0001（对照袋，两档都绿）
- ack-gap-yi     边端乙：状态=已投，无成功收条（乙端缺收条夹具，甲的任何动作不得改写）

换面后由走查脚本/接口再造：
- ack-gap-tear2  边端甲：同构已投缺收条（切到听已投态后应亮绿，与 d-ack-gap 首帧反过来）
- ack-gap-tear3  边端乙：同构已投缺收条，不同投递标识（再核缺收条阶段权威不自行改口）
"""
from __future__ import annotations

from app.db import db
from app.services.common import now

# (biz_id, device_id, client_id, topic, receipt_no or None, reason)
INITIAL_FIXTURES = [
    {
        "biz_id": "d-ack-gap",
        "device_id": 1,
        "client_id": "cli-d-ack-gap",
        "topic": "ack-gap/d-ack-gap",
        "payload": "d-ack-gap：冲投只改投递态、未落收条的撕裂件",
        "reason": "冲投改态未落收条",
        "receipt_no": None,
        "receipt_code": None,
        "state_event": "d-ack-gap 状态字→已投（冲投只改投递态，不落收条）",
    },
    {
        "biz_id": "full-ack-ok",
        "device_id": 1,
        "client_id": "cli-full-ack-ok",
        "topic": "ack-ok/full-ack-ok",
        "payload": "full-ack-ok：已投且成功收条齐全的对照袋",
        "reason": "正常投递成功",
        "receipt_no": "RCP-FULL-ACK-OK-0001",
        "receipt_code": "OK",
        "state_event": "full-ack-ok 状态字→已投",
    },
    {
        "biz_id": "ack-gap-yi",
        "device_id": 2,
        "client_id": "cli-ack-gap-yi",
        "topic": "ack-gap/ack-gap-yi",
        "payload": "ack-gap-yi：边端乙已投缺收条夹具",
        "reason": "冲投改态未落收条（边端乙）",
        "receipt_no": None,
        "receipt_code": None,
        "state_event": "ack-gap-yi（边端乙）状态字→已投（缺收条）",
    },
]

TEAR_FIXTURE_TEMPLATE = {
    "topic_prefix": "ack-gap",
    "payload_suffix": "同构已投缺收条撕裂件",
    "reason": "冲投改态未落收条",
    "state_event_prefix": "状态字→已投（冲投只改投递态，不落收条）",
}


def _ensure_fixture(conn, spec: dict) -> dict:
    existing = conn.execute(
        "SELECT * FROM deliveries WHERE biz_id=?", (spec["biz_id"],)
    ).fetchone()
    if existing:
        return {"结果": "夹具已存在", "投递": dict(existing), "新建": False}

    t = now()
    dev = conn.execute(
        "SELECT id FROM devices WHERE id=?", (spec["device_id"],)
    ).fetchone()
    if not dev:
        raise RuntimeError(f"边端 {spec['device_id']} 不存在，无法落夹具 {spec['biz_id']}")

    cur = conn.execute(
        "INSERT INTO sessions(device_id, client_id, state, attached_will_id, opened_at, closed_at) "
        "VALUES (?,?, '离线', NULL, ?, ?)",
        (spec["device_id"], spec["client_id"], t, t),
    )
    sid = cur.lastrowid
    cur = conn.execute(
        "INSERT INTO wills(device_id, session_id, topic, payload, qos, retain, state, at) "
        "VALUES (?,?,?,?,1,'否','已投',?)",
        (spec["device_id"], sid, spec["topic"], spec["payload"], t),
    )
    wid = cur.lastrowid
    conn.execute("UPDATE sessions SET attached_will_id=? WHERE id=?", (wid, sid))
    cur = conn.execute(
        "INSERT INTO deliveries(will_id, session_id, device_id, biz_id, topic, payload, state, reason, at) "
        "VALUES (?,?,?,?,?,?, '已投', ?, ?)",
        (
            wid,
            sid,
            spec["device_id"],
            spec["biz_id"],
            spec["topic"],
            spec["payload"],
            spec["reason"],
            t,
        ),
    )
    did = cur.lastrowid

    # 轨迹一：已投改态，独立一笔事件（与收条事件分开）。
    conn.execute(
        "INSERT INTO events(device_id, kind, detail, at) VALUES (?,?,?,?)",
        (spec["device_id"], "投递态", f"投递{did} {spec['state_event']}", t),
    )

    receipt = None
    if spec.get("receipt_no"):
        cur = conn.execute(
            "INSERT INTO receipts(delivery_id, code, receipt_no, detail, at) VALUES (?,?,?,?,?)",
            (
                did,
                spec["receipt_code"] or "OK",
                spec["receipt_no"],
                f"主题{spec['topic']}｜成功收条",
                t,
            ),
        )
        rid = cur.lastrowid
        receipt = dict(
            conn.execute("SELECT * FROM receipts WHERE id=?", (rid,)).fetchone()
        )
        # 轨迹二：收条落下，独立一笔事件。
        conn.execute(
            "INSERT INTO events(device_id, kind, detail, at) VALUES (?,?,?,?)",
            (
                spec["device_id"],
                "收条",
                f"投递{did} {spec['biz_id']} 落成功收条 {spec['receipt_no']}（收条{rid}）",
                t,
            ),
        )

    # 给主撕裂件与对照袋各钉一条「投影格」基线，互证屏开箱即有两格可抄。
    if spec["biz_id"] in ("d-ack-gap", "full-ack-ok"):
        proj_text = (
            f"{spec['biz_id']}｜投影格：投递廊旁读状态字=已投"
            + ("，收条栏有成功收条" if receipt else "，收条栏搜不到成功收条")
        )
        conn.execute(
            "INSERT INTO verify_proj(device_id, biz_id, kind, projection, at) VALUES (?,?,?,?,?)",
            (spec["device_id"], spec["biz_id"], "送达核验", proj_text, t),
        )

    delivery = dict(
        conn.execute("SELECT * FROM deliveries WHERE id=?", (did,)).fetchone()
    )
    return {"结果": "夹具已落", "投递": delivery, "收条": receipt, "新建": True}


def ensure_ack_fixtures_conn(conn) -> list[dict]:
    """在调用方已开启的连接上幂等确保初始主袋三件。"""
    return [_ensure_fixture(conn, spec) for spec in INITIAL_FIXTURES]


def ensure_ack_fixtures() -> list[dict]:
    """seed_if_empty 调用：幂等确保初始主袋三件。"""
    with db() as conn:
        return ensure_ack_fixtures_conn(conn)


def create_tear_fixture(biz_id: str, device_id: int = 1) -> dict:
    """造一条同构「已投缺收条」夹具（ack-gap-tear2 / ack-gap-tear3）。

    标识必须与既有投递逐字不同；已存在则原样返回，绝不改写既有夹具
    （尤其边端乙的夹具不会被甲的造数动作覆盖）。
    """
    biz_id = biz_id.strip()
    if not biz_id:
        raise ValueError("投递标识不能为空")
    spec = {
        "biz_id": biz_id,
        "device_id": device_id,
        "client_id": f"cli-{biz_id}",
        "topic": f"{TEAR_FIXTURE_TEMPLATE['topic_prefix']}/{biz_id}",
        "payload": f"{biz_id}：{TEAR_FIXTURE_TEMPLATE['payload_suffix']}",
        "reason": TEAR_FIXTURE_TEMPLATE["reason"],
        "receipt_no": None,
        "receipt_code": None,
        "state_event": f"{biz_id} {TEAR_FIXTURE_TEMPLATE['state_event_prefix']}",
    }
    with db() as conn:
        return _ensure_fixture(conn, spec)


def backfill_receipt(biz_id: str | None = None, delivery_id: int | None = None,
                     receipt_no: str | None = None) -> dict:
    """收条栏「补录」入口：给已投缺收条的投递补一笔成功收条。

    只落收条与「补收条」事件，绝不改投递状态字（已投不得退回待投），
    也不动遗言状态。已有成功收条时幂等返回原收条，不重复落单。
    """
    with db() as conn:
        if biz_id:
            d = conn.execute(
                "SELECT * FROM deliveries WHERE biz_id=?", (biz_id.strip(),)
            ).fetchone()
        elif delivery_id is not None:
            d = conn.execute(
                "SELECT * FROM deliveries WHERE id=?", (delivery_id,)
            ).fetchone()
        else:
            return {"结果": "缺标识", "说明": "补录需要投递标识或投递ID"}
        if not d:
            return {"结果": "无投递", "说明": f"找不到投递 {biz_id or delivery_id}"}
        d = dict(d)
        existing = conn.execute(
            "SELECT * FROM receipts WHERE delivery_id=? ORDER BY id", (d["id"],)
        ).fetchall()
        succ = next((r for r in existing if r["code"].strip().upper() in
                     {"OK", "成功", "SUCCESS", "ACK", "DONE"}), None)
        if succ:
            return {
                "结果": "收条已存在",
                "投递": d,
                "收条": dict(succ),
                "说明": "该投递已有成功收条，补录幂等不重复落单",
            }
        if d["state"] != "已投":
            # 补录入口只服务「已投缺收条」；状态异常时不擅自改态。
            return {
                "结果": "不可补录",
                "投递": d,
                "说明": f"投递状态字={d['state']}，补录不改状态，仅对已投缺收条件补单",
            }
        t = now()
        no = receipt_no or f"RCP-{d['biz_id'] or d['id']}-BF"
        cur = conn.execute(
            "INSERT INTO receipts(delivery_id, code, receipt_no, detail, at) VALUES (?,?,?,?,?)",
            (d["id"], "成功", no, f"补录主题{d['topic']}｜成功收条", t),
        )
        rid = cur.lastrowid
        conn.execute(
            "INSERT INTO events(device_id, kind, detail, at) VALUES (?,?,?,?)",
            (
                d["device_id"],
                "补收条",
                f"投递{d['id']} {d['biz_id']} 补录成功收条 {no}（收条{rid}）；投递状态字保持已投",
                t,
            ),
        )
        return {
            "结果": "补录成功",
            "投递": dict(
                conn.execute("SELECT * FROM deliveries WHERE id=?", (d["id"],)).fetchone()
            ),
            "收条": dict(
                conn.execute("SELECT * FROM receipts WHERE id=?", (rid,)).fetchone()
            ),
        }
