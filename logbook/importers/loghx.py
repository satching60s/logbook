from __future__ import annotations

from ..adif import ADIFRecord
from .base import ADIFImporter, NormalizedQSO


class LogHXImporter(ADIFImporter):
    key = "loghx"
    label = "LogHX"

    def score(self, raw: bytes) -> int:
        u = raw.upper()
        score = 0
        if b"LOGHX" in u or b"APP_LOGHX" in u:
            score += 100
        if b"<APP_LOGHX" in u:
            score += 50
        return score

    def normalize(self, record: ADIFRecord) -> NormalizedQSO | None:
        call = self._call(record)
        if not call:
            return None
        mode = record.get("MODE") or None
        submode = record.get("SUBMODE") or None
        if submode and (mode in {"DATA", "MFSK"} or mode is None):
            mode = submode
        return NormalizedQSO(
            call=call,
            qso_date=self._date(record),
            time_on=self._time(record),
            band=record.get("BAND") or None,
            freq_mhz=self._freq_mhz(record),
            mode=mode,
            rst_sent=record.get("RST_SENT") or None,
            rst_rcvd=record.get("RST_RCVD") or None,
            name=record.get("NAME") or None,
            qth=record.get("QTH") or None,
            comment=record.get("COMMENT") or None,
            extra=self._extra_all(record),
        )
