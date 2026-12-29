from __future__ import annotations

import json
import os
import random
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

from generator import (
    SPONSOR_CATALOG,
    assign_initial_owner_goal,
    estimate_salary_from_rating,
    generate_draft_pool,
    generate_foreign_market,
    generate_player,
    generate_season_schedule,
    make_sponsor_from_preset,
)
from models import (
    Ballpark,
    BatterRatings,
    FIELD_POSITIONS,
    LeagueState,
    PITCH_TYPES,
    PitcherRatings,
    Player,
    SeasonBattingStats,
    SeasonPitchingStats,
    Team,
)


DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
REMOTE_BASE = "https://kotowaru6949-debug.github.io/-npb-stats-pawa/data/"

# Team presets matching current 12 NPB franchises (2005-2026)
NPB_TEAM_PRESETS: List[Dict[str, Any]] = [
    # Central League (DHなし)
    {
        "id": "NPB_G",
        "key": "巨人",
        "name": "読売ジャイアンツ",
        "short_name": "巨人",
        "city": "東京都",
        "league": "セントラル",
        "color": "#f97316",
        "tier": "名門",
        "funds": 460000,
        "fan_base": 1200000,
        "park_name": "東京ドーム",
        "park_factor": 1.07,
        "levels": {"capacity": 4, "concourse": 3, "vision": 3, "lab": 3, "medical": 3, "hometown": 4},
        "description": "球界屈指の資金力と人気を誇る伝統の名門球団。目標は常にリーグ優勝・日本一。",
    },
    {
        "id": "NPB_T",
        "key": "阪神",
        "name": "阪神タイガース",
        "short_name": "阪神",
        "city": "兵庫県",
        "league": "セントラル",
        "color": "#eab308",
        "tier": "名門",
        "funds": 420000,
        "fan_base": 1220000,
        "park_name": "阪神甲子園球場",
        "park_factor": 0.91,
        "levels": {"capacity": 4, "concourse": 3, "vision": 3, "lab": 3, "medical": 3, "hometown": 3},
        "description": "熱狂的なファンと広い甲子園を誇る関西の人気球団。強力投手陣と長打力が魅力。",
    },
    {
        "id": "NPB_DB",
        "key": "DeNA",
        "name": "横浜DeNAベイスターズ",
        "short_name": "DeNA",
        "city": "神奈川県",
        "league": "セントラル",
        "color": "#38bdf8",
        "tier": "中堅",
        "funds": 260000,
        "fan_base": 820000,
        "park_name": "横浜スタジアム",
        "park_factor": 1.09,
        "levels": {"capacity": 3, "concourse": 4, "vision": 4, "lab": 3, "medical": 2, "hometown": 3},
        "description": "ボールパーク改革で集客絶好調。打撃型のチームカラーでハマスタを沸かせる。",
    },
    {
        "id": "NPB_D",
        "key": "中日",
        "name": "中日ドラゴンズ",
        "short_name": "中日",
        "city": "愛知県",
        "league": "セントラル",
        "color": "#3b82f6",
        "tier": "中堅",
        "funds": 240000,
        "fan_base": 760000,
        "park_name": "バンテリンドーム ナゴヤ",
        "park_factor": 0.88,
        "levels": {"capacity": 3, "concourse": 2, "vision": 2, "lab": 2, "medical": 2, "hometown": 2},
        "description": "広いドームを武器とした守備・投手中心の堅実球団。得点力強化が鍵を握る。",
    },
    {
        "id": "NPB_C",
        "key": "広島",
        "name": "広島東洋カープ",
        "short_name": "広島",
        "city": "広島県",
        "league": "セントラル",
        "color": "#ef4444",
        "tier": "中堅",
        "funds": 200000,
        "fan_base": 720000,
        "park_name": "MAZDA Zoom-Zoom スタジアム",
        "park_factor": 1.01,
        "levels": {"capacity": 2, "concourse": 3, "vision": 2, "lab": 3, "medical": 2, "hometown": 2},
        "description": "生え抜き育成とドラフト巧者ぶりで名高い独立系市民球団。",
    },
    {
        "id": "NPB_S",
        "key": "ヤクルト",
        "name": "東京ヤクルトスワローズ",
        "short_name": "ヤクルト",
        "city": "東京都",
        "league": "セントラル",
        "color": "#22c55e",
        "tier": "中堅",
        "funds": 210000,
        "fan_base": 640000,
        "park_name": "明治神宮野球場",
        "park_factor": 1.12,
        "levels": {"capacity": 2, "concourse": 2, "vision": 2, "lab": 2, "medical": 2, "hometown": 2},
        "description": "打者天国の神宮を本拠地とする都心球団。投手再建と長打力爆発で頂点を狙う。",
    },
    # Pacific League (DHあり)
    {
        "id": "NPB_H",
        "key": "ソフトバンク",
        "name": "福岡ソフトバンクホークス",
        "short_name": "ソフトバンク",
        "city": "福岡県",
        "league": "パシフィック",
        "color": "#facc15",
        "tier": "名門",
        "funds": 480000,
        "fan_base": 1120000,
        "park_name": "みずほPayPayドーム福岡",
        "park_factor": 1.00,
        "levels": {"capacity": 4, "concourse": 4, "vision": 4, "lab": 4, "medical": 3, "hometown": 3},
        "description": "圧倒的な選手層・育成設備・資金力を備えたパの絶対的常勝軍団。",
    },
    {
        "id": "NPB_F",
        "key": "日本ハム",
        "name": "北海道日本ハムファイターズ",
        "short_name": "日本ハム",
        "city": "北海道",
        "league": "パシフィック",
        "color": "#0ea5e9",
        "tier": "中堅",
        "funds": 280000,
        "fan_base": 820000,
        "park_name": "エスコンフィールドHOKKAIDO",
        "park_factor": 1.04,
        "levels": {"capacity": 3, "concourse": 5, "vision": 4, "lab": 3, "medical": 3, "hometown": 4},
        "description": "最新鋭ボールパークと革新的な育成・二刀流文化で注目集める先進球団。",
    },
    {
        "id": "NPB_B",
        "key": "オリックス",
        "name": "オリックス・バファローズ",
        "short_name": "オリックス",
        "city": "大阪府",
        "league": "パシフィック",
        "color": "#a855f7",
        "tier": "中堅",
        "funds": 260000,
        "fan_base": 710000,
        "park_name": "京セラドーム大阪",
        "park_factor": 0.96,
        "levels": {"capacity": 3, "concourse": 2, "vision": 3, "lab": 3, "medical": 3, "hometown": 2},
        "description": "洗練された投手育成と堅実な編成力でパ・リーグを席巻する実力派。",
    },
    {
        "id": "NPB_M",
        "key": "ロッテ",
        "name": "千葉ロッテマリーンズ",
        "short_name": "ロッテ",
        "city": "千葉県",
        "league": "パシフィック",
        "color": "#94a3b8",
        "tier": "中堅",
        "funds": 210000,
        "fan_base": 650000,
        "park_name": "ZOZOマリンスタジアム",
        "park_factor": 0.95,
        "levels": {"capacity": 2, "concourse": 2, "vision": 3, "lab": 2, "medical": 2, "hometown": 2},
        "description": "海風吹くマリンスタジアムと熱狂的応援が名物。勝負強さと若手の台頭が鍵。",
    },
    {
        "id": "NPB_L",
        "key": "西武",
        "name": "埼玉西武ライオンズ",
        "short_name": "西武",
        "city": "埼玉県",
        "league": "パシフィック",
        "color": "#60a5fa",
        "tier": "中堅",
        "funds": 200000,
        "fan_base": 630000,
        "park_name": "ベルーナドーム",
        "park_factor": 0.98,
        "levels": {"capacity": 2, "concourse": 2, "vision": 2, "lab": 3, "medical": 2, "hometown": 2},
        "description": "数多くのスラッガーと好投手を輩出する伝統球団。戦力維持と再建に挑む。",
    },
    {
        "id": "NPB_E",
        "key": "楽天",
        "name": "東北楽天ゴールデンイーグルス",
        "short_name": "楽天",
        "city": "宮城県",
        "league": "パシフィック",
        "color": "#f43f5e",
        "tier": "弱小",
        "funds": 195000,
        "fan_base": 580000,
        "park_name": "楽天モバイルパーク宮城",
        "park_factor": 1.00,
        "levels": {"capacity": 2, "concourse": 3, "vision": 3, "lab": 2, "medical": 2, "hometown": 2},
        "description": "杜の都に根差す地域密着球団。経営とドラフト戦略で東北に再び日本一を！",
    },
]

TEAM_ALIAS: Dict[str, str] = {
    "横浜": "DeNA",
}

_CACHE: Dict[str, List[Dict[str, Any]]] = {}


def _clamp(v: float, lo: int = 1, hi: int = 99) -> int:
    return max(lo, min(hi, int(round(v))))


def _norm_name(name: str) -> str:
    return str(name).replace("　", " ").strip()


def _player_identity(rec: Dict[str, Any]) -> str:
    url = str(rec.get("player_url") or "").strip()
    if url:
        return url
    return _norm_name(rec.get("name", ""))


def has_local_npb_data() -> bool:
    return (
        os.path.isfile(os.path.join(DATA_DIR, "batters.json"))
        and os.path.isfile(os.path.join(DATA_DIR, "pitchers.json"))
    )


def _load_json(filename: str) -> List[Dict[str, Any]]:
    if filename in _CACHE:
        return _CACHE[filename]
    local_path = os.path.join(DATA_DIR, filename)
    if os.path.isfile(local_path):
        with open(local_path, "rb") as f:
            raw_bytes = f.read()
    else:
        os.makedirs(DATA_DIR, exist_ok=True)
        url = REMOTE_BASE + filename
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw_bytes = urllib.request.urlopen(req, timeout=20).read()
        with open(local_path, "wb") as f:
            f.write(raw_bytes)
    try:
        import orjson

        data = orjson.loads(raw_bytes)
    except Exception:
        data = json.loads(raw_bytes.decode("utf-8"))
    _CACHE[filename] = data
    return data


def get_available_npb_years() -> List[int]:
    """Return available years where all 12 current NPB franchises are mapped (2005-2026)."""
    if not has_local_npb_data():
        return []
    bats = _load_json("batters.json")
    pits = _load_json("pitchers.json")
    valid_keys = {p["key"] for p in NPB_TEAM_PRESETS}
    bat_by_yr: Dict[int, set[str]] = {}
    pit_by_yr: Dict[int, set[str]] = {}
    for b in bats:
        yr = b.get("year")
        t = TEAM_ALIAS.get(b.get("team", ""), b.get("team", ""))
        if isinstance(yr, int) and t in valid_keys:
            bat_by_yr.setdefault(yr, set()).add(t)
    for p in pits:
        yr = p.get("year")
        t = TEAM_ALIAS.get(p.get("team", ""), p.get("team", ""))
        if isinstance(yr, int) and t in valid_keys:
            pit_by_yr.setdefault(yr, set()).add(t)
    years = [y for y in bat_by_yr if len(bat_by_yr[y]) == 12 and len(pit_by_yr.get(y, set())) == 12]
    years.sort(reverse=True)
    return years


def _build_prior_stats(
    bat_records: List[Dict[str, Any]],
    pit_records: List[Dict[str, Any]],
) -> Tuple[SeasonBattingStats, SeasonPitchingStats, List[str]]:
    b_tot = SeasonBattingStats()
    for r in bat_records:
        b_tot.g += int(r.get("g") or 0)
        b_tot.pa += int(r.get("pa") or 0)
        b_tot.ab += int(r.get("ab") or 0)
        b_tot.h += int(r.get("h") or 0)
        b_tot.doubles += int(r.get("2b") or 0)
        b_tot.triples += int(r.get("3b") or 0)
        b_tot.hr += int(r.get("hr") or 0)
        b_tot.rbi += int(r.get("rbi") or 0)
        b_tot.r += int(r.get("r") or 0)
        b_tot.sb += int(r.get("sb") or 0)
        b_tot.cs += int(r.get("cs") or 0)
        b_tot.bb += int(r.get("bb") or 0)
        b_tot.hbp += int(r.get("hbp") or 0)
        b_tot.so += int(r.get("so") or 0)
        b_tot.sf += int(r.get("sf") or 0)
        b_tot.sh += int(r.get("sh") or 0)
        b_tot.gdp += int(r.get("gdp") or 0)

    p_tot = SeasonPitchingStats()
    for r in pit_records:
        ip_val = float(r.get("ip") or 0.0)
        whole = int(ip_val)
        frac = int(round((ip_val - whole) * 10))
        if frac in (1, 2):
            ip_outs = whole * 3 + frac
        else:
            ip_outs = int(round(ip_val * 3))
        p_tot.g += int(r.get("g") or 0)
        p_tot.gs += int(r.get("gs") or 0)
        p_tot.cg += int(r.get("cg") or 0)
        p_tot.sho += int(r.get("sho") or 0)
        p_tot.w += int(r.get("w") or 0)
        p_tot.l += int(r.get("l") or 0)
        p_tot.sv += int(r.get("sv") or 0)
        p_tot.hld += int(r.get("hld") or 0)
        p_tot.ip_outs += ip_outs
        p_tot.bf += int(r.get("tbf") or 0)
        p_tot.h += int(r.get("h") or 0)
        p_tot.hr += int(r.get("hr") or 0)
        p_tot.bb += int(r.get("bb") or 0)
        p_tot.hbp += int(r.get("hbp") or 0)
        p_tot.so += int(r.get("so") or 0)
        p_tot.er += int(r.get("er") or 0)
        p_tot.r += int(r.get("er") or 0)

    milestones: List[str] = []
    for target, label in [(1000, "1000安打"), (1500, "1500安打"), (2000, "2000安打")]:
        if b_tot.h >= target:
            milestones.append(label)
    for target, label in [(100, "100本塁打"), (200, "200本塁打"), (300, "300本塁打")]:
        if b_tot.hr >= target:
            milestones.append(label)
    for target, label in [(100, "100勝"), (150, "150勝"), (200, "200勝")]:
        if p_tot.w >= target:
            milestones.append(label)
    for target, label in [(100, "100セーブ"), (200, "200セーブ"), (250, "250セーブ")]:
        if p_tot.sv >= target:
            milestones.append(label)

    return b_tot, p_tot, milestones


def _map_batter_pos(raw_pos: str, speed: int, defense: int, rng: random.Random) -> Tuple[str, List[str], Dict[str, int]]:
    apt: Dict[str, int] = {p: 15 for p in FIELD_POSITIONS}
    apt["DH"] = 85
    sub: List[str] = []

    if raw_pos == "捕":
        pos = "C"
        apt["C"] = 90
        apt["1B"] = 50
    elif raw_pos == "一":
        pos = "1B"
        apt["1B"] = 90
        apt["3B"] = 55
        apt["DH"] = 90
    elif raw_pos == "二":
        pos = "2B"
        apt["2B"] = 90
        apt["SS"] = 68
        apt["3B"] = 60
        sub.append("SS")
    elif raw_pos == "三":
        pos = "3B"
        apt["3B"] = 90
        apt["1B"] = 72
        sub.append("1B")
    elif raw_pos == "遊":
        pos = "SS"
        apt["SS"] = 90
        apt["2B"] = 74
        apt["3B"] = 62
        sub.append("2B")
    elif raw_pos == "指":
        pos = "1B"
        apt["1B"] = 65
        apt["DH"] = 96
        sub.append("DH")
    elif raw_pos == "外":
        if speed >= 72 and defense >= 68:
            pos = "CF"
        elif defense >= 68 or rng.random() < 0.5:
            pos = "RF"
        else:
            pos = "LF"
        apt["LF"] = 86
        apt["CF"] = 82 if speed >= 62 else 68
        apt["RF"] = 86
        sub.extend([x for x in ("LF", "CF", "RF") if x != pos])
    elif raw_pos == "投":
        pos = "P"
    else:
        pos = "LF"
        apt["LF"] = 80
    return pos, sub, apt


def _make_bat_ratings(rec: Dict[str, Any], pos: str, apt: Dict[str, int]) -> BatterRatings:
    meet = _clamp(float(rec.get("meet") or 50))
    power = _clamp(float(rec.get("power") or 50))
    speed = _clamp(float(rec.get("speed") or 50))
    defense = _clamp(float(rec.get("defense") or 50))
    bb_pct = float(rec.get("bb_pct") or 8.0)
    isod = float(rec.get("isod") or 0.06)
    eye = _clamp(35.0 + bb_pct * 3.8 + isod * 120.0, 20, 99)
    arm_bonus = 6 if pos in ("C", "RF", "SS", "3B") else 0
    arm = _clamp(defense + arm_bonus, 30, 99)
    ovr_est = int(round((meet + power + eye + speed + defense) / 5.0))
    age = int(rec.get("age") or 26)
    pot = _clamp(ovr_est + (max(4, (28 - age) * 2.5) if age < 28 else 2))
    return BatterRatings(
        contact=meet,
        power=power,
        eye=eye,
        speed=speed,
        arm=arm,
        fielding=defense,
        catching=defense,
        potential=pot,
        pos_aptitude=apt,
    )


def _make_pit_ratings(rec: Dict[str, Any], rng: random.Random) -> PitcherRatings:
    control = _clamp(float(rec.get("control") or 50))
    stuff = _clamp(float(rec.get("stuff") or 50))
    stamina = _clamp(float(rec.get("stamina") or 50))
    vel = max(134, min(163, int(round(138 + stuff * 0.22 + rng.gauss(0, 1.5)))))

    # Build pitch repertoire so breaking_rating approximates stuff
    target_tot = max(3, min(18, int(round((stuff - 18) / 5.2))))
    num_p = 3 if stamina >= 58 else 2
    chosen = rng.sample(PITCH_TYPES, k=num_p)
    pitches: Dict[str, int] = {}
    rem = target_tot
    for i, pt in enumerate(chosen):
        slots_left = num_p - i
        lv = max(1, min(7, int(round(rem / slots_left))))
        pitches[pt] = lv
        rem -= lv

    g = int(rec.get("g") or 1)
    gs = int(rec.get("gs") or 0)
    sv = int(rec.get("sv") or 0)
    hld = int(rec.get("hld") or 0)
    is_starter = gs >= max(3, int(g * 0.4)) or stamina >= 68
    is_closer = (not is_starter) and sv >= 8
    if is_starter:
        role_apt = {"SP": 92, "RP": 58, "CL": 40}
    elif is_closer:
        role_apt = {"SP": 30, "RP": 85, "CL": 95}
    else:
        role_apt = {"SP": 35, "RP": 92, "CL": min(88, 55 + hld)}

    age = int(rec.get("age") or 26)
    ovr_est = int(round((control + stuff + stamina) / 3.0))
    pot = _clamp(ovr_est + (max(4, (28 - age) * 2.5) if age < 28 else 2))
    return PitcherRatings(
        velocity=vel,
        control=control,
        stamina=stamina,
        pitches=pitches,
        potential=pot,
        role_aptitude=role_apt,
    )


def _derive_batter_traits(rec: Dict[str, Any]) -> List[str]:
    traits: List[str] = []
    if float(rec.get("power") or 0) >= 80 or int(rec.get("hr") or 0) >= 25:
        traits.append("パワーヒッター")
    if float(rec.get("meet") or 0) >= 80 or float(rec.get("avg") or 0) >= 0.300:
        traits.append("アベレージヒッター")
    if float(rec.get("ops") or 0) >= 0.900:
        traits.append("威圧感")
    if float(rec.get("bb_pct") or 0) >= 12.0:
        traits.append("選球眼◎")
    if int(rec.get("sb") or 0) >= 20 or float(rec.get("speed") or 0) >= 82:
        traits.append("盗塁◎")
    if float(rec.get("defense") or 0) >= 80:
        traits.append("守備職人")
    if float(rec.get("k_pct") or 0) >= 28.0:
        traits.append("三振癖")
    if int(rec.get("g") or 0) >= 135:
        traits.append("ケガしにくい")
    return traits


def _derive_pitcher_traits(rec: Dict[str, Any]) -> List[str]:
    traits: List[str] = []
    if float(rec.get("k9") or 0) >= 9.5 or float(rec.get("k_pct") or 0) >= 26.0:
        traits.append("奪三振")
    if float(rec.get("stuff") or 0) >= 82:
        traits.append("ノビ◎")
    if float(rec.get("era") or 9.9) <= 2.30 and float(rec.get("ip") or 0) >= 40:
        traits.append("ピンチ◎")
    if float(rec.get("bb9") or 9.9) <= 2.1:
        traits.append("緩急○")
    if float(rec.get("bb9") or 0) >= 4.2:
        traits.append("四球癖")
    if int(rec.get("g") or 0) >= 55 or float(rec.get("ip") or 0) >= 165:
        traits.append("鉄腕")
    if float(rec.get("hr9") or 0) >= 1.25:
        traits.append("一発病")
    return traits


def create_npb_league(
    player_team_id: str = "NPB_T",
    year: Optional[int] = None,
    seed: Optional[int] = None,
) -> LeagueState:
    """Create a 12-team LeagueState populated with real NPB players from -npb-stats-pawa."""
    rng = random.Random(seed)
    all_bats = _load_json("batters.json")
    all_pits = _load_json("pitchers.json")

    avail_years = get_available_npb_years()
    target_year = year if (year in avail_years) else (avail_years[0] if avail_years else 2026)

    # Index historical stats (< target_year) for career prior accrual
    prior_bat_map: Dict[str, List[Dict[str, Any]]] = {}
    prior_pit_map: Dict[str, List[Dict[str, Any]]] = {}
    cur_bats_by_team: Dict[str, List[Dict[str, Any]]] = {}
    cur_pits_by_team: Dict[str, List[Dict[str, Any]]] = {}

    for rec in all_bats:
        yr = rec.get("year")
        if not isinstance(yr, int):
            continue
        ident = _player_identity(rec)
        if yr < target_year:
            prior_bat_map.setdefault(ident, []).append(rec)
        elif yr == target_year:
            tkey = TEAM_ALIAS.get(rec.get("team", ""), rec.get("team", ""))
            cur_bats_by_team.setdefault(tkey, []).append(rec)

    for rec in all_pits:
        yr = rec.get("year")
        if not isinstance(yr, int):
            continue
        ident = _player_identity(rec)
        if yr < target_year:
            prior_pit_map.setdefault(ident, []).append(rec)
        elif yr == target_year:
            tkey = TEAM_ALIAS.get(rec.get("team", ""), rec.get("team", ""))
            cur_pits_by_team.setdefault(tkey, []).append(rec)

    if player_team_id not in {p["id"] for p in NPB_TEAM_PRESETS}:
        player_team_id = "NPB_T"

    state = LeagueState(
        year=target_year,
        phase="regular",
        offseason_step="",
        current_card_idx=0,
        current_date="3月28日",
        player_team_id=player_team_id,
    )

    for preset in NPB_TEAM_PRESETS:
        tid = preset["id"]
        tkey = preset["key"]
        ballpark = Ballpark(
            name=preset["park_name"],
            park_factor=preset["park_factor"],
            ticket_price=4000 if preset["tier"] == "名門" else (3500 if preset["tier"] == "中堅" else 3100),
            levels=dict(preset["levels"]),
        )
        team = Team(
            id=tid,
            name=preset["name"],
            short_name=preset["short_name"],
            city=preset["city"],
            league=preset["league"],
            color=preset["color"],
            tier=preset["tier"],
            description=preset["description"],
            funds=preset["funds"],
            fan_base=preset["fan_base"],
            coach_level=3 if preset["tier"] == "名門" else 2,
            scout_level=3 if preset["tier"] == "名門" else 2,
            ballpark=ballpark,
        )

        # Merge batters and pitchers on the same identity (auto-detect two-way players!)
        bat_map = {_player_identity(r): r for r in cur_bats_by_team.get(tkey, [])}
        pit_map = {_player_identity(r): r for r in cur_pits_by_team.get(tkey, [])}
        all_idents = list(dict.fromkeys(list(bat_map.keys()) + list(pit_map.keys())))

        for ident in all_idents:
            b_rec = bat_map.get(ident)
            p_rec = pit_map.get(ident)
            is_tw = (b_rec is not None) and (p_rec is not None)
            ref_rec = b_rec if b_rec is not None else p_rec
            name = _norm_name(ref_rec.get("name", "不明"))
            age = int(ref_rec.get("age") or 26)
            throws = "左" if (p_rec and rng.random() < 0.28) else "右"
            bats_side = rng.choices(["右", "左", "両"], weights=[52, 43, 5])[0]

            if b_rec is not None:
                raw_pos = str(b_rec.get("primary_pos") or "外")
                pos, sub_pos, apt = _map_batter_pos(
                    raw_pos,
                    int(float(b_rec.get("speed") or 50)),
                    int(float(b_rec.get("defense") or 50)),
                    rng,
                )
                bat_ratings = _make_bat_ratings(b_rec, pos, apt)
                b_traits = _derive_batter_traits(b_rec)
            else:
                pos = "P"
                sub_pos = []
                bat_ratings = BatterRatings(
                    contact=28, power=24, eye=28, speed=38, arm=50, fielding=40, catching=40, potential=35,
                    pos_aptitude={fp: 15 for fp in FIELD_POSITIONS} | {"DH": 50},
                )
                b_traits = []

            if p_rec is not None:
                pit_ratings = _make_pit_ratings(p_rec, rng)
                p_traits = _derive_pitcher_traits(p_rec)
                if is_tw and pos == "P":
                    sub_pos = ["DH"]
            else:
                pit_ratings = PitcherRatings(
                    velocity=138, control=28, stamina=32, pitches={"スライダー": 1}, potential=35,
                    role_aptitude={"SP": 20, "RP": 35, "CL": 20},
                )
                p_traits = []

            traits = list(dict.fromkeys(b_traits + p_traits))
            cb_prior, cp_prior, milestones = _build_prior_stats(
                prior_bat_map.get(ident, []),
                prior_pit_map.get(ident, []),
            )
            pro_years = max(1, len(prior_bat_map.get(ident, [])) + len(prior_pit_map.get(ident, [])) + 1)
            if is_tw:
                pro_years = max(1, max(len(prior_bat_map.get(ident, [])), len(prior_pit_map.get(ident, []))) + 1)

            player = Player(
                id=state.alloc_id("R"),
                name=name,
                age=age,
                throws=throws,
                bats=bats_side,
                is_foreign=False,
                primary_pos="P" if (p_rec is not None and (is_tw or b_rec is None)) else pos,
                sub_positions=sub_pos,
                is_two_way=is_tw,
                two_way_progress=100 if is_tw else 0,
                growth_type=rng.choices(["早熟", "普通", "晩成", "持続"], weights=[18, 52, 22, 8])[0],
                traits=traits,
                bat_ratings=bat_ratings,
                pit_ratings=pit_ratings,
                condition=rng.choices([2, 3, 4, 5], weights=[12, 55, 25, 8])[0],
                morale=rng.randint(68, 88),
                popularity=_clamp(30 + (max(bat_ratings.overall, pit_ratings.overall) - 45) * 1.3 + (20 if is_tw else 0)),
                pro_years=pro_years,
                fa_years=min(9, max(0, pro_years - 1)),
                fa_acquired=(pro_years - 1 >= 8),
                is_rookie_eligible=(pro_years == 1 and age <= 25),
                draft_info=f"{target_year}年 NPB実在データ",
                career_bat_prior=cb_prior,
                career_pit_prior=cp_prior,
                milestones_reached=milestones,
            )
            player.salary = estimate_salary_from_rating(player.overall_rating, age, is_foreign=False)
            team.players.append(player)

        # Pad farm / backup roster to at least 44 players (21 pitchers, 23 fielders)
        cur_p = sum(1 for p in team.players if p.can_pitch_regularly)
        cur_b = sum(1 for p in team.players if not p.is_pitcher)
        for _ in range(max(0, 21 - cur_p)):
            farm_p = generate_player(rng, state.alloc_id("FM"), "P", rng.randint(19, 25), rng.uniform(40, 52))
            farm_p.squad = "2軍"
            farm_p.draft_info = "ファーム補充枠"
            team.players.append(farm_p)
        fill_positions = ["C", "C", "1B", "2B", "3B", "SS", "LF", "CF", "RF"]
        for idx in range(max(0, 23 - cur_b)):
            fpos = fill_positions[idx % len(fill_positions)]
            farm_b = generate_player(rng, state.alloc_id("FM"), fpos, rng.randint(19, 25), rng.uniform(40, 52))
            farm_b.squad = "2軍"
            farm_b.draft_info = "ファーム補充枠"
            team.players.append(farm_b)

        sp_preset = (
            SPONSOR_CATALOG[3]
            if ballpark.hometown_level >= 3
            else (SPONSOR_CATALOG[2] if preset["tier"] == "中堅" else SPONSOR_CATALOG[0])
        )
        team.sponsor = make_sponsor_from_preset(sp_preset)
        team.owner_goal = assign_initial_owner_goal(team)

        bcast = 95000 if preset["tier"] == "名門" else (68000 if preset["tier"] == "中堅" else 52000)
        team.funds += team.sponsor.base_pay + bcast
        team.ledger.sponsor_rev += team.sponsor.base_pay
        team.ledger.broadcast_rev += bcast

        state.teams[tid] = team

    central_ids = [t.id for t in state.teams.values() if t.league == "セントラル"]
    pacific_ids = [t.id for t in state.teams.values() if t.league == "パシフィック"]
    state.cards = generate_season_schedule(target_year, central_ids, pacific_ids, rng)
    state.current_date = state.cards[0].dates[0]
    state.draft_pool = generate_draft_pool(state, rng)
    state.foreign_market = generate_foreign_market(state, rng)

    for _ in range(14):
        pos = rng.choice(["P", "P", "C", "1B", "2B", "3B", "SS", "LF", "CF", "RF"])
        fa_p = generate_player(rng, state.alloc_id("FA"), pos, rng.randint(25, 35), rng.uniform(47, 60))
        fa_p.draft_info = "自由契約"
        state.free_agents.append(fa_p)

    from sim_engine import auto_organize_team

    for team in state.teams.values():
        auto_organize_team(team)

    return state
