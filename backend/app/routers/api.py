from __future__ import annotations
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.services import will as S
from app.services.fixtures import create_tear_fixture, backfill_receipt

router = APIRouter()


class OpenSessionIn(BaseModel):
    端ID: int = 1
    客户端号: str


class AttachIn(BaseModel):
    会话ID: int
    主题: str
    载荷: str
    QoS: int = 1
    保留: str = "否"


class OfflineIn(BaseModel):
    会话ID: int
    异常: bool = True


class FlushIn(BaseModel):
    投递ID: int


class VoidIn(BaseModel):
    投递ID: int
    原因: str = "作废"


class ReconnectIn(BaseModel):
    会话ID: int
    新客户端号: str | None = None


class PolicyIn(BaseModel):
    TTL秒: int | None = None
    自动投递: str | None = None
    重连作废: str | None = None
    冻结: str | None = None
    送达权威: str | None = None


class ReceiptBackfillIn(BaseModel):
    投递标识: str | None = None
    投递ID: int | None = None
    收条码: str | None = None


class TearFixtureIn(BaseModel):
    投递标识: str
    端ID: int = 1


class VerifyIn(BaseModel):
    端ID: int = 1
    种类: str = "会话册"
    投影: str
    投递标识: str | None = None


class HalfStartIn(BaseModel):
    会话ID: int
    种类: str = "投递"


class HalfFinishIn(BaseModel):
    半投ID: int
    成功: bool = True


@router.get("/总览")
def overview(端ID: int = 1):
    return S.overview(端ID)


@router.get("/端签页")
def devices():
    return {"列表": S.list_devices()}


@router.get("/会话簿")
def sessions(端ID: int | None = None):
    return {"列表": S.list_sessions(端ID)}


@router.post("/会话簿/开")
def open_session(body: OpenSessionIn):
    return S.open_session(body.端ID, body.客户端号)


@router.get("/遗言格")
def wills(端ID: int | None = None):
    return {"列表": S.list_wills(端ID)}


@router.post("/附着条")
def attach(body: AttachIn):
    return S.attach_will(body.会话ID, body.主题, body.载荷, body.QoS, body.保留)


@router.post("/离线槌")
def offline(body: OfflineIn):
    return S.mark_offline(body.会话ID, body.异常)


@router.get("/投递廊")
def deliveries(端ID: int | None = None):
    return {"列表": S.list_deliveries(端ID)}


@router.post("/投递廊/冲")
def flush(body: FlushIn):
    return S.flush_delivery(body.投递ID)


@router.post("/投递廊/废")
def void_d(body: VoidIn):
    return S.void_delivery(body.投递ID, body.原因)


@router.get("/收条栏")
def receipts(端ID: int | None = None, q: str | None = None):
    return {"列表": S.list_receipts(端ID, q)}


@router.post("/收条栏/补录")
def receipt_backfill(body: ReceiptBackfillIn):
    return backfill_receipt(
        biz_id=body.投递标识,
        delivery_id=body.投递ID,
        receipt_no=body.收条码,
    )


@router.post("/夹具/造缺收条")
def tear_fixture(body: TearFixtureIn):
    try:
        return create_tear_fixture(body.投递标识, body.端ID)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post("/重连口")
def reconnect(body: ReconnectIn):
    return S.reconnect(body.会话ID, body.新客户端号)


@router.get("/规钉页")
def policy_get():
    return S.get_policy()


@router.post("/规钉页")
def policy_set(body: PolicyIn):
    try:
        return S.set_policy(
            ttl_sec=body.TTL秒,
            auto_fire=body.自动投递,
            void_on_reconnect=body.重连作废,
            freeze=body.冻结,
            delivery_authority=body.送达权威,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.get("/半投途")
def half_list(端ID: int | None = None):
    return {"列表": S.list_inflight(端ID)}


@router.post("/半投途/起")
def half_start(body: HalfStartIn):
    return S.half_start(body.会话ID, body.种类)


@router.post("/半投途/收")
def half_finish(body: HalfFinishIn):
    return S.half_finish(body.半投ID, body.成功)


@router.get("/事件读")
def events(端ID: int | None = None):
    return {"列表": S.list_events(端ID)}


@router.get("/互证屏")
def verify_get(端ID: int = 1, 标识: str | None = None):
    return S.get_verify(端ID, 标识)


@router.post("/互证屏")
def verify_set(body: VerifyIn):
    return S.set_verify(body.端ID, body.种类, body.投影, body.投递标识)
