from __future__ import annotations

from ..adif import ADIFRecord
from .base import ADIFImporter, NormalizedQSO


class GenericADIFImporter(ADIFImporter):
    key = "generic"
    label = "Generic ADIF"

    def normalize(self, record: ADIFRecord) -> NormalizedQSO | None:
        call = self._call(record)
        if not call:
            return None

        mode = (record.get("MODE") or None)
        submode = (record.get("SUBMODE") or None)
        # Many loggers put FT8/FT4 in SUBMODE while MODE is DATA/MFSK
        if submode and (mode in {"DATA", "MFSK", "DIGITAL"} or mode is None):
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
