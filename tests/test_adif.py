from logbook.adif import export_adif, parse_adif
from logbook.importers import get_importer


def test_parse_adif_two_records():
    raw = b"Header\n<EOH>\n<CALL:6>JA1AAA<QSO_DATE:8>20260220<TIME_ON:4>1234<EOR>\n<CALL:6>JA1BBB<EOR>"
    recs = parse_adif(raw)
    assert len(recs) == 2
    assert recs[0].get("CALL") == "JA1AAA"
    assert recs[0].get("QSO_DATE") == "20260220"


def test_export_adif_has_eoh_and_eor():
    out = export_adif(
        [
            {
                "CALL": "JA1AAA",
                "QSO_DATE": "20260220",
                "TIME_ON": "123400",
                "BAND": "20M",
                "FREQ": "14.074",
                "MODE": "FT8",
            }
        ]
    )
    assert "<EOH>" in out
    assert "<EOR>" in out
    assert "<CALL:" in out


def test_importer_auto_detects_wsjtx():
    raw = b"WSJT-X\n<EOH>\n<CALL:6>JA1AAA<EOR>"
    imp = get_importer("auto", raw)
    assert imp.key == "wsjtx"


def test_importer_manual_selection():
    raw = b"something\n<EOH>\n<CALL:6>JA1AAA<EOR>"
    imp = get_importer("hamlog", raw)
    assert imp.key == "hamlog"
