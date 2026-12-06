# 遗讯脊 · 送达权威单（d-ack-gap）走查包

本目录是「送达权威」规钉单的**真实浏览器走查**与**服务层序列自检**。产品代码在
`/workspace/backend`（FastAPI）与 `/workspace/frontend`（React + Vite），本目录只放
验证脚本与抄录证据，不改产品行为。

## 本单验什么

`t-ack-gap`（`d-ack-gap`）在投递廊状态字为 **已投**，但收条栏没有成功收条
（撕裂由「冲投只改投递态、不落收条」的夹具形状造成；本单全程**未点冲投**）。
规钉页新增持久化规则 **送达权威**，两档互斥、整窗统一：

- **听收条**：无成功收条 → 互证不得写已送达，裁决 `撕裂 · 未送达`；补录成功收条后撕裂消失、转已送达。
- **听已投态**：廊上状态字=已投即 → 已送达，不因缺收条判未送达；换面后新造同构件
  `ack-gap-tear2`（甲，端1）立即亮绿，同一 `d-ack-gap` 结论反转。

对照袋 `full-ack-ok`（已投 + `RCP-FULL-ACK-OK-0001`）两档都必须绿；
边端乙 `ack-gap-yi` 与另造的 `ack-gap-tear3`（端2，不同标识）在甲的所有动作下不被改写。

走查严格按工单次序：投递廊旁读开场 → 收条栏有无 → 互证屏**先①投影确认后②实测刷新**
（投影格/实测格分两格抄）→ 规钉页最后核权威档 → 换档/造夹具/补录/事件分笔/关浏览器重开。

## 产物

| 文件 | 内容 |
|---|---|
| `browser_walkthrough.py` | Playwright 真实点击 choreography；断言 + 截图 + 抄录 |
| `走查抄录.md` | 由 `transcript.json`/`checks.json` 渲染的分节证据本（含主袋六件索引） |
| `transcript.json` | 每一步浏览器实测快照原文（两格、灯、证据条、事件行、API 响应） |
| `checks.json` | 全部断言及通过状态 |
| `screenshots/*.png` | 约 40 帧关键截图（`-a-投影确认` / `-b-实测刷新` 成对） |
| `backend_logic_check.py` | 临时库上的服务层全序列检查（不依赖浏览器/服务器） |
| `fetch_browser_libs.py` | 无 root 时从 Debian 镜像解包 Chromium 运行库与中文字体到 `/tmp/pwlibs` |
| `browser_smoke.py` | 浏览器+字体冒烟 |
| `run_walkthrough.sh` | 带 `LD_LIBRARY_PATH`/`FONTCONFIG_FILE` 的走查入口 |

## 复现步骤（本沙箱）

```bash
# 1) 后端依赖（已装在 /workspace/.venv）
/workspace/.venv/bin/pip install -r /workspace/backend/requirements.txt

# 2) 前端依赖（已 npm install；缓存可指向 /tmp）
cd /workspace/frontend && npm install --no-audit --no-fund --cache /tmp/npm-cache-node

# 3) 无 root 的 Chromium 运行库 + 中文字体（仅本机沙箱需要；标准镜像自带）
/workspace/.venv/bin/python /workspace/walkthrough/fetch_browser_libs.py
#    字体配置写到 /tmp/pwlibs/fonts-min.conf（脚本外手工生成，见 run_walkthrough.sh 注释）

# 4) 起后端（端口 13700，DB 默认 /workspace/data/willspine.db，首启自动播种本单夹具）
cd /workspace/backend && /workspace/.venv/bin/python -m uvicorn app.main:app \
  --host 127.0.0.1 --port 13700

# 5) 起前端（端口 5173，/api 代理到 13700）
cd /workspace/frontend && npm run dev

# 6) 服务层序列自检（独立临时库）
PYTHONPATH=/workspace/backend /workspace/.venv/bin/python \
  /workspace/walkthrough/backend_logic_check.py

# 7) 浏览器全走查（会重置？不会——它在当前 DB 上按序操作；要从 pristine 开场先按下面重置）
/workspace/walkthrough/run_walkthrough.sh
```

### 从 pristine 开场重跑（推荐，证据串时间戳连续）

```bash
# 停掉 uvicorn（或用任务管理器停后台任务），然后：
rm -f /workspace/data/willspine.db /workspace/data/willspine.db-wal /workspace/data/willspine.db-shm
# 重启 uvicorn（首启 seed_if_empty 会重建基础数据并幂等落三件初始夹具）
# 可选：清空 screenshots/ 后再跑 run_walkthrough.sh
```

走查脚本自身会通过产品接口 `/api/夹具/造缺收条` 造 tear2/tear3、通过收条栏
「补录」入口（`/api/收条栏/补录`）补 `RCP-d-ack-gap-BF`，并两次关闭/重开浏览器
核持久化；结束时权威档回到 **听收条**，`d-ack-gap` 已补单转绿，
tear2/tear3/ack-gap-yi 保持撕裂。

## 关键实现位置

- `backend/app/services/authority.py` — 权威裁决纯函数 `evaluate(delivery, receipts, authority)`
- `backend/app/services/fixtures.py` — 幂等夹具播种、`create_tear_fixture`、`backfill_receipt`
- `backend/app/services/will.py` — `get_verify` 按权威档组装两格与灯；`set_policy` 校验两档
- `backend/app/routers/api.py` — `GET/POST /规钉页`、`POST /收条栏/补录`、`POST /夹具/造缺收条`、`GET/POST /互证屏`
- `frontend/src/pages/Verify.jsx` — 投影/实测双格、灯、证据条、核验袋表、两次点击
- `frontend/src/pages/Policy.jsx` — 「送达权威」两张单选卡 + 持久化
- `frontend/src/pages/Receipts.jsx` — 搜索 + 「补录」入口
