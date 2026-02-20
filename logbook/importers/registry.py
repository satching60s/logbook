from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List

from .base import ADIFImporter
from .generic import GenericADIFImporter
from .hamlog import HamlogImporter
from .jtdx import JTDXImporter
from .loghx import LogHXImporter
from .wsjtx import WSJTXImporter


def list_importers() -> List[ADIFImporter]:
    """利用可能なImporter一覧。

    ここに追加することで、
    - 設定画面の「取り込み元」選択肢
    - 自動判定(Auto)の候補
    の両方が増えるイメージ。
    """

    return [
        GenericADIFImporter(),
        WSJTXImporter(),
        JTDXImporter(),
        HamlogImporter(),
        LogHXImporter(),
    ]


def get_importer(key: str, raw: bytes) -> ADIFImporter:
    """指定または自動判定でImporterを選ぶFactory。

    方針:
    - `key != auto` の場合は明示選択を優先
    - `auto` の場合は `score()` が最大のImporterを採用
    """

    importers = list_importers()

    if key and key != "auto":
        for imp in importers:
            if imp.key == key:
                return imp
        return GenericADIFImporter()

    # auto
    best = GenericADIFImporter()
    best_score = -1
    for imp in importers:
        s = imp.score(raw)
        if s > best_score:
            best_score = s
            best = imp
    return best
