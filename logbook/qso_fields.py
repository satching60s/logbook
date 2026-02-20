"""QSO項目カタログ。

目的:
- 「考えられるQSO項目」を列挙して、入力フォーム/設定画面/ADIF入出力で共通利用する
- ユーザーごとに表示/必須を切り替えられるよう、フィールドのキーを安定させる

注意:
- ADIFのタグは非常に多いので、ここでは “メジャーどころ” を中心にカタログ化する。
- それ以外の未知のタグも `QSO.extra` に保持できる（取りこぼし回避）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Literal


FieldType = Literal["text", "textarea", "date", "time", "float", "int"]
OperatingMode = Literal["general", "contest", "portable", "lotw", "custom"]


@dataclass(frozen=True)
class QSOField:
    """画面上の1項目の定義。"""

    key: str
    label_ja: str
    field_type: FieldType = "text"
    help_ja: str | None = None


@dataclass(frozen=True)
class ModePreset:
    """ユーザー運用モードごとの入力プリセット。"""

    key: OperatingMode
    label_ja: str
    help_ja: str
    visible_fields: List[str]
    required_fields: List[str]


# キーは基本的にADIFタグ互換（大文字）
# - フォーム表示と保存はこのキーで統一
# - DBの主要カラムはこのキーからマッピングして保持する
CATALOG: List[QSOField] = [
    # 最小必須
    QSOField("CALL", "相手局コールサイン", "text"),
    QSOField("QSO_DATE", "交信日(UTC)", "date"),
    QSOField("TIME_ON", "開始時刻(UTC)", "time"),
    QSOField("TIME_OFF", "終了時刻(UTC)", "time"),
    QSOField("QSO_DATE_OFF", "終了日(UTC)", "date"),
    QSOField("BAND", "バンド", "text"),
    QSOField("FREQ", "周波数(MHz)", "float"),
    QSOField("FREQ_RX", "受信周波数(MHz)", "float"),
    QSOField("MODE", "モード", "text"),
    QSOField("SUBMODE", "サブモード(FT8等)", "text"),
    QSOField("RST_SENT", "送信RST", "text"),
    QSOField("RST_RCVD", "受信RST", "text"),
    QSOField("NAME", "相手局Name", "text"),
    QSOField("QTH", "相手局QTH", "text"),
    QSOField("COMMENT", "コメント", "textarea"),
    QSOField("NOTES", "運用メモ", "textarea"),

    # 自局情報
    QSOField("STATION_CALLSIGN", "自局コールサイン", "text"),
    QSOField("OPERATOR", "オペレーター", "text"),
    QSOField("MY_GRIDSQUARE", "自局グリッド(Locator)", "text"),
    QSOField("MY_CITY", "自局市区町村", "text"),
    QSOField("MY_STATE", "自局州/県", "text"),
    QSOField("MY_COUNTRY", "自局国", "text"),
    QSOField("TX_PWR", "送信出力(W)", "float"),
    QSOField("MY_SIG", "自局アワード種別", "text"),
    QSOField("MY_SIG_INFO", "自局アワード情報", "text"),
    QSOField("MY_RIG", "自局リグ", "text"),
    QSOField("MY_ANTENNA", "自局アンテナ", "text"),

    # 相手局位置/属性
    QSOField("GRIDSQUARE", "相手局グリッド(Locator)", "text"),
    QSOField("COUNTRY", "相手局国", "text"),
    QSOField("DXCC", "DXCC", "int"),
    QSOField("CQZ", "CQゾーン", "int"),
    QSOField("ITUZ", "ITUゾーン", "int"),
    QSOField("CONT", "大陸", "text"),
    QSOField("PROP_MODE", "伝搬モード", "text"),
    QSOField("DISTANCE", "距離(km)", "float"),

    # QSL/電子QSL
    QSOField("QSL_SENT", "QSL送付", "text", "例: Y/N/R/Q"),
    QSOField("QSL_RCVD", "QSL受領", "text", "例: Y/N/R/Q"),
    QSOField("QSLSDATE", "QSL送付日", "date"),
    QSOField("QSLRDATE", "QSL受領日", "date"),
    QSOField("LOTW_QSL_SENT", "LoTW送信", "text"),
    QSOField("LOTW_QSL_RCVD", "LoTW受領", "text"),
    QSOField("LOTW_QSLSDATE", "LoTW送信日", "date"),
    QSOField("LOTW_QSLRDATE", "LoTW受領日", "date"),
    QSOField("EQSL_QSL_SENT", "eQSL送信", "text"),
    QSOField("EQSL_QSL_RCVD", "eQSL受領", "text"),
    QSOField("EQSL_QSLSDATE", "eQSL送信日", "date"),
    QSOField("EQSL_QSLRDATE", "eQSL受領日", "date"),

    # コンテスト系（代表）
    QSOField("CONTEST_ID", "コンテストID", "text"),
    QSOField("STX", "自局送信ナンバー", "text"),
    QSOField("SRX", "相手局受信ナンバー", "text"),
    QSOField("STX_STRING", "自局送信(文字列)", "text"),
    QSOField("SRX_STRING", "相手局受信(文字列)", "text"),
    QSOField("CLASS", "クラス", "text"),
    QSOField("ARRL_SECT", "ARRLセクション", "text"),
    QSOField("PRECEDENCE", "コンテストPrecedence", "text"),
    QSOField("CHECK", "コンテストCheck", "text"),

    # 衛星
    QSOField("SAT_NAME", "衛星名", "text"),
    QSOField("SAT_MODE", "衛星モード", "text"),

    # SOTA/POTA等（汎用アワード）
    QSOField("SIG", "シグナル/アワード種別", "text"),
    QSOField("SIG_INFO", "アワード情報", "text"),
    QSOField("SOTA_REF", "SOTA参照番号", "text"),
    QSOField("MY_SOTA_REF", "自局SOTA参照番号", "text"),
    QSOField("POTA_REF", "POTA参照番号", "text"),
    QSOField("MY_POTA_REF", "自局POTA参照番号", "text"),
    QSOField("IOTA", "IOTA番号", "text"),
    QSOField("MY_IOTA", "自局IOTA番号", "text"),
    QSOField("WWFF_REF", "WWFF参照番号", "text"),
    QSOField("MY_WWFF_REF", "自局WWFF参照番号", "text"),
]


MODE_PRESETS: Dict[OperatingMode, ModePreset] = {
    "general": ModePreset(
        key="general",
        label_ja="標準",
        help_ja="日常運用向けのバランス構成",
        visible_fields=[
            "CALL",
            "QSO_DATE",
            "TIME_ON",
            "BAND",
            "FREQ",
            "MODE",
            "RST_SENT",
            "RST_RCVD",
            "NAME",
            "QTH",
            "GRIDSQUARE",
            "COMMENT",
        ],
        required_fields=["CALL"],
    ),
    "contest": ModePreset(
        key="contest",
        label_ja="コンテスト中心",
        help_ja="交換ナンバーやContest情報を重視",
        visible_fields=[
            "CALL",
            "QSO_DATE",
            "TIME_ON",
            "BAND",
            "FREQ",
            "MODE",
            "SUBMODE",
            "RST_SENT",
            "RST_RCVD",
            "CONTEST_ID",
            "STX",
            "SRX",
            "STX_STRING",
            "SRX_STRING",
            "CLASS",
            "ARRL_SECT",
            "PRECEDENCE",
            "CHECK",
            "OPERATOR",
            "COMMENT",
        ],
        required_fields=["CALL", "QSO_DATE", "TIME_ON", "BAND", "MODE"],
    ),
    "portable": ModePreset(
        key="portable",
        label_ja="移動運用中心",
        help_ja="SOTA/POTAや自局位置情報を重視",
        visible_fields=[
            "CALL",
            "QSO_DATE",
            "TIME_ON",
            "BAND",
            "MODE",
            "RST_SENT",
            "RST_RCVD",
            "MY_GRIDSQUARE",
            "MY_CITY",
            "MY_STATE",
            "MY_COUNTRY",
            "GRIDSQUARE",
            "SIG",
            "SIG_INFO",
            "SOTA_REF",
            "MY_SOTA_REF",
            "POTA_REF",
            "MY_POTA_REF",
            "WWFF_REF",
            "MY_WWFF_REF",
            "TX_PWR",
            "MY_RIG",
            "MY_ANTENNA",
            "COMMENT",
        ],
        required_fields=["CALL", "QSO_DATE", "BAND", "MODE"],
    ),
    "lotw": ModePreset(
        key="lotw",
        label_ja="LoTW連携重視",
        help_ja="LoTW/eQSL/QSL状態管理を重視",
        visible_fields=[
            "CALL",
            "QSO_DATE",
            "TIME_ON",
            "BAND",
            "FREQ",
            "MODE",
            "RST_SENT",
            "RST_RCVD",
            "DXCC",
            "CQZ",
            "ITUZ",
            "GRIDSQUARE",
            "QSL_SENT",
            "QSL_RCVD",
            "QSLSDATE",
            "QSLRDATE",
            "LOTW_QSL_SENT",
            "LOTW_QSL_RCVD",
            "LOTW_QSLSDATE",
            "LOTW_QSLRDATE",
            "EQSL_QSL_SENT",
            "EQSL_QSL_RCVD",
            "EQSL_QSLSDATE",
            "EQSL_QSLRDATE",
            "STATION_CALLSIGN",
            "OPERATOR",
            "COMMENT",
        ],
        required_fields=["CALL", "QSO_DATE", "BAND", "MODE"],
    ),
    "custom": ModePreset(
        key="custom",
        label_ja="カスタム",
        help_ja="表示/必須を手動編集（現在のチェック状態を使用）",
        visible_fields=[],
        required_fields=[],
    ),
}


def catalog_by_key() -> Dict[str, QSOField]:
    """キー→定義の辞書。

    UI/保存/設定の全てでキーを軸にするため、辞書アクセスを多用する。
    """

    return {f.key: f for f in CATALOG}


def default_visible_fields() -> List[str]:
    """初期表示のおすすめセット。

    ユーザーが迷わない最小構成をデフォルトにする。
    """

    return list(MODE_PRESETS["general"].visible_fields)


def default_required_fields() -> List[str]:
    """初期必須項目。

    最低限、CALLは必須にする。
    """

    return list(MODE_PRESETS["general"].required_fields)


def normalize_operating_mode(value: str | None) -> OperatingMode:
    """運用モード文字列を安全に正規化する。"""

    v = (value or "").strip().lower()
    if v in MODE_PRESETS:
        return v  # type: ignore[return-value]
    return "general"


def get_mode_preset(mode: str | None) -> ModePreset:
    """モードに対応するプリセットを返す（不正値は標準）。"""

    m = normalize_operating_mode(mode)
    return MODE_PRESETS.get(m, MODE_PRESETS["general"])


def mode_choices() -> List[tuple[str, str]]:
    """設定画面のselect向け選択肢。"""

    return [(k, p.label_ja) for k, p in MODE_PRESETS.items()]
