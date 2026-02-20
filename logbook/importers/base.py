from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Dict, Optional

from ..adif import ADIFRecord
from ..forms import parse_adif_date, parse_adif_time


@dataclass(frozen=True)
class NormalizedQSO:
    call: str
    qso_date: Any = None
    time_on: Any = None
    band: Optional[str] = None
    freq_mhz: Optional[float] = None
    mode: Optional[str] = None
    rst_sent: Optional[str] = None
    rst_rcvd: Optional[str] = None
    name: Optional[str] = None
    qth: Optional[str] = None
    comment: Optional[str] = None
    # 取りこぼし防止のため、ADIFタグ→値をまるごと保持する。
    # ここに入ったデータは `QSO.extra` に保存され、ADIFエクスポート時にも再出力できる。
    extra: Dict[str, str] | None = None


class ADIFImporter(ABC):
    key: str
    label: str
    preferred_encoding: str | None = None

    def score(self, raw: bytes) -> int:
        return 0

    @abstractmethod
    def normalize(self, record: ADIFRecord) -> NormalizedQSO | None:
        raise NotImplementedError

    def _call(self, record: ADIFRecord) -> str | None:
        call = (record.get("CALL") or "").strip().upper()
        return call or None

    def _date(self, record: ADIFRecord):
        return parse_adif_date(record.get("QSO_DATE") or record.get("QSO_DATE_OFF"))

    def _time(self, record: ADIFRecord):
        return parse_adif_time(record.get("TIME_ON") or record.get("TIME_OFF"))

    def _freq_mhz(self, record: ADIFRecord) -> float | None:
        v = record.get("FREQ") or record.get("FREQ_RX")
        if not v:
            return None
        try:
            return float(v)
        except ValueError:
            return None

    def _extra_all(self, record: ADIFRecord) -> Dict[str, str]:
        """ADIFレコードの全フィールドをextra用にコピー。

        “メジャーなところから全部取り込む” を満たすための安全弁。
        まずは全て保持して、UI/DB拡張で必要になったら参照できるようにする。
        """

        return dict(record.fields)
