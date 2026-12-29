from __future__ import annotations

import datetime
import random
from typing import Any, Dict, List, Optional, Tuple

from models import (
    BatterRatings,
    Ballpark,
    CardSchedule,
    DraftProspect,
    FIELD_POSITIONS,
    LeagueState,
    OwnerGoal,
    PITCH_TYPES,
    PitcherRatings,
    Player,
    SeasonBattingStats,
    SeasonPitchingStats,
    SponsorContract,
    Team,
)


SURNAMES = [
    "佐藤", "鈴木", "高橋", "田中", "伊藤", "渡辺", "山本", "中村", "小林", "加藤",
    "吉田", "山田", "佐々木", "山口", "松本", "井上", "木村", "林", "斎藤", "清水",
    "山崎", "森", "池田", "橋本", "阿部", "石川", "山下", "中島", "石井", "小川",
    "前田", "岡田", "長谷川", "藤田", "後藤", "近藤", "村上", "遠藤", "青木", "坂本",
    "斉藤", "福田", "太田", "西村", "藤井", "金子", "岡本", "藤原", "三浦", "中野",
    "原田", "松田", "竹内", "小野", "田村", "中山", "和田", "石田", "森田", "上田",
    "柴田", "酒井", "工藤", "横山", "宮崎", "宮本", "内田", "高木", "安藤", "谷口",
    "大野", "丸山", "今井", "河野", "藤本", "村田", "武田", "上野", "杉山", "増田",
    "小山", "大塚", "平野", "菅原", "久保", "松井", "千葉", "岩崎", "桜井", "木下",
    "野口", "松尾", "菊池", "野村", "新井", "渡部", "佐野", "杉本", "大西", "古川",
]

GIVEN_NAMES = [
    "翔太", "大翔", "蓮", "陽翔", "湊", "悠真", "颯太", "健太", "拓海", "大輝",
    "翼", "海斗", "陸", "優斗", "直樹", "和也", "達也", "誠", "隆", "剛",
    "晃", "智也", "裕太", "亮太", "康平", "修平", "慎太郎", "龍之介", "光希", "蒼空",
    "大和", "一輝", "航平", "駿", "涼介", "圭介", "凌", "樹", "奏太", "結翔",
    "勇気", "将太", "雄大", "貴大", "恭平", "哲也", "浩二", "正人", "秀樹", "篤史",
    "泰成", "晴斗", "壮真", "虎太郎", "慶次", "隼人", "昂平", "大輔", "憲伸", "宗隆",
    "朗希", "由伸", "翔平", "誠也", "哲人", "勇人", "近本", "康晃", "大勢", "宏斗",
]

FOREIGN_FIRST = [
    "タイラー", "ブランドン", "カルロス", "ホセ", "マイケル", "ライアン", "アレックス",
    "ルイス", "デビッド", "ジェイソン", "ラファエル", "エドウィン", "マット", "トレバー",
    "ケビン", "ジャスティン", "ミゲル", "フェルナンド", "コディ", "ダヤン",
]

FOREIGN_LAST = [
    "マルティネス", "ロドリゲス", "スミス", "ジョンソン", "ガルシア", "オースティン",
    "サンタナ", "ソト", "マクブルーム", "バウアー", "レイエス", "ポランコ", "オスナ",
    "グリフィン", "ウィリアムズ", "ゴンザレス", "ペレス", "ヘルナンデス", "ミラー", "ウォーカー",
]

BATTER_TRAITS_POS = [
    "チャンス◎", "アベレージヒッター", "パワーヒッター", "威圧感", "広角打法",
    "選球眼◎", "盗塁◎", "走塁◎", "守備職人", "レーザービーム", "粘り打ち", "初球○",
    "逆境○", "ケガしにくい", "人気者",
]
BATTER_TRAITS_NEG = ["三振癖", "併殺癖", "チャンス△", "ガラスの膝"]

PITCHER_TRAITS_POS = [
    "奪三振", "ノビ◎", "キレ◎", "尻上がり", "ピンチ◎", "対左打者◎", "重い球",
    "打たれ強い", "鉄腕", "緩急○", "逃げ球", "ケガしにくい", "人気者",
]
PITCHER_TRAITS_NEG = ["一発病", "四球癖", "ピンチ△", "ガラスの肩"]


CLUB_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "C1",
        "name": "東京エンペラーズ",
        "short_name": "東京",
        "city": "東京都",
        "league": "セントラル",
        "color": "#f59e0b",
        "tier": "名門",
        "funds": 450000,
        "fan_base": 1150000,
        "park_name": "東京メトロポリタンドーム",
        "park_factor": 1.06,
        "levels": {"capacity": 4, "concourse": 3, "vision": 3, "lab": 3, "medical": 3, "hometown": 4},
        "power_bias": 8,
        "description": "圧倒的な資金力と全国区の人気を誇る常勝名門球団。親会社の要求は常に『優勝』のみ。",
    },
    {
        "id": "C2",
        "name": "大阪タイガースピリッツ",
        "short_name": "大阪",
        "city": "大阪府",
        "league": "セントラル",
        "color": "#eab308",
        "tier": "名門",
        "funds": 380000,
        "fan_base": 1100000,
        "park_name": "浪速グリーンスタジアム",
        "park_factor": 0.93,
        "levels": {"capacity": 4, "concourse": 3, "vision": 3, "lab": 2, "medical": 3, "hometown": 3},
        "power_bias": 5,
        "description": "熱狂的な地元ファンが詰めかける伝統球団。広い本拠地を活かした投手王国が持ち味。",
    },
    {
        "id": "C3",
        "name": "横浜ベイブリーズ",
        "short_name": "横浜",
        "city": "神奈川県",
        "league": "セントラル",
        "color": "#38bdf8",
        "tier": "中堅",
        "funds": 230000,
        "fan_base": 720000,
        "park_name": "横浜ハーバーパーク",
        "park_factor": 1.08,
        "levels": {"capacity": 2, "concourse": 3, "vision": 3, "lab": 2, "medical": 2, "hometown": 2},
        "power_bias": 1,
        "description": "ボールパーク改修で人気急上昇中の港町球団。強力打線を武器に頂点を狙う。",
    },
    {
        "id": "C4",
        "name": "名古屋ドラグーンズ",
        "short_name": "名古屋",
        "city": "愛知県",
        "league": "セントラル",
        "color": "#3b82f6",
        "tier": "中堅",
        "funds": 250000,
        "fan_base": 760000,
        "park_name": "セントラルスカイードーム",
        "park_factor": 0.90,
        "levels": {"capacity": 3, "concourse": 2, "vision": 2, "lab": 2, "medical": 2, "hometown": 2},
        "power_bias": -1,
        "description": "鉄壁の守備と投手陣を誇るが、深刻な貧打の解消がGMの急務となっている中堅球団。",
    },
    {
        "id": "C5",
        "name": "広島カーディナルス",
        "short_name": "広島",
        "city": "広島県",
        "league": "セントラル",
        "color": "#ef4444",
        "tier": "中堅",
        "funds": 175000,
        "fan_base": 650000,
        "park_name": "瀬戸内ボールパーク",
        "park_factor": 1.01,
        "levels": {"capacity": 2, "concourse": 2, "vision": 2, "lab": 3, "medical": 2, "hometown": 2},
        "power_bias": 0,
        "description": "大型FA補強に頼らず、ドラフト発掘と猛練習による生え抜き育成で勝負する市民球団。",
    },
    {
        "id": "C6",
        "name": "四国アイランドアローズ",
        "short_name": "四国",
        "city": "香川県・四国",
        "league": "セントラル",
        "color": "#10b981",
        "tier": "弱小",
        "funds": 105000,
        "fan_base": 340000,
        "park_name": "讃岐サンシャイン球場",
        "park_factor": 1.02,
        "levels": {"capacity": 1, "concourse": 1, "vision": 1, "lab": 1, "medical": 1, "hometown": 1},
        "power_bias": -7,
        "description": "【推奨・弱小再建】経営基盤も戦力もリーグ最底辺の地方球団。球場投資と育成で黄金時代を築け！",
    },
    {
        "id": "P1",
        "name": "福岡ファルコンズ",
        "short_name": "福岡",
        "city": "福岡県",
        "league": "パシフィック",
        "color": "#facc15",
        "tier": "名門",
        "funds": 430000,
        "fan_base": 1080000,
        "park_name": "九州オーシャンドーム",
        "park_factor": 1.00,
        "levels": {"capacity": 4, "concourse": 3, "vision": 4, "lab": 4, "medical": 3, "hometown": 3},
        "power_bias": 8,
        "description": "最新鋭の3軍・育成ラボと潤沢な資金を兼ね備えるパの絶対王者。",
    },
    {
        "id": "P2",
        "name": "埼玉レオパルズ",
        "short_name": "埼玉",
        "city": "埼玉県",
        "league": "パシフィック",
        "color": "#60a5fa",
        "tier": "中堅",
        "funds": 210000,
        "fan_base": 640000,
        "park_name": "武蔵野フォレストドーム",
        "park_factor": 1.03,
        "levels": {"capacity": 2, "concourse": 2, "vision": 2, "lab": 3, "medical": 2, "hometown": 2},
        "power_bias": 1,
        "description": "毎年のように強打者と好投手を輩出するが、FA流出に悩まされる伝統の実力派球団。",
    },
    {
        "id": "P3",
        "name": "千葉マリンズ",
        "short_name": "千葉",
        "city": "千葉県",
        "league": "パシフィック",
        "color": "#94a3b8",
        "tier": "中堅",
        "funds": 200000,
        "fan_base": 630000,
        "park_name": "幕張シーサイドスタジアム",
        "park_factor": 0.94,
        "levels": {"capacity": 2, "concourse": 2, "vision": 3, "lab": 2, "medical": 2, "hometown": 2},
        "power_bias": 0,
        "description": "海風が吹き抜けるスタジアムと熱狂的応援が名物。若手有望株の覚醒が待たれる。",
    },
    {
        "id": "P4",
        "name": "北海道ノーザンベアーズ",
        "short_name": "北海道",
        "city": "北海道",
        "league": "パシフィック",
        "color": "#0ea5e9",
        "tier": "中堅",
        "funds": 240000,
        "fan_base": 710000,
        "park_name": "北の大地ボールパーク",
        "park_factor": 1.04,
        "levels": {"capacity": 3, "concourse": 4, "vision": 3, "lab": 3, "medical": 2, "hometown": 3},
        "power_bias": 2,
        "description": "新球場と商業エリア開発に成功し収益力急成長中。二刀流育成の伝統を持つ先進球団。",
    },
    {
        "id": "P5",
        "name": "神戸ブレーブスターズ",
        "short_name": "神戸",
        "city": "兵庫県",
        "league": "パシフィック",
        "color": "#a855f7",
        "tier": "中堅",
        "funds": 220000,
        "fan_base": 660000,
        "park_name": "神戸ポートサイドドーム",
        "park_factor": 0.97,
        "levels": {"capacity": 3, "concourse": 2, "vision": 2, "lab": 3, "medical": 3, "hometown": 2},
        "power_bias": 2,
        "description": "本格派投手陣と洗練されたスカウティングで黄金期を目指す関西の実力球団。",
    },
    {
        "id": "P6",
        "name": "東北フェニックス",
        "short_name": "東北",
        "city": "宮城県・東北",
        "league": "パシフィック",
        "color": "#f43f5e",
        "tier": "弱小",
        "funds": 115000,
        "fan_base": 360000,
        "park_name": "杜の都ボールパーク",
        "park_factor": 0.99,
        "levels": {"capacity": 1, "concourse": 1, "vision": 1, "lab": 1, "medical": 1, "hometown": 1},
        "power_bias": -6,
        "description": "【推奨・弱小再建】資金難と戦力不足に苦しむ地方球団。地域密着経営とドラフト戦略で奇跡を起こせ！",
    },
]


SPONSOR_CATALOG: List[Dict[str, Any]] = [
    {
        "id": "SP_STABLE",
        "name": "日本第一生命グループ",
        "style": "堅実安定型",
        "base_pay": 95000,
        "condition_type": "wins",
        "condition_target": 55,
        "bonus_pay": 20000,
        "min_hometown_lv": 1,
        "description": "基本契約金が手厚く、年間55勝以上で追加ボーナス。再建期の経営安定に最適。",
    },
    {
        "id": "SP_FAN",
        "name": "あおぞら鉄道＆百貨店",
        "style": "地域集客型",
        "base_pay": 75000,
        "condition_type": "attendance",
        "condition_target": 1550000,
        "bonus_pay": 55000,
        "min_hometown_lv": 1,
        "description": "主催試合の年間観客動員155万人突破で大型集客ボーナスを支給。",
    },
    {
        "id": "SP_WIN",
        "name": "サイバーネクスト証券",
        "style": "成果報酬型",
        "base_pay": 65000,
        "condition_type": "rank",
        "condition_target": 3,
        "bonus_pay": 75000,
        "min_hometown_lv": 1,
        "description": "基本金は抑えめだが、Aクラス（3位以内）進出で高額インセンティブを獲得。",
    },
    {
        "id": "SP_MEGA",
        "name": "グローバルモーターズ",
        "style": "名門大型契約",
        "base_pay": 135000,
        "condition_type": "rank",
        "condition_target": 1,
        "bonus_pay": 110000,
        "min_hometown_lv": 3,
        "description": "ホームタウン開発Lv3以上で解放。基本13.5億円＋リーグ優勝でさらに11億円！",
    },
    {
        "id": "SP_EMPIRE",
        "name": "ワールドテック・ホールディングス",
        "style": "超大型メガ契約",
        "base_pay": 185000,
        "condition_type": "attendance",
        "condition_target": 2400000,
        "bonus_pay": 140000,
        "min_hometown_lv": 4,
        "description": "ホームタウン開発Lv4以上で解放。超満員ボールパーク向けの国内最高額スポンサー。",
    },
]


def _clamp(v: float, lo: int = 1, hi: int = 99) -> int:
    return max(lo, min(hi, int(round(v))))


def random_name(rng: random.Random, is_foreign: bool = False) -> str:
    if is_foreign:
        return f"{rng.choice(FOREIGN_FIRST)}・{rng.choice(FOREIGN_LAST)}"
    return f"{rng.choice(SURNAMES)} {rng.choice(GIVEN_NAMES)}"


def estimate_salary_from_rating(ovr: int, age: int, is_foreign: bool = False) -> int:
    if age <= 21 and ovr < 58 and not is_foreign:
        return max(600, int((ovr - 25) * 40))
    if ovr >= 85:
        base = 28000 + (ovr - 85) * 3200
    elif ovr >= 75:
        base = 12000 + (ovr - 75) * 1600
    elif ovr >= 65:
        base = 5200 + (ovr - 65) * 680
    elif ovr >= 55:
        base = 2200 + (ovr - 55) * 300
    else:
        base = max(550, 700 + (ovr - 35) * 65)
    if is_foreign:
        base = max(8000, int(base * 1.25))
    return int(round(base / 50.0) * 50)


def generate_player(
    rng: random.Random,
    pid: str,
    pos: str,
    age: int,
    base_skill: float,
    is_foreign: bool = False,
    force_two_way: bool = False,
    is_rookie: bool = False,
) -> Player:
    name = random_name(rng, is_foreign=is_foreign)
    throws = (
        "左"
        if (pos == "P" and rng.random() < 0.30) or (pos in ("1B", "LF", "CF", "RF") and rng.random() < 0.22)
        else "右"
    )
    if is_foreign:
        bats = rng.choices(["右", "左", "両"], weights=[60, 32, 8])[0]
    else:
        bats = rng.choices(["右", "左", "両"], weights=[54, 41, 5])[0]

    growth_type = rng.choices(["早熟", "普通", "晩成", "持続"], weights=[20, 52, 20, 8])[0]

    if age < 25:
        age_factor = -max(0, (25 - age) * 2.4)
    elif age <= 31:
        age_factor = 3.0
    else:
        age_factor = -max(0, (age - 31) * 2.3)

    curr_center = base_skill + age_factor + rng.gauss(0, 5.5)
    youth_upside = max(4, (27 - age) * 3.0 + rng.uniform(2, 16)) if age < 28 else rng.uniform(0, 4)

    if pos == "P" and not force_two_way:
        b_center = rng.uniform(20, 36)
        b_pot = _clamp(b_center + (rng.uniform(15, 38) if rng.random() < 0.06 else rng.uniform(0, 8)))
    else:
        b_center = curr_center if pos != "P" else curr_center - 3
        b_pot = _clamp(max(b_center + 2, b_center + youth_upside))

    pos_apt: Dict[str, int] = {p: 15 for p in FIELD_POSITIONS}
    pos_apt["DH"] = 85
    sub_positions: List[str] = []

    if pos != "P":
        pos_apt[pos] = _clamp(rng.uniform(76, 98))
        neighbors = {
            "C": ["1B"],
            "1B": ["3B", "LF", "RF"],
            "2B": ["SS", "3B"],
            "3B": ["1B", "2B", "SS"],
            "SS": ["2B", "3B"],
            "LF": ["CF", "RF", "1B"],
            "CF": ["LF", "RF"],
            "RF": ["LF", "CF", "1B"],
        }
        for nb in neighbors.get(pos, []):
            if rng.random() < 0.55:
                pos_apt[nb] = _clamp(rng.uniform(58, 82))
                sub_positions.append(nb)
    elif force_two_way:
        sec_pos = rng.choice(["RF", "LF", "1B", "CF"])
        pos_apt[sec_pos] = 75
        sub_positions.append(sec_pos)

    power_bias = 8 if pos in ("1B", "3B", "LF", "RF") or is_foreign else (-4 if pos in ("2B", "SS", "C") else 0)
    speed_bias = 10 if pos in ("CF", "SS", "2B") else (-8 if pos in ("C", "1B") else 0)
    def_bias = 9 if pos in ("C", "SS", "2B", "CF") else (-5 if pos in ("1B", "LF") else 0)

    bat_ratings = BatterRatings(
        contact=_clamp(b_center + rng.gauss(0, 8)),
        power=_clamp(b_center + power_bias + rng.gauss(0, 9)),
        eye=_clamp(b_center + rng.gauss(0, 8)),
        speed=_clamp(b_center + speed_bias + rng.gauss(0, 10)),
        arm=_clamp(b_center + (8 if pos in ("C", "RF", "SS", "3B") else 0) + rng.gauss(0, 9)),
        fielding=_clamp(b_center + def_bias + rng.gauss(0, 8)),
        catching=_clamp(b_center + def_bias + rng.gauss(0, 8)),
        potential=b_pot,
        pos_aptitude=pos_apt,
    )

    if pos != "P" and not force_two_way:
        p_center = rng.uniform(20, 35)
        p_pot = _clamp(p_center + (rng.uniform(20, 42) if rng.random() < 0.05 else rng.uniform(0, 6)))
        vel = int(round(rng.uniform(132, 145)))
        pitches = {rng.choice(PITCH_TYPES[:4]): rng.randint(1, 2)}
        role_apt = {"SP": 25, "RP": 40, "CL": 20}
        stamina = _clamp(rng.uniform(25, 45))
    else:
        p_center = curr_center if pos == "P" else curr_center - 3
        p_pot = _clamp(max(p_center + 2, p_center + youth_upside))
        is_starter_type = force_two_way or rng.random() < 0.48
        vel_base = 141 + (p_center - 45) * 0.34 + (2.5 if not is_starter_type else 0.0) + (3.0 if is_foreign else 0.0)
        vel = max(133, min(165, int(round(vel_base + rng.gauss(0, 3.2)))))
        num_pitches = rng.randint(2, 4) if is_starter_type else rng.randint(2, 3)
        chosen_pitches = rng.sample(PITCH_TYPES, k=num_pitches)
        pitches = {}
        for idx, pt in enumerate(chosen_pitches):
            lv = max(1, min(7, int(round((p_center - 25) / 11.5 + rng.gauss(0.6 if idx == 0 else 0.0, 1.0)))))
            pitches[pt] = lv
        if is_starter_type:
            stamina = _clamp(p_center + 12 + rng.gauss(0, 7))
            role_apt = {"SP": _clamp(rng.uniform(78, 98)), "RP": _clamp(rng.uniform(45, 72)), "CL": _clamp(rng.uniform(35, 60))}
        else:
            stamina = _clamp(p_center - 14 + rng.gauss(0, 7), 22, 68)
            is_closer = p_center >= 64 and rng.random() < 0.32
            role_apt = {
                "SP": _clamp(rng.uniform(20, 48)),
                "RP": _clamp(rng.uniform(80, 98)),
                "CL": _clamp(rng.uniform(78, 98) if is_closer else rng.uniform(45, 78)),
            }

    pit_ratings = PitcherRatings(
        velocity=vel,
        control=_clamp((curr_center if (pos == "P" or force_two_way) else 30) + rng.gauss(0, 8)),
        stamina=stamina,
        pitches=pitches,
        potential=p_pot,
        role_aptitude=role_apt,
    )

    traits: List[str] = []
    pool_pos = PITCHER_TRAITS_POS if pos == "P" else BATTER_TRAITS_POS
    pool_neg = PITCHER_TRAITS_NEG if pos == "P" else BATTER_TRAITS_NEG
    skill_ref = pit_ratings.overall if pos == "P" else bat_ratings.overall
    if skill_ref >= 72:
        traits.extend(rng.sample(pool_pos, k=rng.randint(1, 3)))
    elif skill_ref >= 56 and rng.random() < 0.65:
        traits.extend(rng.sample(pool_pos, k=rng.randint(1, 2)))
    elif rng.random() < 0.25:
        traits.append(rng.choice(pool_pos))
    if rng.random() < 0.16:
        neg = rng.choice(pool_neg)
        if not ("ケガしにくい" in traits and "ガラス" in neg):
            traits.append(neg)
    if force_two_way:
        for extra in rng.sample(BATTER_TRAITS_POS[:6], k=1):
            if extra not in traits:
                traits.append(extra)

    pro_years = 1 if is_rookie else max(1, age - rng.randint(18, 22) + 1)
    fa_years = 0 if (is_rookie or is_foreign) else max(0, min(9, int((pro_years - 1) * (0.85 if skill_ref >= 58 else 0.45))))

    player = Player(
        id=pid,
        name=name,
        age=age,
        throws=throws,
        bats=bats,
        is_foreign=is_foreign,
        primary_pos=pos,
        sub_positions=sub_positions,
        is_two_way=force_two_way,
        two_way_progress=100 if force_two_way else (rng.randint(25, 55) if rng.random() < 0.08 else 0),
        growth_type=growth_type,
        traits=traits,
        bat_ratings=bat_ratings,
        pit_ratings=pit_ratings,
        condition=rng.choices([2, 3, 4, 5], weights=[15, 52, 25, 8])[0],
        morale=rng.randint(60, 88),
        popularity=_clamp(20 + (skill_ref - 40) * 1.1 + (20 if force_two_way else 0) + rng.randint(-8, 12)),
        pro_years=pro_years,
        fa_years=fa_years,
        fa_acquired=fa_years >= 8,
        is_rookie_eligible=is_rookie or (pro_years == 1 and age <= 25 and not is_foreign),
    )
    player.salary = estimate_salary_from_rating(player.overall_rating, age, is_foreign=is_foreign)

    if not is_rookie and not is_foreign and pro_years >= 3:
        active_seasons = max(1, pro_years - 2)
        if player.can_bat_regularly and player.bat_ratings.overall >= 54:
            pa_per_yr = int(max(80, min(610, (player.bat_ratings.overall - 40) * 14 + rng.randint(-40, 50))))
            tot_pa = active_seasons * pa_per_yr
            tot_ab = int(tot_pa * 0.88)
            avg_est = max(0.215, min(0.315, 0.195 + player.bat_ratings.contact * 0.00125))
            tot_h = int(tot_ab * avg_est)
            tot_hr = int(tot_ab * max(0.005, (player.bat_ratings.power - 30) * 0.00095))
            tot_2b = int(tot_h * 0.18)
            tot_3b = int(tot_h * 0.02)
            tot_bb = int(tot_pa * max(0.05, player.bat_ratings.eye * 0.0014))
            tot_so = int(tot_ab * max(0.11, 0.28 - player.bat_ratings.contact * 0.0015))
            tot_sb = int(active_seasons * max(0, (player.bat_ratings.speed - 52) * 0.45))
            player.career_bat_prior = SeasonBattingStats(
                g=min(active_seasons * 140, int(tot_pa / 3.9) + active_seasons * 10),
                pa=tot_pa,
                ab=tot_ab,
                h=tot_h,
                doubles=tot_2b,
                triples=tot_3b,
                hr=tot_hr,
                rbi=int(tot_hr * 2.4 + (tot_h - tot_hr) * 0.28),
                r=int(tot_h * 0.46 + tot_bb * 0.30),
                sb=tot_sb,
                cs=int(tot_sb * 0.30),
                bb=tot_bb,
                hbp=int(tot_pa * 0.01),
                so=tot_so,
                sf=int(tot_pa * 0.008),
                def_pos=player.primary_pos if not player.is_pitcher else "DH",
            )
            for m_val, m_key in [(1000, "1000安打"), (1500, "1500安打"), (2000, "2000安打")]:
                if tot_h >= m_val:
                    player.milestones_reached.append(m_key)
            for m_val, m_key in [(100, "100本塁打"), (200, "200本塁打"), (300, "300本塁打")]:
                if tot_hr >= m_val:
                    player.milestones_reached.append(m_key)

        if player.can_pitch_regularly and player.pit_ratings.overall >= 54:
            is_sp = player.pit_ratings.role_aptitude.get("SP", 50) >= 65
            if is_sp:
                ip_yr = max(45, min(185, int((player.pit_ratings.overall - 42) * 4.0 + rng.randint(-15, 20))))
                tot_ip = active_seasons * ip_yr
                era_est = max(2.10, min(4.60, 5.20 - player.pit_ratings.overall * 0.033))
                tot_w = int(tot_ip / 15.5 * (4.30 / era_est) * 0.92)
                tot_l = int(tot_ip / 18.0 * (era_est / 3.60))
                tot_g = max(active_seasons * 10, int(tot_ip / 6.1))
                tot_gs = int(tot_g * 0.92)
                tot_sv = 0
                tot_hld = 0
            else:
                g_yr = max(18, min(62, int((player.pit_ratings.overall - 40) * 1.4 + rng.randint(-5, 10))))
                tot_g = active_seasons * g_yr
                tot_gs = 0
                tot_ip = int(tot_g * 0.98)
                era_est = max(1.80, min(4.40, 5.00 - player.pit_ratings.overall * 0.034))
                is_cl = player.pit_ratings.role_aptitude.get("CL", 50) >= 78 and player.pit_ratings.overall >= 68
                tot_sv = int(tot_g * 0.52) if is_cl else int(tot_g * 0.04)
                tot_hld = int(tot_g * 0.08) if is_cl else int(tot_g * 0.36)
                tot_w = int(tot_g * 0.06)
                tot_l = int(tot_g * 0.06)

            ip_outs = tot_ip * 3
            bf = int(tot_ip * 4.15)
            er = int(tot_ip * era_est / 9.0)
            so = int(tot_ip * max(5.5, min(11.5, 4.0 + player.pit_ratings.breaking_rating * 0.075)) / 9.0)
            bb = int(tot_ip * max(1.6, min(4.8, 5.6 - player.pit_ratings.control * 0.042)) / 9.0)
            h_allowed = int(tot_ip * max(6.8, min(10.2, 11.2 - player.pit_ratings.overall * 0.045)) / 9.0)
            hr_allowed = int(tot_ip * 0.85 / 9.0)
            player.career_pit_prior = SeasonPitchingStats(
                g=tot_g,
                gs=tot_gs,
                w=tot_w,
                l=tot_l,
                sv=tot_sv,
                hld=tot_hld,
                qs=int(tot_gs * 0.55),
                ip_outs=ip_outs,
                bf=bf,
                h=h_allowed,
                hr=hr_allowed,
                bb=bb,
                so=so,
                r=int(er * 1.08),
                er=er,
            )
            for m_val, m_key in [(100, "100勝"), (150, "150勝"), (200, "200勝")]:
                if tot_w >= m_val:
                    player.milestones_reached.append(m_key)
            for m_val, m_key in [(100, "100セーブ"), (200, "200セーブ"), (250, "250セーブ")]:
                if tot_sv >= m_val:
                    player.milestones_reached.append(m_key)

    return player


def make_sponsor_from_preset(preset: Dict[str, Any]) -> SponsorContract:
    return SponsorContract(
        id=preset["id"],
        name=preset["name"],
        style=preset["style"],
        base_pay=preset["base_pay"],
        condition_type=preset["condition_type"],
        condition_target=preset["condition_target"],
        bonus_pay=preset["bonus_pay"],
        description=preset["description"],
        min_hometown_lv=preset["min_hometown_lv"],
    )


def assign_initial_owner_goal(team: Team) -> OwnerGoal:
    if team.tier == "名門":
        return OwnerGoal(
            title="リーグ優勝の奪還",
            goal_type="rank",
            target_value=1,
            reward_funds=80000,
            description="名門の誇りにかけ、リーグ1位通過を達成せよ（達成報酬 +8億円）。",
        )
    if team.tier == "中堅":
        return OwnerGoal(
            title="Aクラス（3位以内）進出",
            goal_type="rank",
            target_value=3,
            reward_funds=55000,
            description="クライマックスシリーズ進出圏内の3位以内を確保せよ（達成報酬 +5.5億円）。",
        )
    return OwnerGoal(
        title="球団経営の黒字化＆最下位脱出準備",
        goal_type="profit",
        target_value=1,
        reward_funds=45000,
        description="年間収支の黒字（+1万円以上）を達成し経営基盤を立て直せ（達成報酬 +4.5億円）。",
    )


def generate_draft_pool(state: LeagueState, rng: random.Random, count: int = 84) -> List[DraftProspect]:
    pool: List[DraftProspect] = []
    positions = (
        ["P"] * 38
        + ["C"] * 7
        + ["1B"] * 6
        + ["2B"] * 6
        + ["3B"] * 6
        + ["SS"] * 7
        + ["LF"] * 4
        + ["CF"] * 5
        + ["RF"] * 5
    )
    rng.shuffle(positions)
    while len(positions) < count:
        positions.append(rng.choice(["P", "C", "SS", "CF", "3B"]))

    for idx in range(count):
        pos = positions[idx]
        origin = rng.choices(["高校生", "大学生", "社会人"], weights=[42, 38, 20])[0]
        if origin == "高校生":
            age = 18
            base = rng.gauss(43, 8.5)
        elif origin == "大学生":
            age = 22
            base = rng.gauss(52, 7.5)
        else:
            age = rng.randint(23, 25)
            base = rng.gauss(55, 6.5)

        force_tw = idx == 0 and rng.random() < 0.75
        if idx < 6:
            base += rng.uniform(11, 18)

        p = generate_player(
            rng,
            pid=state.alloc_id("D"),
            pos=pos,
            age=age,
            base_skill=base,
            is_foreign=False,
            force_two_way=force_tw,
            is_rookie=True,
        )
        p.draft_info = f"{state.year}年ドラフト候補 ({origin})"
        true_pot = p.pit_ratings.potential if p.is_pitcher else p.bat_ratings.potential
        noisy_ovr = _clamp(p.overall_rating + rng.randint(-14, 14))
        noisy_pot = _clamp(true_pot + rng.randint(-16, 16))
        if force_tw:
            comment = "投打双方で超高校級・大学級の才能を秘める二刀流の逸材"
        elif true_pot >= 85:
            comment = "将来の球界を代表するタイトルホルダー候補"
        elif p.overall_rating >= 62:
            comment = "開幕1軍ローテ・スタメンを狙える即戦力候補"
        elif true_pot >= 74:
            comment = "粗削りながら素材抜群、育成ラボ次第で大化けの予感"
        else:
            comment = "堅実な基礎能力を持つ層厚補強向けの好素材"

        pool.append(
            DraftProspect(
                player=p,
                origin=origin,
                scouted_level=1,
                noisy_overall=noisy_ovr,
                noisy_potential=noisy_pot,
                comment=comment,
            )
        )

    pool.sort(
        key=lambda pr: -(
            pr.player.overall_rating * 0.55
            + (pr.player.pit_ratings.potential if pr.player.is_pitcher else pr.player.bat_ratings.potential) * 0.45
        )
    )
    return pool


def generate_foreign_market(state: LeagueState, rng: random.Random, count: int = 12) -> List[Player]:
    market: List[Player] = []
    for i in range(count):
        pos = "P" if i < 6 else rng.choice(["1B", "3B", "LF", "RF", "C"])
        age = rng.randint(26, 33)
        base = rng.uniform(58, 74)
        p = generate_player(rng, state.alloc_id("F"), pos, age, base, is_foreign=True)
        p.draft_info = "海外スカウト発掘助っ人"
        market.append(p)
    return market


def _berger_rounds(team_ids: List[str]) -> List[List[Tuple[str, str]]]:
    ids = list(team_ids)
    n = len(ids)
    rounds: List[List[Tuple[str, str]]] = []
    fixed = ids[0]
    rotating = ids[1:]
    for r in range(n - 1):
        cur = [fixed] + rotating
        pairs: List[Tuple[str, str]] = []
        for i in range(n // 2):
            a = cur[i]
            b = cur[n - 1 - i]
            if (r + i) % 2 == 0:
                pairs.append((a, b))
            else:
                pairs.append((b, a))
        rounds.append(pairs)
        rotating = [rotating[-1]] + rotating[:-1]
    return rounds


def generate_season_schedule(year: int, central_ids: List[str], pacific_ids: List[str], rng: random.Random) -> List[CardSchedule]:
    """
    Build 48 cards = 143 games per team:
    - Cards 0..17 (18 x 3g = 54g): Intra-league
    - Cards 18..23 (6 x 3g = 18g): Interleague
    - Cards 24..46 (23 x 3g = 69g): Intra-league
    - Card 47 (1 x 2g = 2g): Final 2-game intra-league card
    """
    c_list = list(central_ids)
    p_list = list(pacific_ids)
    rng.shuffle(c_list)
    rng.shuffle(p_list)

    c_base = _berger_rounds(c_list)
    p_base = _berger_rounds(p_list)

    intra_rounds: List[List[Tuple[str, str]]] = []
    cycle = 0
    while len(intra_rounds) < 42:
        flip = (cycle % 2 == 1)
        for r_idx in range(5):
            if len(intra_rounds) >= 42:
                break
            c_pairs = [(b, a) if flip else (a, b) for (a, b) in c_base[r_idx]]
            p_pairs = [(b, a) if flip else (a, b) for (a, b) in p_base[r_idx]]
            intra_rounds.append(c_pairs + p_pairs)
        cycle += 1

    inter_rounds: List[List[Tuple[str, str]]] = []
    for shift in range(6):
        pairs: List[Tuple[str, str]] = []
        c_home = (shift % 2 == 0)
        for i in range(6):
            c_id = c_list[i]
            p_id = p_list[(i + shift) % 6]
            pairs.append((c_id, p_id) if c_home else (p_id, c_id))
        inter_rounds.append(pairs)

    all_card_specs: List[Tuple[bool, int, List[Tuple[str, str]]]] = []
    for idx in range(18):
        all_card_specs.append((False, 3, intra_rounds[idx]))
    for idx in range(6):
        all_card_specs.append((True, 3, inter_rounds[idx]))
    for idx in range(18, 41):
        all_card_specs.append((False, 3, intra_rounds[idx]))
    all_card_specs.append((False, 2, intra_rounds[41]))

    start_dt = datetime.date(year, 3, 28)
    cur_dt = start_dt
    cards: List[CardSchedule] = []

    for c_idx, (is_inter, g_cnt, matchups) in enumerate(all_card_specs):
        dates = []
        for _ in range(g_cnt):
            dates.append(f"{cur_dt.month}月{cur_dt.day}日")
            cur_dt += datetime.timedelta(days=1)
        cur_dt += datetime.timedelta(days=3 if c_idx == 28 else 1)
        cards.append(
            CardSchedule(
                card_index=c_idx,
                dates=dates,
                is_interleague=is_inter,
                games_count=g_cnt,
                matchups=matchups,
            )
        )
    return cards


def create_new_league(player_team_id: str = "C6", start_year: int = 2027, seed: Optional[int] = None) -> LeagueState:
    rng = random.Random(seed)
    state = LeagueState(
        year=start_year,
        phase="regular",
        offseason_step="",
        current_card_idx=0,
        current_date="3月28日",
        player_team_id=player_team_id,
    )

    roster_template = (
        ["P"] * 21
        + ["C"] * 4
        + ["1B"] * 3
        + ["2B"] * 3
        + ["3B"] * 3
        + ["SS"] * 2
        + ["LF"] * 3
        + ["CF"] * 3
        + ["RF"] * 2
    )

    for preset in CLUB_PRESETS:
        tid = preset["id"]
        bias = preset["power_bias"]
        ballpark = Ballpark(
            name=preset["park_name"],
            park_factor=preset["park_factor"],
            ticket_price=3800 if preset["tier"] == "名門" else (3400 if preset["tier"] == "中堅" else 2900),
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
            coach_level=3 if preset["tier"] == "名門" else (2 if preset["tier"] == "中堅" else 1),
            scout_level=3 if preset["tier"] == "名門" else (2 if preset["tier"] == "中堅" else 1),
            ballpark=ballpark,
        )

        for idx, pos in enumerate(roster_template):
            is_foreign = idx in (0, 22)
            force_tw = (tid == "P4" and idx == 1) or (tid == player_team_id and idx == 2)
            if is_foreign:
                age = rng.randint(27, 32)
                skill = 65 + bias * 0.6
            elif idx in (1, 2, 21, 23, 27, 32, 39):
                age = rng.randint(24, 33)
                skill = 64 + bias * 0.8
            elif idx % 4 == 0:
                age = rng.randint(19, 23)
                skill = 45 + bias * 0.5
            else:
                age = rng.randint(22, 36)
                skill = 54 + bias * 0.6

            p = generate_player(
                rng,
                pid=state.alloc_id("P"),
                pos=pos,
                age=age,
                base_skill=skill,
                is_foreign=is_foreign,
                force_two_way=force_tw,
            )
            p.draft_info = "海外獲得" if is_foreign else f"{start_year - p.pro_years + 1}年入団"
            team.players.append(p)

        if tid in (player_team_id, "C1", "C2", "P1"):
            vet_batters = [p for p in team.players if not p.is_pitcher and p.age >= 32]
            if vet_batters:
                vb = max(vet_batters, key=lambda x: x.bat_ratings.overall)
                vb.career_bat_prior.h = 1978
                vb.milestones_reached = [m for m in vb.milestones_reached if m != "2000安打"]
                for m in ("1000安打", "1500安打"):
                    if m not in vb.milestones_reached:
                        vb.milestones_reached.append(m)

        sp_preset = (
            SPONSOR_CATALOG[3]
            if ballpark.hometown_level >= 3
            else (SPONSOR_CATALOG[2] if preset["tier"] == "中堅" else SPONSOR_CATALOG[0])
        )
        team.sponsor = make_sponsor_from_preset(sp_preset)
        team.owner_goal = assign_initial_owner_goal(team)

        bcast = 90000 if preset["tier"] == "名門" else (65000 if preset["tier"] == "中堅" else 45000)
        team.funds += team.sponsor.base_pay + bcast
        team.ledger.sponsor_rev += team.sponsor.base_pay
        team.ledger.broadcast_rev += bcast

        state.teams[tid] = team

    central_ids = [t.id for t in state.teams.values() if t.league == "セントラル"]
    pacific_ids = [t.id for t in state.teams.values() if t.league == "パシフィック"]
    state.cards = generate_season_schedule(start_year, central_ids, pacific_ids, rng)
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
