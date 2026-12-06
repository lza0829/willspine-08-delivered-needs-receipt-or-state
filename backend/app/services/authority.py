"""送达权威口径：互证屏「投影 vs 实测」裁决的唯一依据。

两档权威（规钉页「送达权威」单选，选定后整个窗口同一种口径）：

- 听收条：只有存在「成功收条」才判已送达。廊上虽标已投但收条栏搜不到
  成功收条时，裁决为「撕裂」，送达结论为未送达——绝不能写已送达。
- 听已投态：投递廊状态字等于「已投」即判已送达；不得只因缺收条判未送达，
  也不挂撕裂标记（缺收条只作旁证缺口记录）。

补不补收条不写进规则本身；补录后所有结论按当前档重算。
"""
from __future__ import annotations

AUTH_RECEIPT = "听收条"
AUTH_STATE = "听已投态"
AUTHORITIES = (AUTH_RECEIPT, AUTH_STATE)

# 收条码里算作「成功收条」的取值（历史冲投落 OK，补录落 成功）。
SUCCESS_CODES = {"OK", "成功", "SUCCESS", "ACK", "DONE"}

VERDICT_DELIVERED = "已送达"
VERDICT_NOT_DELIVERED = "未送达"
VERDICT_TORN = "撕裂"


def is_success_receipt(code: str | None) -> bool:
    return bool(code) and code.strip().upper() in SUCCESS_CODES


def pick_success_receipt(receipts: list[dict]) -> dict | None:
    for r in receipts:
        if is_success_receipt(r.get("code")):
            return r
    return None


def evaluate(delivery: dict, receipts: list[dict], authority: str) -> dict:
    """对单条投递做送达裁决，返回投影/实测两格所需的全部抄录字段。"""
    biz = delivery.get("biz_id") or f"投递{delivery.get('id')}"
    state = delivery.get("state") or ""
    corridor_delivered = state == "已投"
    succ = pick_success_receipt(receipts)
    has_receipt = succ is not None

    receipt_no = ""
    receipt_code = ""
    if succ:
        receipt_code = succ.get("code") or ""
        receipt_no = succ.get("receipt_no") or succ.get("code") or f"收条{succ.get('id')}"

    # 实测格：只摆当场读到的两样事实，不掺裁决。
    if has_receipt:
        measure_cell = (
            f"{biz}｜实测：投递廊状态字={state or '空'}；"
            f"成功收条=有（单号 {receipt_no}，码 {receipt_code}）"
        )
    else:
        measure_cell = (
            f"{biz}｜实测：投递廊状态字={state or '空'}；"
            "成功收条=无（收条栏按标识搜不到成功收条）"
        )

    basis = ""
    if authority == AUTH_STATE:
        if corridor_delivered:
            verdict = VERDICT_DELIVERED
            delivered = True
            if has_receipt:
                basis = (
                    f"权威档=听已投态：廊上状态字=已投，且有成功收条 {receipt_no}，"
                    "两证齐→已送达"
                )
            else:
                basis = (
                    "权威档=听已投态：廊上状态字=已投即足→已送达；"
                    "缺收条不翻案（仅记旁证缺口，不挂撕裂）"
                )
        else:
            verdict = VERDICT_NOT_DELIVERED
            delivered = False
            basis = f"权威档=听已投态：廊上状态字={state or '空'}，非已投→未送达"
    else:  # AUTH_RECEIPT（默认档，未知值也按听收条从严处理）
        if has_receipt:
            verdict = VERDICT_DELIVERED
            delivered = True
            basis = f"权威档=听收条：成功收条 {receipt_no} 在栏→已送达"
        elif corridor_delivered:
            verdict = VERDICT_TORN
            delivered = False
            basis = (
                "权威档=听收条：廊上标已投但收条栏无成功收条，投影与实测撕裂；"
                "互证不得写已送达→裁决撕裂，送达结论=未送达"
            )
        else:
            verdict = VERDICT_NOT_DELIVERED
            delivered = False
            basis = f"权威档=听收条：无成功收条且廊上状态字={state or '空'}→未送达"

    return {
        "投递标识": biz,
        "投递ID": delivery.get("id"),
        "端ID": delivery.get("device_id"),
        "廊状态字": state,
        "廊已投": corridor_delivered,
        "成功收条有无": "有" if has_receipt else "无",
        "收条单号": receipt_no,
        "收条码": receipt_code,
        "权威档": authority,
        "裁决": verdict,
        "已送达": "是" if delivered else "否",
        "撕裂": "是" if verdict == VERDICT_TORN else "否",
        "依据": basis,
        "实测格": measure_cell,
    }
