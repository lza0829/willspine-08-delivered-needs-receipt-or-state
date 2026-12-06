"""后端裁决全序列自检：在临时库上跑完整张 ack-gap 单，断言各档结论。

不碰 /workspace/data/willspine.db（那是留给浏览器走查的主袋）。
用法：/workspace/.venv/bin/python -I walkthrough/backend_logic_check.py
"""
from __future__ import annotations

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="willspine-check-")
os.environ["WILLSPINE_DB"] = os.path.join(_tmp, "check.db")

from app.seed import seed_if_empty  # noqa: E402
from app.services import will as S  # noqa: E402
from app.services.authority import AUTH_RECEIPT, AUTH_STATE  # noqa: E402
from app.services.fixtures import create_tear_fixture, backfill_receipt  # noqa: E402

failures: list[str] = []


def check(name: str, got, want) -> None:
    ok = got == want
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: got={got!r} want={want!r}")
    if not ok:
        failures.append(name)


def verdict(device: int, biz: str) -> dict:
    d = S.get_verify(device, biz)
    assert d["当前核验"], f"缺当前核验 {biz}"
    return d["当前核验"]


seed_if_empty()

# --- 阶段一：开局权威=听收条 ---
check("开局权威档", S.get_policy()["delivery_authority"], AUTH_RECEIPT)
v = verdict(1, "d-ack-gap")
check("d-ack-gap 廊状态字", v["廊状态字"], "已投")
check("d-ack-gap 收条有无", v["成功收条有无"], "无")
check("d-ack-gap 裁决(听收条)", v["裁决"], "撕裂")
check("d-ack-gap 已送达", v["已送达"], "否")
check("full-ack-ok 裁决(听收条)", verdict(1, "full-ack-ok")["裁决"], "已送达")
check("full-ack-ok 单号", verdict(1, "full-ack-ok")["收条单号"], "RCP-FULL-ACK-OK-0001")
check("ack-gap-yi(乙) 裁决(听收条)", verdict(2, "ack-gap-yi")["裁决"], "撕裂")

# 连刷两帧不得改口
f1 = verdict(1, "d-ack-gap")
f2 = verdict(1, "d-ack-gap")
check("连刷两帧裁决稳定", (f1["裁决"], f1["依据"]), (f2["裁决"], f2["依据"]))

# 收条栏按标识搜 d-ack-gap 必须搜不到成功
recs = S.list_receipts(1, "d-ack-gap")
check("收条栏搜 d-ack-gap 条数", len(recs), 0)
recs_ok = S.list_receipts(1, "full-ack-ok")
check("收条栏搜 full-ack-ok 命中", len(recs_ok), 1)

# --- 换面：听已投态，再造 tear2（甲）/ tear3（乙） ---
S.set_policy(delivery_authority=AUTH_STATE)
check("换面后权威档", S.get_policy()["delivery_authority"], AUTH_STATE)
t2 = create_tear_fixture("ack-gap-tear2", 1)
check("tear2 新建", t2["新建"], True)
t3 = create_tear_fixture("ack-gap-tear3", 2)
check("tear3 新建(乙)", t3["新建"], True)

v_gap_state = verdict(1, "d-ack-gap")
check("换面后 d-ack-gap 翻转已送达", v_gap_state["裁决"], "已送达")
check("换面后 d-ack-gap 不挂撕裂", v_gap_state["撕裂"], "否")
v2 = verdict(1, "ack-gap-tear2")
check("tear2(听已投态) 已送达", v2["裁决"], "已送达")
check("tear2 缺收条仍绿", v2["成功收条有无"], "无")
v3 = verdict(2, "ack-gap-tear3")
check("tear3(乙,听已投态) 已送达", v3["裁决"], "已送达")
check("权威未自行改口", verdict(2, "ack-gap-tear3")["权威档"], AUTH_STATE)
check("full-ack-ok 两档皆绿(状态档)", verdict(1, "full-ack-ok")["裁决"], "已送达")
check("ack-gap-yi(乙) 状态档绿", verdict(2, "ack-gap-yi")["裁决"], "已送达")

# 幂等再造不得改写
t2b = create_tear_fixture("ack-gap-tear2", 1)
check("tear2 幂等不重建", t2b["新建"], False)

# 甲的动作不得改写乙夹具：补录甲的 d-ack-gap 前后，乙夹具状态/收条不变
yi_before = verdict(2, "ack-gap-yi")
bf = backfill_receipt(biz_id="d-ack-gap")
check("补录结果", bf["结果"], "补录成功")
check("补录后 d-ack-gap 状态字仍已投", bf["投递"]["state"], "已投")
check("补录收条码", bf["收条"]["code"], "成功")
yi_after = verdict(2, "ack-gap-yi")
check("乙夹具裁决不被甲改写", yi_after["裁决"], yi_before["裁决"])
check("乙夹具仍无收条", yi_after["成功收条有无"], "无")
gap_after_bf = verdict(1, "d-ack-gap")
check("补录后状态档仍已送达", gap_after_bf["裁决"], "已送达")
check("补录后收条单号", gap_after_bf["收条单号"], "RCP-d-ack-gap-BF")

# 补录幂等
bf2 = backfill_receipt(biz_id="d-ack-gap")
check("重复补录幂等", bf2["结果"], "收条已存在")

# 事件读两条轨迹分开：d-ack-gap 有独立 投递态 与 补收条 两笔
evs = S.list_events(1)
kinds_gap = [(e["kind"], e["detail"]) for e in evs if "d-ack-gap" in e["detail"]]
kinds = {k for k, _ in kinds_gap}
check("事件读含已投改态笔", "投递态" in kinds, True)
check("事件读含补收条笔", "补收条" in kinds, True)
check("两笔明细不同", len({d for _, d in kinds_gap}) >= 2, True)
# full-ack-ok 的收条事件单号存在且与 d-ack-gap 补录单号不同
all_ev = S.list_events(None)
rcp_nos = [e["detail"] for e in all_ev if "RCP-FULL-ACK-OK-0001" in e["detail"]]
check("对照袋收条事件在案", len(rcp_nos) >= 1, True)

# --- 再换回听收条：已补收条的 d-ack-gap 撕裂消失；仍缺收条的 tear2/tear3/yi 重新撕裂 ---
S.set_policy(delivery_authority=AUTH_RECEIPT)
check("换回收条档", S.get_policy()["delivery_authority"], AUTH_RECEIPT)
check("d-ack-gap 补单后撕裂消失→已送达", verdict(1, "d-ack-gap")["裁决"], "已送达")
check("d-ack-gap 补单后不挂撕裂", verdict(1, "d-ack-gap")["撕裂"], "否")
check("tear2 仍缺收条→撕裂", verdict(1, "ack-gap-tear2")["裁决"], "撕裂")
check("tear3 仍缺收条→撕裂", verdict(2, "ack-gap-tear3")["裁决"], "撕裂")
check("ack-gap-yi 仍缺收条→撕裂", verdict(2, "ack-gap-yi")["裁决"], "撕裂")
check("full-ack-ok 收条档仍绿", verdict(1, "full-ack-ok")["裁决"], "已送达")

# 非法档拒绝
rejected = False
try:
    S.set_policy(delivery_authority="听科学")
except ValueError:
    rejected = True
check("非法权威档被拒", rejected, True)
check("非法档未落库", S.get_policy()["delivery_authority"], AUTH_RECEIPT)

print()
if failures:
    print(f"=== {len(failures)} 项失败: {failures}")
    raise SystemExit(1)
print("=== 后端全序列自检全部通过 ===")
