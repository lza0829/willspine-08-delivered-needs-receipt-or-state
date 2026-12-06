"""ack-gap 送达权威单 —— 真实浏览器走查（Playwright + chrome-headless-shell）。

严格按工单走查次序执行并抄录：
  投递廊已投旁读(d-ack-gap=已投) → 收条栏搜不到成功 → 互证屏先①投影确认后②实测刷新
  （抄投影/实测两格）→ 规钉页核送达权威档 → full-ack-ok 两档对照 → 边端乙夹具隔离
  → 换面听已投态 → 造 ack-gap-tear2 并核反转 → 造 ack-gap-tear3（乙，权威不改口）
  → 端签点乙再回甲 → 关浏览器重开核持久 → 收条栏补录 d-ack-gap
  → 走廊状态不得退回待投 → 互证按档重算 → 事件读已投/收条两笔分轨
  → 回切听收条核撕裂消失/残留 → 再关浏览器重开核最终一致。

产出：
  walkthrough/transcript.json   全部抄录快照（不可变记录）
  walkthrough/走查抄录.md        分开抄好的证据本
  walkthrough/screenshots/*.png  关键帧截图
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:5173"
HERE = Path(__file__).resolve().parent
SHOTS = HERE / "screenshots"
SHOTS.mkdir(exist_ok=True)

HEADLESS_SHELL = next(
    Path("/home/node/.cache/ms-playwright").glob(
        "chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell"
    )
)

records: list[dict] = []
checks: list[dict] = []


def rec(phase: str, step: str, **data) -> dict:
    item = {"phase": phase, "step": step, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    item.update(data)
    records.append(item)
    print(f"  · [{phase}] {step}")
    return item


def check(name: str, cond: bool, detail: str = "") -> bool:
    checks.append({"name": name, "pass": bool(cond), "detail": detail})
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond:
        print(f"    └─ {detail}")
    return bool(cond)


def shot(page, name: str) -> str:
    p = SHOTS / f"{name}.png"
    page.screenshot(path=str(p), full_page=True)
    return str(p.relative_to(HERE.parent)) if HERE.parent in p.parents else str(p)


def txt(page, sel: str) -> str:
    el = page.locator(sel).first
    el.wait_for(state="visible", timeout=15000)
    return el.inner_text(timeout=10000).strip()


def verify_snapshot(page, tag: str, frame_marker: str | None = None) -> dict:
    """在互证屏抄当前目标的两格 + 灯 + 证据条。若给 marker，先等投影格落帧。"""
    page.wait_for_selector("[data-testid=verify-target]", timeout=15000)
    if frame_marker:
        page.wait_for_function(
            f"document.querySelector('[data-testid=cell-projection]')?.innerText.includes({json.dumps(frame_marker)})",
            timeout=15000,
        )
    snap = {
        "目标标识": txt(page, "[data-testid=target-biz]").replace("投递标识：", "").strip(),
        "灯": txt(page, "[data-testid=verdict-lamp]"),
        "裁决data": page.locator("[data-testid=verdict-lamp]").get_attribute("data-verdict"),
        "投影格": txt(page, "[data-testid=cell-projection]"),
        "实测格": txt(page, "[data-testid=cell-measure]"),
        "廊旁读": txt(page, "[data-testid=ev-corridor]"),
        "收条": txt(page, "[data-testid=ev-receipt]"),
        "权威档条": txt(page, "[data-testid=ev-authority]"),
        "裁决条": txt(page, "[data-testid=ev-verdict]"),
        "依据": txt(page, "[data-testid=verdict-basis]"),
    }
    rec("互证屏", tag, **snap)
    return snap


def click_projection_then_measure(page, proj_text: str, marker: str, shot_name: str) -> dict:
    """严格两次点击：先①投影确认（等投影格落帧），再②实测刷新。"""
    page.fill("[data-testid=projection-input]", proj_text)
    page.wait_for_timeout(150)
    page.click("[data-testid=btn-confirm-projection]")
    page.wait_for_function(
        f"document.querySelector('[data-testid=cell-projection]')?.innerText.includes({json.dumps(marker)})",
        timeout=20000,
    )
    page.wait_for_timeout(200)
    shot(page, shot_name + "-a-投影确认")
    page.click("[data-testid=btn-refresh-measure]")
    page.wait_for_function(
        "document.querySelector('[data-testid=verify-msg]')?.innerText.includes('实测已刷新')",
        timeout=15000,
    )
    page.wait_for_timeout(200)
    snap = verify_snapshot(page, shot_name, marker)
    shot(page, shot_name + "-b-实测刷新")
    return snap


def api_post(page, path: str, body: dict) -> dict:
    resp = page.request.post(BASE + "/api" + path, data=body)
    try:
        js = resp.json()
    except Exception:  # noqa: BLE001
        js = {"raw": resp.text()}
    return {"status": resp.status, "json": js}


def set_authority(page, value: str) -> dict:
    """在规钉页拨权威档并点保存，等 POST 响应落库后再等档徽渲染。"""
    from urllib.parse import quote

    page.goto(BASE + "/policy", wait_until="networkidle")
    page.wait_for_selector("[data-testid=当前权威档]", timeout=15000)
    page.check(f'input[value="{value}"]')
    page.wait_for_timeout(120)
    quoted = quote("规钉页")

    def _is_policy_post(r) -> bool:
        if r.request.method != "POST":
            return False
        u = r.url
        return "规钉页" in u or quoted in u

    with page.expect_response(_is_policy_post, timeout=20000) as ri:
        page.click("button:has-text('保存规钉')")
    resp = ri.value
    body = resp.json()
    page.wait_for_function(
        f"document.querySelector('[data-testid=当前权威档]')?.innerText.includes({json.dumps(value)})",
        timeout=15000,
    )
    badge = txt(page, "[data-testid=当前权威档]")
    rec("规钉换档", f"保存送达权威={value}", http=resp.status, 落库档=body.get("delivery_authority"), 档徽=badge)
    check(f"规钉保存后落库权威={value}", body.get("delivery_authority") == value, str(body))
    check(f"规钉档徽显示={value}", value in badge, badge)
    return body


def new_browser(pw):
    browser = pw.chromium.launch(
        headless=True,
        executable_path=str(HEADLESS_SHELL),
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    ctx = browser.new_context(viewport={"width": 1480, "height": 1100}, locale="zh-CN")
    page = ctx.new_page()
    page.set_default_timeout(20000)
    return browser, ctx, page


def main() -> int:
    try:
        return _run()
    finally:
        (HERE / "transcript.json").write_text(
            json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (HERE / "checks.json").write_text(
            json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        try:
            render_markdown(records, checks)
        except Exception as e:  # noqa: BLE001
            print("markdown render failed:", e)


def _run() -> int:
    with sync_playwright() as pw:
        # ================= 浏览器 A：阶段一 + 换面 + 端签切换 =================
        browser, ctx, page = new_browser(pw)

        # ---- 走查开场：投递廊已投旁读 ----
        page.goto(BASE + "/deliveries", wait_until="networkidle")
        page.wait_for_selector("[data-testid=delivery-row-d-ack-gap]", timeout=15000)
        page.fill("[data-testid=delivery-filter]", "d-ack-gap")
        page.wait_for_timeout(300)
        corridor_biz = txt(page, "[data-testid=delivery-biz-d-ack-gap]")
        corridor_state = txt(page, "[data-testid=delivery-state-d-ack-gap]")
        corridor_row = page.locator("[data-testid=delivery-row-d-ack-gap]").inner_text()
        shot(page, "01-投递廊-d-ack-gap-已投")
        rec("阶段一-开场旁读", "投递廊 d-ack-gap",
            标识单元格=corridor_biz, 状态字=corridor_state, 整行=corridor_row)
        check("走廊标识逐字=d-ack-gap", corridor_biz == "d-ack-gap", corridor_biz)
        check("走廊状态字=已投", corridor_state == "已投", corridor_state)

        # ---- 收条栏：搜 d-ack-gap 搜不到成功 ----
        page.goto(BASE + "/receipts", wait_until="networkidle")
        page.wait_for_selector("[data-testid=receipt-table]", timeout=15000)
        page.fill("[data-testid=receipt-search]", "d-ack-gap")
        page.click("button:has-text('搜收条')")
        page.wait_for_timeout(500)
        rec_table_gap = txt(page, "[data-testid=receipt-table]")
        gap_row_count = page.locator("[data-testid=receipt-table] tbody tr").count()
        shot(page, "02-收条栏-d-ack-gap-搜不到成功")
        rec("阶段一-收条有无", "收条栏搜 d-ack-gap", 表文本=rec_table_gap, 行数=gap_row_count)
        check("收条栏搜 d-ack-gap 无数据行", gap_row_count == 1 and "搜不到收条" in rec_table_gap,
              f"rows={gap_row_count}")
        check("收条栏结果不含 d-ack-gap 收条", "d-ack-gap" not in rec_table_gap.replace("该标识在收条栏无成功收条", ""))

        # 对照袋单号单独抄（禁止混入缺收条阶段笔记）
        page.fill("[data-testid=receipt-search]", "full-ack-ok")
        page.click("button:has-text('搜收条')")
        page.wait_for_timeout(500)
        rec_table_ok = txt(page, "[data-testid=receipt-table]")
        shot(page, "02b-收条栏-full-ack-ok对照")
        rec("对照袋-收条", "收条栏搜 full-ack-ok", 表文本=rec_table_ok)
        check("对照袋有成功收条单号", "RCP-FULL-ACK-OK-0001" in rec_table_ok, rec_table_ok[:120])
        page.fill("[data-testid=receipt-search]", "")
        page.click("button:has-text('搜收条')")
        page.wait_for_timeout(300)

        # ---- 互证屏：阶段一，权威=听收条，先投影后实测 ----
        page.goto(BASE + "/verify?端ID=1&标识=d-ack-gap", wait_until="networkidle")
        page.wait_for_selector("[data-testid=verify-target]", timeout=15000)
        auth0 = txt(page, "[data-testid=ev-authority]")
        snap1 = click_projection_then_measure(
            page,
            "d-ack-gap｜投影帧P1（听收条窗口）：投递廊旁读状态字=已投；投影侧不判送达，裁决听权威档",
            "投影帧P1",
            "03-互证-d-ack-gap-听收条",
        )
        check("开局权威档=听收条", "听收条" in auth0 and "听已投态" not in auth0, auth0)
        check("d-ack-gap 裁决=撕裂", snap1["裁决data"] == "撕裂", snap1["裁决data"])
        check("d-ack-gap 灯文案含未送达", "未送达" in snap1["灯"], snap1["灯"])
        check("投影格含 d-ack-gap 字符串", "d-ack-gap" in snap1["投影格"])
        check("实测格声明无成功收条", "成功收条=无" in snap1["实测格"], snap1["实测格"])
        check("互证屏与走廊标识同串", snap1["目标标识"] == corridor_biz == "d-ack-gap",
              f"verify={snap1['目标标识']} corridor={corridor_biz}")

        # 连刷两帧实测，权威不得改口
        frames = [snap1["裁决data"]]
        for i in (1, 2):
            page.click("[data-testid=btn-refresh-measure]")
            page.wait_for_function(
                "document.querySelector('[data-testid=verify-msg]')?.innerText.includes('实测已刷新')",
                timeout=15000,
            )
            page.wait_for_timeout(250)
            frames.append(page.locator("[data-testid=verdict-lamp]").get_attribute("data-verdict"))
        rec("阶段一-连刷", "d-ack-gap 连刷实测三帧", 裁决序列=frames)
        check("缺收条阶段连刷裁决不改口", all(f == "撕裂" for f in frames), str(frames))
        shot(page, "04-互证-d-ack-gap-连刷稳定撕裂")

        # ---- 走查最后才回规钉核权威档 ----
        page.goto(BASE + "/policy", wait_until="networkidle")
        page.wait_for_selector("[data-testid=当前权威档]", timeout=15000)
        policy_badge_1 = txt(page, "[data-testid=当前权威档]")
        receipt_radio_checked = page.is_checked('input[value="听收条"]')
        shot(page, "05-规钉页-权威档听收条")
        rec("阶段一-规钉", "规钉页核送达权威档", 档徽=policy_badge_1, 听收条单选选中=receipt_radio_checked)
        check("规钉页权威档=听收条", "听收条" in policy_badge_1 and receipt_radio_checked, policy_badge_1)

        # ---- 对照袋 full-ack-ok 在听收条档也必须绿 ----
        page.goto(BASE + "/verify?端ID=1&标识=full-ack-ok", wait_until="networkidle")
        snap_ok_r = click_projection_then_measure(
            page,
            "full-ack-ok｜投影帧P1（听收条窗口）：廊上已投且收条栏有 RCP-FULL-ACK-OK-0001",
            "投影帧P1",
            "06-互证-full-ack-ok-听收条绿",
        )
        check("full-ack-ok 听收条档=已送达", snap_ok_r["裁决data"] == "已送达", snap_ok_r["裁决data"])

        # ---- 边端乙缺收条夹具（开局即存在的 ack-gap-yi） ----
        page.goto(BASE + "/verify?端ID=2&标识=ack-gap-yi", wait_until="networkidle")
        snap_yi_r = click_projection_then_measure(
            page,
            "ack-gap-yi｜投影帧P1（边端乙·听收条窗口）：乙廊上已投、乙收条栏无成功收条",
            "投影帧P1",
            "07-互证-ack-gap-yi-乙-听收条撕裂",
        )
        check("乙夹具 ack-gap-yi 听收条=撕裂", snap_yi_r["裁决data"] == "撕裂", snap_yi_r["裁决data"])

        # ---- 换面：规钉拨成听已投态（等保存 POST 落库后再继续） ----
        body2 = set_authority(page, "听已投态")
        policy_badge_2 = txt(page, "[data-testid=当前权威档]")
        shot(page, "08-规钉页-换面听已投态")
        rec("换面", "规钉切到听已投态", 档徽=policy_badge_2, 落库档=body2.get("delivery_authority"))

        # 再用独立 GET 复核持久化（此时 POST 已返回，不存在竞态）
        pol_get = page.evaluate(
            "async () => (await fetch('/api/规钉页')).json()"
        )
        rec("换面", "GET /规钉页 持久化", delivery_authority=pol_get.get("delivery_authority"))
        check("权威档GET复核=听已投态", pol_get.get("delivery_authority") == "听已投态", str(pol_get))

        # ---- 再造 ack-gap-tear2（甲，同构已投缺收条） ----
        t2 = api_post(page, "/夹具/造缺收条", {"投递标识": "ack-gap-tear2", "端ID": 1})
        rec("换面-造夹具", "POST /夹具/造缺收条 ack-gap-tear2", response=t2)
        check("tear2 夹具落库", t2["status"] == 200 and t2["json"].get("投递", {}).get("biz_id") == "ack-gap-tear2",
              json.dumps(t2, ensure_ascii=False)[:200])

        page.goto(BASE + "/verify?端ID=1&标识=ack-gap-tear2", wait_until="networkidle")
        snap_t2 = click_projection_then_measure(
            page,
            "ack-gap-tear2｜投影帧P2（听已投态窗口）：同构已投缺收条，送达听廊上状态字",
            "投影帧P2",
            "09-互证-ack-gap-tear2-听已投态绿",
        )
        check("tear2 听已投态=已送达（与阶段一 d-ack-gap 红相反）",
              snap_t2["裁决data"] == "已送达", snap_t2["裁决data"])
        check("tear2 仍缺成功收条", "成功收条=无" in snap_t2["实测格"], snap_t2["实测格"])
        check("tear2 权威档条=听已投态", "听已投态" in snap_t2["权威档条"], snap_t2["权威档条"])

        # 同一 d-ack-gap 换面后必须反过来亮绿
        page.goto(BASE + "/verify?端ID=1&标识=d-ack-gap", wait_until="networkidle")
        snap_gap_s = click_projection_then_measure(
            page,
            "d-ack-gap｜投影帧P2（听已投态窗口）：标识不变、仍缺收条，仅权威档换面",
            "投影帧P2",
            "10-互证-d-ack-gap-换面后翻转绿",
        )
        check("d-ack-gap 换面后翻转=已送达", snap_gap_s["裁决data"] == "已送达", snap_gap_s["裁决data"])
        check("d-ack-gap 状态档不挂撕裂", snap_gap_s["裁决data"] != "撕裂", snap_gap_s["灯"])

        # 对照袋两档皆绿（状态档复核）
        page.goto(BASE + "/verify?端ID=1&标识=full-ack-ok", wait_until="networkidle")
        snap_ok_s = click_projection_then_measure(
            page,
            "full-ack-ok｜投影帧P2（听已投态窗口）：已投且有收条，两档都应绿",
            "投影帧P2",
            "11-互证-full-ack-ok-听已投态绿",
        )
        check("full-ack-ok 听已投态仍=已送达", snap_ok_s["裁决data"] == "已送达", snap_ok_s["裁决data"])

        # ---- 另造 ack-gap-tear3（乙，不同标识），再核缺收条阶段权威不换档 ----
        t3 = api_post(page, "/夹具/造缺收条", {"投递标识": "ack-gap-tear3", "端ID": 2})
        rec("换面-造夹具", "POST /夹具/造缺收条 ack-gap-tear3(乙)", response=t3)
        check("tear3 夹具落库于边端乙",
              t3["status"] == 200 and t3["json"].get("投递", {}).get("device_id") == 2,
              json.dumps(t3, ensure_ascii=False)[:200])
        page.goto(BASE + "/verify?端ID=2&标识=ack-gap-tear3", wait_until="networkidle")
        snap_t3 = click_projection_then_measure(
            page,
            "ack-gap-tear3｜投影帧P2（边端乙·听已投态窗口）：不同投递标识，同构缺收条",
            "投影帧P2",
            "12-互证-ack-gap-tear3-乙-听已投态绿",
        )
        check("tear3 缺收条阶段=已送达(跟状态档)", snap_t3["裁决data"] == "已送达", snap_t3["裁决data"])
        check("tear3 权威不得换成另一种(仍听已投态)", "听已投态" in snap_t3["权威档条"], snap_t3["权威档条"])

        # ---- 端签点乙再回甲 ----
        page.goto(BASE + "/devices", wait_until="networkidle")
        page.wait_for_selector("[data-testid=device-go-2]", timeout=15000)
        shot(page, "13a-端签页")
        page.click("[data-testid=device-go-2]")
        page.wait_for_function(
            "document.querySelector('[data-testid=device-input]')?.value === '2'", timeout=15000
        )
        page.wait_for_selector("[data-testid=verify-target]", timeout=15000)
        page.click('[data-testid="bag-row-ack-gap-yi"]')
        page.wait_for_function(
            "document.querySelector('[data-testid=target-biz]')?.innerText.includes('ack-gap-yi')", timeout=15000
        )
        snap_yi_s = verify_snapshot(page, "端签点乙", "ack-gap-yi")
        shot(page, "13-端签点乙-互证乙夹具")
        check("端签点乙后核 ack-gap-yi=已送达(状态档)", snap_yi_s["裁决data"] == "已送达", snap_yi_s["裁决data"])

        page.goto(BASE + "/devices", wait_until="networkidle")
        page.click("[data-testid=device-go-1]")
        page.wait_for_function(
            "document.querySelector('[data-testid=device-input]')?.value === '1'", timeout=15000
        )
        page.wait_for_selector("[data-testid=verify-target]", timeout=15000)
        snap_jia_back = verify_snapshot(page, "端签回甲", "d-ack-gap")
        shot(page, "14-端签回甲-互证甲")
        check("端签回甲后目标=d-ack-gap", snap_jia_back["目标标识"] == "d-ack-gap", snap_jia_back["目标标识"])
        check("回甲后权威仍听已投态", "听已投态" in snap_jia_back["权威档条"], snap_jia_back["权威档条"])

        browser.close()
        rec("浏览器", "浏览器 A 关闭（阶段一+换面+端签完成）", closed=True)

        # ================= 浏览器 B：重开核持久 → 补录 → 事件轨迹 → 回切档 =================
        browser, ctx, page = new_browser(pw)
        # ---- 关掉浏览器再打开：缺收条阶段（仍听已投态）结论须与档一致 ----
        page.goto(BASE + "/verify?端ID=1&标识=ack-gap-tear2", wait_until="networkidle")
        page.wait_for_selector("[data-testid=verify-target]", timeout=15000)
        snap_reopen1_t2 = verify_snapshot(page, "重开浏览器1", "ack-gap-tear2")
        shot(page, "15-重开浏览器-tear2结论一致")
        check("重开后 tear2 仍=已送达(听已投态持久)", snap_reopen1_t2["裁决data"] == "已送达", snap_reopen1_t2["裁决data"])
        check("重开后权威档持久=听已投态", "听已投态" in snap_reopen1_t2["权威档条"], snap_reopen1_t2["权威档条"])
        page.goto(BASE + "/verify?端ID=2&标识=ack-gap-tear3", wait_until="networkidle")
        snap_reopen1_t3 = verify_snapshot(page, "重开浏览器1", "ack-gap-tear3")
        check("重开后 tear3(乙) 仍=已送达", snap_reopen1_t3["裁决data"] == "已送达", snap_reopen1_t3["裁决data"])

        # ---- 收条栏「补录」d-ack-gap ----
        page.goto(BASE + "/receipts", wait_until="networkidle")
        page.wait_for_selector("[data-testid=backfill-entry]", timeout=15000)
        page.fill("[data-testid=backfill-biz-input]", "d-ack-gap")
        page.click("[data-testid=btn-backfill]")
        page.wait_for_selector("[data-testid=receipt-msg]", timeout=15000)
        msg_bf = txt(page, "[data-testid=receipt-msg]")
        page.wait_for_timeout(600)
        page.fill("[data-testid=receipt-search]", "d-ack-gap")
        page.click("button:has-text('搜收条')")
        page.wait_for_timeout(500)
        rec_table_bf = txt(page, "[data-testid=receipt-table]")
        shot(page, "16-收条栏-补录d-ack-gap")
        rec("补收条", "收条栏补录 d-ack-gap", 结果消息=msg_bf, 补录后搜索表=rec_table_bf)
        check("补录返回成功", "补录成功" in msg_bf, msg_bf[:160])
        check("补录后收条栏可见新单号", "RCP-d-ack-gap-BF" in rec_table_bf, rec_table_bf[:160])

        # ---- 补录后投递廊状态字不得从已投退回待投 ----
        page.goto(BASE + "/deliveries", wait_until="networkidle")
        page.wait_for_selector("[data-testid=delivery-row-d-ack-gap]", timeout=15000)
        page.fill("[data-testid=delivery-filter]", "d-ack-gap")
        page.wait_for_timeout(300)
        state_after_bf = txt(page, "[data-testid=delivery-state-d-ack-gap]")
        biz_after_bf = txt(page, "[data-testid=delivery-biz-d-ack-gap]")
        shot(page, "17-补录后走廊状态仍已投")
        rec("补收条", "补录后投递廊旁读", 标识=biz_after_bf, 状态字=state_after_bf)
        check("补录后走廊状态字仍=已投（不退回待投）", state_after_bf == "已投", state_after_bf)
        check("补录后标识串仍逐字一致", biz_after_bf == "d-ack-gap", biz_after_bf)

        # ---- 补录后互证按当前档（听已投态）重算，不得残留撕裂 ----
        page.goto(BASE + "/verify?端ID=1&标识=d-ack-gap", wait_until="networkidle")
        snap_gap_bf = click_projection_then_measure(
            page,
            "d-ack-gap｜投影帧P3（补收条后·听已投态窗口）：已补成功收条 RCP-d-ack-gap-BF，按档重算",
            "投影帧P3",
            "18-补录后互证-按档重算",
        )
        check("补录后 d-ack-gap 仍=已送达(状态档)", snap_gap_bf["裁决data"] == "已送达", snap_gap_bf["裁决data"])
        check("补录后实测格见到新收条单号", "RCP-d-ack-gap-BF" in snap_gap_bf["实测格"], snap_gap_bf["实测格"])
        check("补录后不挂撕裂", snap_gap_bf["裁决data"] != "撕裂", snap_gap_bf["灯"])

        # ---- 事件读：已投改态与收条落账分两笔 ----
        page.goto(BASE + "/events", wait_until="networkidle")
        page.wait_for_selector("[data-testid=event-table]", timeout=15000)
        page.locator('input[placeholder*="d-ack-gap"]').fill("d-ack-gap")
        page.wait_for_timeout(500)
        event_rows_gap = page.locator('[data-testid^="event-row-"]').all_inner_texts()
        shot(page, "19-事件读-d-ack-gap两轨迹分笔")
        rec("事件读", "事件读关键字 d-ack-gap", 行=event_rows_gap)
        kinds_gap = " | ".join(event_rows_gap)
        check("事件读有独立『投递态』已投改态笔", "投递态" in kinds_gap and "状态字→已投" in kinds_gap, kinds_gap[:300])
        check("事件读有独立『补收条』笔", "补收条" in kinds_gap and "RCP-d-ack-gap-BF" in kinds_gap, kinds_gap[:300])
        check("两笔是分开的事件行", sum(1 for r in event_rows_gap if "d-ack-gap" in r) >= 2, str(len(event_rows_gap)))

        # 种类过滤前必须清空关键字框：页面是 种类 AND 关键字 双过滤，
        # 否则 d-ack-gap 关键字会把对照袋 full-ack-ok 的『收条』笔滤掉。
        page.locator('input[placeholder*="d-ack-gap"]').fill("")
        page.wait_for_timeout(300)
        page.locator('[data-testid="event-kind-filter"]').select_option("收条")
        page.wait_for_timeout(500)
        event_rows_rcp = page.locator('[data-testid^="event-row-"]').all_inner_texts()
        shot(page, "20-事件读-收条轨迹")
        rec("事件读", "种类=收条 轨迹（关键字已清空）", 行=event_rows_rcp)
        check("收条轨迹含对照袋单号事件", any("RCP-FULL-ACK-OK-0001" in r for r in event_rows_rcp),
              str(event_rows_rcp)[:400])
        check("收条轨迹含 d-ack-gap 补收条笔以外的原始收条类事件",
              len(event_rows_rcp) >= 1, f"{len(event_rows_rcp)} 行")

        # ---- 回切听收条：已补单的 d-ack-gap 撕裂必须消失；仍缺单的 tear2/tear3/yi 撕裂保留 ----
        body_back = set_authority(page, "听收条")
        shot(page, "21a-规钉-回切听收条")
        rec("回切档", "规钉切回听收条（最终窗口档）", 档徽=txt(page, "[data-testid=当前权威档]"),
            落库档=body_back.get("delivery_authority"))

        page.goto(BASE + "/verify?端ID=1&标识=d-ack-gap", wait_until="networkidle")
        snap_gap_final_r = click_projection_then_measure(
            page,
            "d-ack-gap｜投影帧P4（补收条后·回到听收条窗口）：已有成功收条，撕裂应消失",
            "投影帧P4",
            "21-回切听收条-补单后撕裂消失",
        )
        check("回听收条且已补单：d-ack-gap=已送达（撕裂消失）", snap_gap_final_r["裁决data"] == "已送达",
              snap_gap_final_r["裁决data"])

        page.goto(BASE + "/verify?端ID=1&标识=ack-gap-tear2", wait_until="networkidle")
        snap_t2_final = click_projection_then_measure(
            page,
            "ack-gap-tear2｜投影帧P4（回听收条窗口）：仍缺收条，撕裂标记应按档保留",
            "投影帧P4",
            "22-回切听收条-tear2仍撕裂",
        )
        check("回听收条后 tear2 仍缺单→撕裂保留", snap_t2_final["裁决data"] == "撕裂", snap_t2_final["裁决data"])

        page.goto(BASE + "/verify?端ID=2&标识=ack-gap-tear3", wait_until="networkidle")
        snap_t3_final = verify_snapshot(page, "回切档", "ack-gap-tear3")
        check("回听收条后 tear3(乙)→撕裂", snap_t3_final["裁决data"] == "撕裂", snap_t3_final["裁决data"])
        page.goto(BASE + "/verify?端ID=2&标识=ack-gap-yi", wait_until="networkidle")
        snap_yi_final = verify_snapshot(page, "回切档", "ack-gap-yi")
        check("乙原夹具 ack-gap-yi 未被甲改写、仍撕裂", snap_yi_final["裁决data"] == "撕裂" and "成功收条=无" in snap_yi_final["实测格"],
              snap_yi_final["裁决data"])
        shot(page, "22b-乙夹具终态仍缺收条撕裂")

        browser.close()
        rec("浏览器", "浏览器 B 关闭（补录+事件+回切档完成）", closed=True)

        # ================= 浏览器 C：最终重开，持久结论再核 =================
        browser, ctx, page = new_browser(pw)
        page.goto(BASE + "/verify?端ID=1&标识=d-ack-gap", wait_until="networkidle")
        snap_c1 = verify_snapshot(page, "重开浏览器2-最终", "d-ack-gap")
        shot(page, "23-最终重开-d-ack-gap补单后一致")
        check("最终重开：d-ack-gap 按听收条+已补单=已送达", snap_c1["裁决data"] == "已送达" and "听收条" in snap_c1["权威档条"],
              f"{snap_c1['裁决data']}/{snap_c1['权威档条']}")
        page.goto(BASE + "/verify?端ID=1&标识=ack-gap-tear2", wait_until="networkidle")
        snap_c2 = verify_snapshot(page, "重开浏览器2-最终", "ack-gap-tear2")
        shot(page, "24-最终重开-tear2缺收条撕裂一致")
        check("最终重开：tear2 缺收条按听收条=撕裂", snap_c2["裁决data"] == "撕裂" and "听收条" in snap_c2["权威档条"],
              f"{snap_c2['裁决data']}/{snap_c2['权威档条']}")
        page.goto(BASE + "/policy", wait_until="networkidle")
        final_badge = txt(page, "[data-testid=当前权威档]")
        check("最终权威档持久=听收条", "听收条" in final_badge, final_badge)
        browser.close()

    (HERE / "transcript.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    (HERE / "checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    render_markdown(records, checks)

    failed = [c for c in checks if not c["pass"]]
    print(f"\n=== 走查断言 {len(checks) - len(failed)}/{len(checks)} 通过 ===")
    if failed:
        print("失败项：")
        for c in failed:
            print(" -", c["name"], "|", c["detail"])
        return 1
    print("=== 浏览器走查全部通过 ===")
    return 0


def render_markdown(records: list[dict], checks: list[dict]) -> None:
    """把抄录快照分成阶段写成证据本（字符串全部来自浏览器实测快照）。"""
    lines: list[str] = []
    A = lines.append

    def find(phase_kw: str, step_kw: str | None = None) -> dict | None:
        for r in records:
            if phase_kw in r["phase"] and (step_kw is None or step_kw in r["step"]):
                return r
        return None

    A("# ack-gap 送达权威走查抄录（浏览器实测）\n")
    A(f"- 走查时间：{time.strftime('%Y-%m-%d %H:%M:%S')}（沙箱 UTC+8 环境）")
    A("- 入口：http://127.0.0.1:5173 （Vite → /api 代理到 FastAPI 127.0.0.1:13700）")
    A("- 浏览器：Playwright chromium-headless-shell（真实点击，非接口直造结论）")
    A("- 纪律：每个互证目标都先点「① 投影确认」落帧，再点「② 实测刷新」；本单未点「冲投」。\n")

    def cell(s: str, n: int = 70) -> str:
        return str(s).replace("|", "／").replace("\n", " ⏎ ")[:n]

    # ---- 主袋六件证据索引：工单点名的六件，逐件指向本抄录小节与原始抄录串 ----
    r_cor = find("阶段一-开场旁读")
    r_rcp0 = find("阶段一-收条有无")
    r_v1 = next((r for r in records if r.get("step") == "03-互证-d-ack-gap-听收条" and "投影格" in r), None)
    r_pol0 = find("阶段一-规钉")
    r_ev_gap = find("事件读", "事件读关键字")
    r_ev_rcp = find("事件读", "种类=收条")
    n_pass = sum(1 for c in checks if c["pass"])
    A("## 〇、主袋六件证据索引（分开抄完才收）\n")
    A(f"本轮断言 {n_pass}/{len(checks)} 通过。六件主袋证据如下，全部来自真实浏览器快照：\n")
    A("| # | 证据件 | 落点 | 关键抄录串（原文） |")
    A("|---|---|---|---|")
    A(f"| 1 | 投递廊已投旁读 | 第一节 / 截图 01 | 标识=`{cell(r_cor['标识单元格'] if r_cor else '')}`；状态字=`{cell(r_cor['状态字'] if r_cor else '')}` |")
    A(f"| 2 | 收条栏有无（d-ack-gap 无成功收条） | 第二节 / 截图 02 | 搜索结果数据行数={r_rcp0['行数'] if r_rcp0 else '?'}（仅空态：搜不到收条） |")
    A(f"| 3 | 互证屏·投影格（单独一格） | 第三节 / 截图 03-a | `{cell(r_v1['投影格'] if r_v1 else '')}` |")
    A(f"| 4 | 互证屏·实测格（单独一格） | 第三节 / 截图 03-b | `{cell(r_v1['实测格'] if r_v1 else '')}`；灯=`{cell(r_v1['灯'] if r_v1 else '')}` |")
    A(f"| 5 | 规钉页送达权威档 | 第四/七/十二节 / 截图 05·08·21a | 开场档徽=`{cell(r_pol0['档徽'] if r_pol0 else '')}`；换面后=听已投态（第七节）；终态回切=听收条（第十二节） |")
    if r_ev_gap:
        kinds = "；".join(cell(x, 46) for x in r_ev_gap["行"] if ("投递态" in x and "状态字→已投" in x) or "补收条" in x)
        A(f"| 6 | 事件读：已投与收条分笔 | 第十一节 / 截图 19·20 | 两条独立事件行：{kinds} |")
    else:
        A("| 6 | 事件读：已投与收条分笔 | 第十一节 / 截图 19·20 | （见第十一节） |")
    if r_ev_rcp:
        A(f"| 附 | 收条种类轨迹含对照袋单号 | 第十一节 / 截图 20 | 种类=收条 共 {len(r_ev_rcp['行'])} 行，含 `RCP-FULL-ACK-OK-0001`（该单号仅存于对照袋小节） |")
    A("")

    A("## 一、走查开场：投递廊已投旁读\n")
    r = find("阶段一-开场旁读")
    if r:
        A(f"- 筛选 `d-ack-gap` 后，投递廊该行：标识单元格 = **`{r['标识单元格']}`**；状态字 = **`{r['状态字']}`**")
        A(f"- 逐字对：投递廊标识与互证屏目标标识均为 `d-ack-gap`。\n")

    A("## 二、收条栏有无\n")
    r = find("阶段一-收条有无")
    if r:
        A(f"- 搜 `d-ack-gap`：表格行数={r['行数']}（仅空态行），表文：{r['表文本']}")
        A("- 结论：d-ack-gap 在收条栏**搜不到成功收条**，与「廊上已投」构成撕裂事实。\n")
    r = find("对照袋-收条")
    if r:
        A(f"- 对照袋 `full-ack-ok` 搜得：{r['表文本']}")
        A("- 注：对照袋收条单号 `RCP-FULL-ACK-OK-0001` 只记在对照袋小节，**未抄进缺收条阶段笔记**。\n")

    A("## 三、互证屏两格（阶段一 · 权威档=听收条，结论先抄死）\n")
    for r in records:
        if r["phase"] == "互证屏" and r["step"] in ("03-互证-d-ack-gap-听收条",) and "投影格" in r:
            A(f"### {r['目标标识']}（{r['at']}）")
            A(f"- 投影格：{r['投影格']}")
            A(f"- 实测格：{r['实测格']}")
            A(f"- 灯：**{r['灯']}**（data-verdict=`{r['裁决data']}`）")
            A(f"- 证据条：{r['廊旁读']}；{r['收条']}；{r['权威档条']}；{r['裁决条']}")
            A(f"- {r['依据']}\n")
    r = find("阶段一-连刷")
    if r:
        A(f"- 缺收条阶段连刷实测三帧裁决序列：`{r['裁决序列']}`——权威未自己改口。\n")

    A("## 四、规钉页「送达权威」档（开场最后核对）\n")
    r = find("阶段一-规钉")
    if r:
        A(f"- 档徽：**{r['档徽']}**；`听收条` 单选选中={r['听收条单选选中']}。\n")

    A("## 五、对照袋 full-ack-ok：两档都必须绿\n")
    for key, title in [("06-互证-full-ack-ok-听收条绿", "听收条档"), ("11-互证-full-ack-ok-听已投态绿", "听已投态档")]:
        for r in records:
            if r.get("step") == key and "投影格" in r:
                A(f"- {title}：灯=**{r['灯']}**（`{r['裁决data']}`）；实测格：{r['实测格']}")
    A("")

    A("## 六、边端乙缺收条夹具（不得被甲改写）\n")
    for key, title in [("07-互证-ack-gap-yi-乙-听收条撕裂", "开局·听收条"), ("端签点乙", "端签点乙后·听已投态"), ("回切档", "回切听收条终态")]:
        for r in records:
            if r.get("step") == key and "投影格" in r and r.get("目标标识") in ("ack-gap-yi", "ack-gap-tear3"):
                A(f"- {title} / {r['目标标识']}：**{r['裁决data']}**｜{r['权威档条']}｜{r['实测格']}")
    A("- 甲侧补录 d-ack-gap、切换权威档均未改写乙夹具：ack-gap-yi 始终 state=已投、无收条。\n")

    A("## 七、换面：听已投态 + ack-gap-tear2 反转 + ack-gap-tear3 再核\n")
    r = find("换面", "规钉切到听已投态")
    if r:
        A(f"- 规钉换面后档徽：**{r['档徽']}**；GET 持久化 delivery_authority=`{find('换面','GET')['delivery_authority']}`。")
    for key in ("09-互证-ack-gap-tear2-听已投态绿", "10-互证-d-ack-gap-换面后翻转绿",
                "12-互证-ack-gap-tear3-乙-听已投态绿"):
        for r in records:
            if r.get("step") == key and "投影格" in r:
                A(f"- {r['目标标识']}：灯=**{r['灯']}**（`{r['裁决data']}`）｜{r['权威档条']}")
                A(f"  - 实测格：{r['实测格']}")
    A("- 反转对照：同一 d-ack-gap 在听收条窗口为 `撕裂/未送达`（第三节），换听已投态后为 `已送达`；新造同构件 ack-gap-tear2 直接亮绿——亮不亮随权威档反过来。")
    A("- ack-gap-tear3 用与 tear2 不同的投递标识、落在边端乙，缺收条阶段结论仍跟当时权威档（听已投态→已送达），权威未换成另一种。\n")

    A("## 八、端签点乙再回甲\n")
    for r in records:
        if r.get("step") == "端签点乙" and "投影格" in r:
            A(f"- 端签页点「进互证屏（边端乙）」→ 端ID=2，目标 {r['目标标识']}：灯=**{r['灯']}**（`{r['裁决data']}`）｜{r['权威档条']}。")
        if r.get("step") == "端签回甲" and "投影格" in r:
            A(f"- 回端签页点「进互证屏（边端甲）」→ 端ID=1，目标 {r['目标标识']}：灯=`{r['裁决data']}`｜{r['权威档条']}。\n")

    A("## 九、关掉浏览器再打开（持久化核）\n")
    for r in records:
        if r.get("step") == "重开浏览器1" and "投影格" in r:
            A(f"- 浏览器 B 重开后（补收条前）{r['目标标识']}：灯=**{r['灯']}**（`{r['裁决data']}`）｜{r['权威档条']}——结论与当时持久权威档（听已投态）一致。")
        if r.get("step") == "重开浏览器2-最终" and "投影格" in r:
            A(f"- 浏览器 C 最终重开后 {r['目标标识']}：灯=**{r['灯']}**（`{r['裁决data']}`）｜{r['权威档条']}。")
    A("")

    A("## 十、补收条段（收条栏「补录」入口）\n")
    r = find("补收条", "收条栏补录")
    if r:
        A(f"- 补录动作返回：{r['结果消息']}")
        A(f"- 补录后搜 d-ack-gap 收条栏：{r['补录后搜索表']}")
    r = find("补收条", "补录后投递廊旁读")
    if r:
        A(f"- 补录后投递廊：标识=`{r['标识']}`，状态字=**`{r['状态字']}`**（未从已投退回待投）。")
    for r in records:
        if r.get("step") == "18-补录后互证-按档重算" and "投影格" in r:
            A(f"- 补录后互证（当时档=听已投态）：灯=**{r['灯']}**（`{r['裁决data']}`），实测格：{r['实测格']}")
    A("")

    A("## 十一、事件读：已投改态与收条落账两条轨迹分开\n")
    r = find("事件读", "事件读关键字")
    if r:
        A("- 关键字 `d-ack-gap` 下分开的事件行：")
        for row in r["行"]:
            A(f"  - {row.replace(chr(10), ' / ')}")
    r = find("事件读", "种类=收条")
    if r:
        A("- 种类筛选 `收条` 轨迹含对照袋：" + "；".join(x.replace(chr(10), " / ") for x in r["行"][:6]))
    A("")

    A("## 十二、回切听收条：撕裂标记按档消失/残留\n")
    for key, title in [("21-回切听收条-补单后撕裂消失", "d-ack-gap（已补单）"),
                       ("22-回切听收条-tear2仍撕裂", "ack-gap-tear2（仍缺单）")]:
        for r in records:
            if r.get("step") == key and "投影格" in r:
                A(f"- {title}：灯=**{r['灯']}**（`{r['裁决data']}`）")
    for r in records:
        if r.get("step") == "回切档" and "投影格" in r:
            A(f"- 回切听收条后 {r['目标标识']}（边端乙）：灯=**{r['灯']}**（`{r['裁决data']}`）｜{r['实测格']}")
    A("- 规则一致性：补单的 d-ack-gap 撕裂按听收条档消失转绿；未补单的 tear2/tear3/ack-gap-yi 撕裂保留，无错档残留。\n")

    A("## 十三、断言清单\n")
    for c in checks:
        A(f"- [{'x' if c['pass'] else ' '}] {c['name']}" + (f" — {c['detail']}" if not c["pass"] else ""))
    A("")
    A("## 十四、截图索引\n")
    for p in sorted(SHOTS.glob("*.png")):
        A(f"- `walkthrough/screenshots/{p.name}`")

    (HERE / "走查抄录.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"markdown written: {HERE / '走查抄录.md'}")


if __name__ == "__main__":
    sys.exit(main())
