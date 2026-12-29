from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Tuple


ALL_POSITIONS = ["P", "C", "1B", "2B", "3B", "SS", "LF", "CF", "RF", "DH"]
FIELD_POSITIONS = ["C", "1B", "2B", "3B", "SS", "LF", "CF", "RF"]
PITCH_TYPES = ["スライダー", "フォーク", "カーブ", "カットボール", "シンカー", "チェンジアップ", "シュート", "ツーシーム"]

FACILITY_DEFS: Dict[str, Dict[str, Any]] = {
    "capacity": {
        "name": "スタジアム増築",
        "icon": "🏟️",
        "desc": "観客席を増設し最大収容人数を引き上げます。",
        "values": [25000, 31000, 37000, 43000, 50000],
        "costs": [0, 80000, 140000, 220000, 320000],  # 万円
        "unit": "人",
    },
    "concourse": {
        "name": "飲食・グッズコンコース",
        "icon": "🍔",
        "desc": "グルメ街と大型ショップを整備し観客1人あたり客単価を向上させます。",
        "values": [1200, 1650, 2150, 2650, 3200],
        "costs": [0, 45000, 85000, 135000, 200000],
        "unit": "円/人",
    },
    "vision": {
        "name": "大型ビジョン・演出設備",
        "icon": "✨",
        "desc": "音響・照明・リボンビジョンを強化し集客補正とファン増加率を高めます。",
        "values": [0, 6, 12, 18, 24],
        "costs": [0, 35000, 65000, 105000, 160000],
        "unit": "%集客UP",
    },
    "lab": {
        "name": "育成・バイオメカニクスラボ",
        "icon": "🧬",
        "desc": "最新動作解析機器を導入し選手成長速度・覚醒率・二刀流成功率を引き上げます。",
        "values": [0, 10, 20, 30, 40],
        "costs": [0, 50000, 95000, 150000, 220000],
        "unit": "%成長UP",
    },
    "medical": {
        "name": "メディカル＆リハビリ施設",
        "icon": "🏥",
        "desc": "専門医療チームと酸素カプセルを備え怪我発生率軽減と早期復帰を実現します。",
        "values": [0, 12, 23, 34, 45],
        "costs": [0, 40000, 75000, 120000, 180000],
        "unit": "%怪我減",
    },
    "hometown": {
        "name": "ホームタウン駅前・商業開発",
        "icon": "🏙️",
        "desc": "球団主導の街づくりで毎年の基礎ファン人口を恒久増加させ大型スポンサーを解放します。",
        "values": [1, 2, 3, 4, 5],
        "costs": [0, 60000, 110000, 180000, 280000],
        "unit": "開発Lv",
    },
}

TRAINING_OPTIONS_BATTER = [
    ("バランス", "全能力を満遍なく鍛える標準メニュー"),
    ("ミート強化", "コンタクト率・打率向上に特化"),
    ("長打・パワー改造", "本塁打・長打力を重点強化"),
    ("選球眼・出塁", "四球率向上・三振削減を強化"),
    ("走塁・スピード", "走力・盗塁技術を重点強化"),
    ("守備・送球鍛錬", "守備範囲・肩・捕球安定感を強化"),
    ("二刀流挑戦", "投手練習を並行し二刀流適性を開花させる"),
]

TRAINING_OPTIONS_PITCHER = [
    ("バランス", "球威・制球・変化球を総合強化"),
    ("球速アップ", "ストレートの最高球速・出力を強化"),
    ("制球・コマンド", "与四球削減・コーナーワークを強化"),
    ("変化球磨き", "持ち球のキレ向上と新球種習得に挑戦"),
    ("スタミナ強化", "先発完投能力・連投耐性を強化"),
    ("二刀流挑戦", "打撃練習を並行し二刀流適性を開花させる"),
]


def rating_to_rank(val: float) -> str:
    if val >= 90:
        return "S"
    if val >= 80:
        return "A"
    if val >= 70:
        return "B"
    if val >= 60:
        return "C"
    if val >= 50:
        return "D"
    if val >= 40:
        return "E"
    if val >= 30:
        return "F"
    return "G"


def velocity_to_rank(vel: int) -> str:
    scaled = max(1, min(99, int((vel - 130) * 2.5 + 25)))
    return rating_to_rank(scaled)


def format_money(man_yen: int) -> str:
    sign = "-" if man_yen < 0 else ""
    v = abs(int(man_yen))
    oku = v // 10000
    man = v % 10000
    if oku > 0 and man > 0:
        return f"{sign}{oku}億{man:,}万円"
    if oku > 0:
        return f"{sign}{oku}億円"
    return f"{sign}{man:,}万円"


def format_ip(ip_outs: int) -> str:
    return f"{ip_outs // 3}.{ip_outs % 3}"


POS_ADJ_PER_600PA = {
    "C": 12.5,
    "SS": 7.5,
    "2B": 2.5,
    "3B": 2.5,
    "CF": 2.5,
    "LF": -7.5,
    "RF": -7.5,
    "1B": -12.5,
    "DH": -17.5,
    "P": 0.0,
}


@dataclass
class BatterRatings:
    contact: int = 45
    power: int = 45
    eye: int = 45
    speed: int = 45
    arm: int = 45
    fielding: int = 45
    catching: int = 45
    potential: int = 60
    pos_aptitude: Dict[str, int] = field(default_factory=dict)

    @property
    def overall(self) -> int:
        val = (
            self.contact * 0.26
            + self.power * 0.26
            + self.eye * 0.14
            + self.speed * 0.12
            + self.fielding * 0.12
            + self.arm * 0.05
            + self.catching * 0.05
        )
        return max(1, min(99, int(round(val))))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "BatterRatings":
        return cls(**d)


@dataclass
class PitcherRatings:
    velocity: int = 144
    control: int = 45
    stamina: int = 45
    pitches: Dict[str, int] = field(default_factory=dict)
    potential: int = 60
    role_aptitude: Dict[str, int] = field(default_factory=lambda: {"SP": 70, "RP": 70, "CL": 50})

    @property
    def breaking_total(self) -> int:
        return sum(self.pitches.values())

    @property
    def breaking_rating(self) -> int:
        tot = self.pitches_total()
        best = max(self.pitches.values()) if self.pitches else 0
        val = 18 + tot * 4.5 + best * 3.5
        return max(1, min(99, int(round(val))))

    def pitches_total(self) -> int:
        return sum(self.pitches.values())

    @property
    def velocity_rating(self) -> int:
        return max(1, min(99, int(round((self.velocity - 130) * 2.4 + 22))))

    @property
    def overall(self) -> int:
        is_starter = self.role_aptitude.get("SP", 50) >= self.role_aptitude.get("RP", 50)
        if is_starter:
            val = (
                self.velocity_rating * 0.25
                + self.control * 0.28
                + self.breaking_rating * 0.27
                + self.stamina * 0.20
            )
        else:
            val = (
                self.velocity_rating * 0.31
                + self.control * 0.29
                + self.breaking_rating * 0.32
                + self.stamina * 0.08
            )
        return max(1, min(99, int(round(val))))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PitcherRatings":
        return cls(**d)


@dataclass
class SeasonBattingStats:
    g: int = 0
    pa: int = 0
    ab: int = 0
    h: int = 0
    doubles: int = 0
    triples: int = 0
    hr: int = 0
    rbi: int = 0
    r: int = 0
    sb: int = 0
    cs: int = 0
    bb: int = 0
    hbp: int = 0
    so: int = 0
    sf: int = 0
    sh: int = 0
    gdp: int = 0
    def_innings: int = 0
    def_pos: str = "DH"
    fielding_runs_raw: float = 0.0

    @property
    def singles(self) -> int:
        return max(0, self.h - self.doubles - self.triples - self.hr)

    @property
    def tb(self) -> int:
        return self.singles + 2 * self.doubles + 3 * self.triples + 4 * self.hr

    @property
    def avg(self) -> float:
        return self.h / self.ab if self.ab > 0 else 0.0

    @property
    def obp(self) -> float:
        denom = self.ab + self.bb + self.hbp + self.sf
        return (self.h + self.bb + self.hbp) / denom if denom > 0 else 0.0

    @property
    def slg(self) -> float:
        return self.tb / self.ab if self.ab > 0 else 0.0

    @property
    def ops(self) -> float:
        return self.obp + self.slg

    @property
    def iso(self) -> float:
        return max(0.0, self.slg - self.avg)

    @property
    def babip(self) -> float:
        denom = self.ab - self.so - self.hr + self.sf
        return (self.h - self.hr) / denom if denom > 0 else 0.0

    @property
    def bb_pct(self) -> float:
        return (self.bb / self.pa * 100.0) if self.pa > 0 else 0.0

    @property
    def k_pct(self) -> float:
        return (self.so / self.pa * 100.0) if self.pa > 0 else 0.0

    @property
    def woba(self) -> float:
        denom = self.ab + self.bb + self.sf + self.hbp
        if denom <= 0:
            return 0.0
        num = (
            0.69 * self.bb
            + 0.72 * self.hbp
            + 0.89 * self.singles
            + 1.27 * self.doubles
            + 1.62 * self.triples
            + 2.10 * self.hr
        )
        return num / denom

    def calc_wrc_plus(self, lg_woba: float = 0.315, lg_r_pa: float = 0.110) -> int:
        if self.pa <= 0:
            return 0
        val = (((self.woba - lg_woba) / 1.20) + lg_r_pa) / max(0.01, lg_r_pa) * 100.0
        return int(round(val))

    @property
    def wrc_plus(self) -> int:
        return self.calc_wrc_plus()

    @property
    def uzr(self) -> float:
        return round(self.fielding_runs_raw, 1)

    @property
    def war(self) -> float:
        if self.pa <= 0 and self.def_innings <= 0:
            return 0.0
        wraa = ((self.woba - 0.315) / 1.20) * self.pa
        bsr = self.sb * 0.20 - self.cs * 0.42
        pos_adj = POS_ADJ_PER_600PA.get(self.def_pos, 0.0) * (self.pa / 600.0)
        rep = 20.0 * (self.pa / 600.0)
        runs = wraa + bsr + self.fielding_runs_raw + pos_adj + rep
        return round(runs / 10.0, 1)

    def merge(self, other: "SeasonBattingStats") -> "SeasonBattingStats":
        return SeasonBattingStats(
            g=self.g + other.g,
            pa=self.pa + other.pa,
            ab=self.ab + other.ab,
            h=self.h + other.h,
            doubles=self.doubles + other.doubles,
            triples=self.triples + other.triples,
            hr=self.hr + other.hr,
            rbi=self.rbi + other.rbi,
            r=self.r + other.r,
            sb=self.sb + other.sb,
            cs=self.cs + other.cs,
            bb=self.bb + other.bb,
            hbp=self.hbp + other.hbp,
            so=self.so + other.so,
            sf=self.sf + other.sf,
            sh=self.sh + other.sh,
            gdp=self.gdp + other.gdp,
            def_innings=self.def_innings + other.def_innings,
            def_pos=other.def_pos if other.pa >= self.pa else self.def_pos,
            fielding_runs_raw=self.fielding_runs_raw + other.fielding_runs_raw,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SeasonBattingStats":
        return cls(**d)


@dataclass
class SeasonPitchingStats:
    g: int = 0
    gs: int = 0
    w: int = 0
    l: int = 0
    sv: int = 0
    hld: int = 0
    qs: int = 0
    cg: int = 0
    sho: int = 0
    ip_outs: int = 0
    bf: int = 0
    h: int = 0
    hr: int = 0
    bb: int = 0
    hbp: int = 0
    so: int = 0
    r: int = 0
    er: int = 0

    @property
    def ip(self) -> float:
        return self.ip_outs / 3.0

    @property
    def ip_str(self) -> str:
        return format_ip(self.ip_outs)

    @property
    def era(self) -> float:
        return (self.er * 9.0 / self.ip) if self.ip_outs > 0 else 0.0

    @property
    def whip(self) -> float:
        return ((self.bb + self.h) / self.ip) if self.ip_outs > 0 else 0.0

    @property
    def k9(self) -> float:
        return (self.so * 9.0 / self.ip) if self.ip_outs > 0 else 0.0

    @property
    def bb9(self) -> float:
        return (self.bb * 9.0 / self.ip) if self.ip_outs > 0 else 0.0

    @property
    def k_bb_pct(self) -> float:
        return ((self.so - self.bb) / self.bf * 100.0) if self.bf > 0 else 0.0

    @property
    def qs_pct(self) -> float:
        return (self.qs / self.gs * 100.0) if self.gs > 0 else 0.0

    @property
    def fip(self) -> float:
        if self.ip_outs <= 0:
            return 0.0
        val = (13.0 * self.hr + 3.0 * (self.bb + self.hbp) - 2.0 * self.so) / self.ip + 3.10
        return max(0.0, val)

    @property
    def war(self) -> float:
        if self.ip_outs <= 0:
            return 0.0
        rep_fip = 4.55 if self.gs >= max(1, self.g // 2) else 4.35
        runs_above_rep = ((rep_fip - self.fip) / 9.0) * self.ip
        leverage = 1.15 if (self.sv + self.hld) >= 15 and self.gs == 0 else 1.0
        return round((runs_above_rep * leverage) / 9.5, 1)

    def merge(self, other: "SeasonPitchingStats") -> "SeasonPitchingStats":
        return SeasonPitchingStats(
            g=self.g + other.g,
            gs=self.gs + other.gs,
            w=self.w + other.w,
            l=self.l + other.l,
            sv=self.sv + other.sv,
            hld=self.hld + other.hld,
            qs=self.qs + other.qs,
            cg=self.cg + other.cg,
            sho=self.sho + other.sho,
            ip_outs=self.ip_outs + other.ip_outs,
            bf=self.bf + other.bf,
            h=self.h + other.h,
            hr=self.hr + other.hr,
            bb=self.bb + other.bb,
            hbp=self.hbp + other.hbp,
            so=self.so + other.so,
            r=self.r + other.r,
            er=self.er + other.er,
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SeasonPitchingStats":
        return cls(**d)


@dataclass
class YearlyRecord:
    year: int
    team_id: str
    team_abbr: str
    age: int
    salary: int
    bat: SeasonBattingStats
    pit: SeasonPitchingStats
    awards: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "year": self.year,
            "team_id": self.team_id,
            "team_abbr": self.team_abbr,
            "age": self.age,
            "salary": self.salary,
            "bat": self.bat.to_dict(),
            "pit": self.pit.to_dict(),
            "awards": list(self.awards),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "YearlyRecord":
        return cls(
            year=d["year"],
            team_id=d["team_id"],
            team_abbr=d["team_abbr"],
            age=d["age"],
            salary=d["salary"],
            bat=SeasonBattingStats.from_dict(d["bat"]),
            pit=SeasonPitchingStats.from_dict(d["pit"]),
            awards=list(d.get("awards", [])),
        )


@dataclass
class Player:
    id: str
    name: str
    age: int
    throws: str  # "右" or "左"
    bats: str  # "右", "左", "両"
    is_foreign: bool
    primary_pos: str  # "P", "C", "1B", "2B", "3B", "SS", "LF", "CF", "RF"
    sub_positions: List[str] = field(default_factory=list)
    is_two_way: bool = False
    two_way_progress: int = 0
    growth_type: str = "普通"  # "早熟", "普通", "晩成", "持続"
    traits: List[str] = field(default_factory=list)
    bat_ratings: BatterRatings = field(default_factory=BatterRatings)
    pit_ratings: PitcherRatings = field(default_factory=PitcherRatings)
    fatigue: int = 0
    rest_days_needed: int = 0
    condition: int = 3  # 1..5
    injury_days: int = 0
    injury_name: str = ""
    morale: int = 70
    popularity: int = 35
    training_focus: str = "バランス"
    awakened: bool = False
    salary: int = 1200  # 万円
    contract_years: int = 1
    fa_years: int = 0
    fa_acquired: bool = False
    is_rookie_eligible: bool = False
    pro_years: int = 1
    squad: str = "1軍"  # "1軍" or "2軍"
    draft_info: str = ""
    current_bat: SeasonBattingStats = field(default_factory=SeasonBattingStats)
    current_pit: SeasonPitchingStats = field(default_factory=SeasonPitchingStats)
    career_bat_prior: SeasonBattingStats = field(default_factory=SeasonBattingStats)
    career_pit_prior: SeasonPitchingStats = field(default_factory=SeasonPitchingStats)
    career_history: List[YearlyRecord] = field(default_factory=list)
    awards: List[str] = field(default_factory=list)
    milestones_reached: List[str] = field(default_factory=list)

    @property
    def is_pitcher(self) -> bool:
        return self.primary_pos == "P"

    @property
    def can_bat_regularly(self) -> bool:
        return (not self.is_pitcher) or self.is_two_way

    @property
    def can_pitch_regularly(self) -> bool:
        return self.is_pitcher or self.is_two_way

    @property
    def overall_rating(self) -> int:
        if self.is_two_way:
            return max(
                1,
                min(
                    99,
                    int(
                        round(
                            max(self.bat_ratings.overall, self.pit_ratings.overall)
                            + min(self.bat_ratings.overall, self.pit_ratings.overall) * 0.14
                        )
                    ),
                ),
            )
        return self.pit_ratings.overall if self.is_pitcher else self.bat_ratings.overall

    @property
    def total_war(self) -> float:
        if self.is_two_way:
            return round(self.current_bat.war + self.current_pit.war, 1)
        if self.is_pitcher:
            return round(self.current_pit.war + (self.current_bat.war if self.current_bat.pa >= 30 else 0.0), 1)
        return round(self.current_bat.war + (self.current_pit.war if self.current_pit.ip_outs > 0 else 0.0), 1)

    @property
    def career_bat_total(self) -> SeasonBattingStats:
        res = self.career_bat_prior
        for rec in self.career_history:
            res = res.merge(rec.bat)
        res = res.merge(self.current_bat)
        return res

    @property
    def career_pit_total(self) -> SeasonPitchingStats:
        res = self.career_pit_prior
        for rec in self.career_history:
            res = res.merge(rec.pit)
        res = res.merge(self.current_pit)
        return res

    @property
    def career_war_total(self) -> float:
        return round(self.career_bat_total.war + self.career_pit_total.war, 1)

    @property
    def condition_label(self) -> str:
        if self.injury_days > 0:
            return f"怪我({self.injury_days}日)"
        return {5: "絶好調", 4: "好調", 3: "普通", 2: "不調", 1: "絶不調"}.get(self.condition, "普通")

    @property
    def pos_label(self) -> str:
        if self.is_two_way:
            sec = self.sub_positions[0] if self.sub_positions else "DH"
            return f"二刀流(P/{sec})" if self.is_pitcher else f"二刀流({self.primary_pos}/P)"
        return self.primary_pos

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "age": self.age,
            "throws": self.throws,
            "bats": self.bats,
            "is_foreign": self.is_foreign,
            "primary_pos": self.primary_pos,
            "sub_positions": list(self.sub_positions),
            "is_two_way": self.is_two_way,
            "two_way_progress": self.two_way_progress,
            "growth_type": self.growth_type,
            "traits": list(self.traits),
            "bat_ratings": self.bat_ratings.to_dict(),
            "pit_ratings": self.pit_ratings.to_dict(),
            "fatigue": self.fatigue,
            "rest_days_needed": self.rest_days_needed,
            "condition": self.condition,
            "injury_days": self.injury_days,
            "injury_name": self.injury_name,
            "morale": self.morale,
            "popularity": self.popularity,
            "training_focus": self.training_focus,
            "awakened": self.awakened,
            "salary": self.salary,
            "contract_years": self.contract_years,
            "fa_years": self.fa_years,
            "fa_acquired": self.fa_acquired,
            "is_rookie_eligible": self.is_rookie_eligible,
            "pro_years": self.pro_years,
            "squad": self.squad,
            "draft_info": self.draft_info,
            "current_bat": self.current_bat.to_dict(),
            "current_pit": self.current_pit.to_dict(),
            "career_bat_prior": self.career_bat_prior.to_dict(),
            "career_pit_prior": self.career_pit_prior.to_dict(),
            "career_history": [r.to_dict() for r in self.career_history],
            "awards": list(self.awards),
            "milestones_reached": list(self.milestones_reached),
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Player":
        return cls(
            id=d["id"],
            name=d["name"],
            age=d["age"],
            throws=d["throws"],
            bats=d["bats"],
            is_foreign=d["is_foreign"],
            primary_pos=d["primary_pos"],
            sub_positions=list(d.get("sub_positions", [])),
            is_two_way=d.get("is_two_way", False),
            two_way_progress=d.get("two_way_progress", 0),
            growth_type=d.get("growth_type", "普通"),
            traits=list(d.get("traits", [])),
            bat_ratings=BatterRatings.from_dict(d["bat_ratings"]),
            pit_ratings=PitcherRatings.from_dict(d["pit_ratings"]),
            fatigue=d.get("fatigue", 0),
            rest_days_needed=d.get("rest_days_needed", 0),
            condition=d.get("condition", 3),
            injury_days=d.get("injury_days", 0),
            injury_name=d.get("injury_name", ""),
            morale=d.get("morale", 70),
            popularity=d.get("popularity", 35),
            training_focus=d.get("training_focus", "バランス"),
            awakened=d.get("awakened", False),
            salary=d.get("salary", 1200),
            contract_years=d.get("contract_years", 1),
            fa_years=d.get("fa_years", 0),
            fa_acquired=d.get("fa_acquired", False),
            is_rookie_eligible=d.get("is_rookie_eligible", False),
            pro_years=d.get("pro_years", 1),
            squad=d.get("squad", "1軍"),
            draft_info=d.get("draft_info", ""),
            current_bat=SeasonBattingStats.from_dict(d.get("current_bat", {})),
            current_pit=SeasonPitchingStats.from_dict(d.get("current_pit", {})),
            career_bat_prior=SeasonBattingStats.from_dict(d.get("career_bat_prior", {})),
            career_pit_prior=SeasonPitchingStats.from_dict(d.get("career_pit_prior", {})),
            career_history=[YearlyRecord.from_dict(r) for r in d.get("career_history", [])],
            awards=list(d.get("awards", [])),
            milestones_reached=list(d.get("milestones_reached", [])),
        )


@dataclass
class Ballpark:
    name: str
    park_factor: float = 1.00
    ticket_price: int = 3500
    levels: Dict[str, int] = field(
        default_factory=lambda: {
            "capacity": 1,
            "concourse": 1,
            "vision": 1,
            "lab": 1,
            "medical": 1,
            "hometown": 1,
        }
    )
    promotions_used: List[str] = field(default_factory=list)

    @property
    def capacity(self) -> int:
        lv = max(1, min(5, self.levels.get("capacity", 1)))
        return FACILITY_DEFS["capacity"]["values"][lv - 1]

    @property
    def merch_spend_per_fan(self) -> int:
        lv = max(1, min(5, self.levels.get("concourse", 1)))
        return FACILITY_DEFS["concourse"]["values"][lv - 1]

    @property
    def vision_bonus(self) -> float:
        lv = max(1, min(5, self.levels.get("vision", 1)))
        return 1.0 + FACILITY_DEFS["vision"]["values"][lv - 1] / 100.0

    @property
    def lab_bonus(self) -> float:
        lv = max(1, min(5, self.levels.get("lab", 1)))
        return 1.0 + FACILITY_DEFS["lab"]["values"][lv - 1] / 100.0

    @property
    def medical_injury_mult(self) -> float:
        lv = max(1, min(5, self.levels.get("medical", 1)))
        return 1.0 - FACILITY_DEFS["medical"]["values"][lv - 1] / 100.0

    @property
    def hometown_level(self) -> int:
        return max(1, min(5, self.levels.get("hometown", 1)))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Ballpark":
        return cls(**d)


@dataclass
class SponsorContract:
    id: str
    name: str
    style: str
    base_pay: int  # 万円
    condition_type: str  # "rank", "attendance", "wins", "fan_growth"
    condition_target: int
    bonus_pay: int  # 万円
    description: str
    min_hometown_lv: int = 1
    achieved: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "SponsorContract":
        return cls(**d)


@dataclass
class OwnerGoal:
    title: str
    goal_type: str  # "profit", "attendance", "rank", "wins"
    target_value: int
    reward_funds: int  # 万円
    description: str
    status: str = "進行中"  # "進行中", "達成", "未達"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "OwnerGoal":
        return cls(**d)


@dataclass
class FinanceLedger:
    ticket_rev: int = 0
    merch_rev: int = 0
    broadcast_rev: int = 0
    sponsor_rev: int = 0
    postseason_rev: int = 0
    owner_support: int = 0
    other_rev: int = 0
    payroll_exp: int = 0
    stadium_maint_exp: int = 0
    staff_scout_exp: int = 0
    facility_invest_exp: int = 0
    signing_trade_exp: int = 0
    promo_exp: int = 0

    @property
    def total_revenue(self) -> int:
        return (
            self.ticket_rev
            + self.merch_rev
            + self.broadcast_rev
            + self.sponsor_rev
            + self.postseason_rev
            + self.owner_support
            + self.other_rev
        )

    @property
    def total_expense(self) -> int:
        return (
            self.payroll_exp
            + self.stadium_maint_exp
            + self.staff_scout_exp
            + self.facility_invest_exp
            + self.signing_trade_exp
            + self.promo_exp
        )

    @property
    def net_profit(self) -> int:
        return self.total_revenue - self.total_expense

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "FinanceLedger":
        return cls(**d)


@dataclass
class LineupSlot:
    order: int
    player_id: str
    pos: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "LineupSlot":
        return cls(**d)


@dataclass
class TeamYearHistory:
    year: int
    rank: int
    wins: int
    losses: int
    draws: int
    postseason_result: str
    attendance: int
    net_profit: int
    funds_end: int
    fan_base: int
    team_mvp: str
    draft_first_pick: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "TeamYearHistory":
        return cls(**d)


@dataclass
class HallOfFameEntry:
    year_inducted: int
    player_name: str
    team_abbr: str
    pos: str
    summary: str
    career_war: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "HallOfFameEntry":
        return cls(**d)


@dataclass
class Team:
    id: str
    name: str
    short_name: str
    city: str
    league: str  # "セントラル" or "パシフィック"
    color: str
    tier: str  # "弱小", "中堅", "名門"
    description: str
    funds: int  # 万円
    fan_base: int
    gm_trust: int = 60
    players: List[Player] = field(default_factory=list)
    lineup: List[LineupSlot] = field(default_factory=list)
    rotation: List[str] = field(default_factory=list)
    rotation_idx: int = 0
    bullpen: Dict[str, List[str]] = field(
        default_factory=lambda: {"setup": [], "middle": [], "long": [], "closer": []}
    )
    manager_delegated: bool = True
    coach_level: int = 2
    scout_level: int = 2
    scout_focus: str = "バランス"
    ballpark: Ballpark = field(default_factory=lambda: Ballpark(name="市民球場"))
    sponsor: Optional[SponsorContract] = None
    owner_goal: Optional[OwnerGoal] = None
    ledger: FinanceLedger = field(default_factory=FinanceLedger)
    wins: int = 0
    losses: int = 0
    draws: int = 0
    runs_scored: int = 0
    runs_allowed: int = 0
    home_attendance: int = 0
    home_games_played: int = 0
    recent_results: List[str] = field(default_factory=list)
    streak: int = 0
    history: List[TeamYearHistory] = field(default_factory=list)
    low_funds_warned: bool = False

    @property
    def games_played(self) -> int:
        return self.wins + self.losses + self.draws

    @property
    def win_pct(self) -> float:
        decided = self.wins + self.losses
        return (self.wins / decided) if decided > 0 else 0.0

    @property
    def run_diff(self) -> int:
        return self.runs_scored - self.runs_allowed

    @property
    def total_payroll(self) -> int:
        return sum(p.salary for p in self.players)

    @property
    def last10_str(self) -> str:
        rec = self.recent_results[-10:]
        return f"{rec.count('W')}-{rec.count('L')}-{rec.count('D')}"

    @property
    def streak_str(self) -> str:
        if self.streak > 0:
            return f"{self.streak}連勝"
        if self.streak < 0:
            return f"{abs(self.streak)}連敗"
        return "-"

    def get_player(self, pid: str) -> Optional[Player]:
        for p in self.players:
            if p.id == pid:
                return p
        return None

    def first_squad_players(self) -> List[Player]:
        return [p for p in self.players if p.squad == "1軍"]

    def second_squad_players(self) -> List[Player]:
        return [p for p in self.players if p.squad != "1軍"]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "short_name": self.short_name,
            "city": self.city,
            "league": self.league,
            "color": self.color,
            "tier": self.tier,
            "description": self.description,
            "funds": self.funds,
            "fan_base": self.fan_base,
            "gm_trust": self.gm_trust,
            "players": [p.to_dict() for p in self.players],
            "lineup": [s.to_dict() for s in self.lineup],
            "rotation": list(self.rotation),
            "rotation_idx": self.rotation_idx,
            "bullpen": {k: list(v) for k, v in self.bullpen.items()},
            "manager_delegated": self.manager_delegated,
            "coach_level": self.coach_level,
            "scout_level": self.scout_level,
            "scout_focus": self.scout_focus,
            "ballpark": self.ballpark.to_dict(),
            "sponsor": self.sponsor.to_dict() if self.sponsor else None,
            "owner_goal": self.owner_goal.to_dict() if self.owner_goal else None,
            "ledger": self.ledger.to_dict(),
            "wins": self.wins,
            "losses": self.losses,
            "draws": self.draws,
            "runs_scored": self.runs_scored,
            "runs_allowed": self.runs_allowed,
            "home_attendance": self.home_attendance,
            "home_games_played": self.home_games_played,
            "recent_results": list(self.recent_results),
            "streak": self.streak,
            "history": [h.to_dict() for h in self.history],
            "low_funds_warned": self.low_funds_warned,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Team":
        return cls(
            id=d["id"],
            name=d["name"],
            short_name=d["short_name"],
            city=d["city"],
            league=d["league"],
            color=d["color"],
            tier=d["tier"],
            description=d["description"],
            funds=d["funds"],
            fan_base=d["fan_base"],
            gm_trust=d.get("gm_trust", 60),
            players=[Player.from_dict(p) for p in d.get("players", [])],
            lineup=[LineupSlot.from_dict(s) for s in d.get("lineup", [])],
            rotation=list(d.get("rotation", [])),
            rotation_idx=d.get("rotation_idx", 0),
            bullpen={k: list(v) for k, v in d.get("bullpen", {}).items()},
            manager_delegated=d.get("manager_delegated", True),
            coach_level=d.get("coach_level", 2),
            scout_level=d.get("scout_level", 2),
            scout_focus=d.get("scout_focus", "バランス"),
            ballpark=Ballpark.from_dict(d["ballpark"]),
            sponsor=SponsorContract.from_dict(d["sponsor"]) if d.get("sponsor") else None,
            owner_goal=OwnerGoal.from_dict(d["owner_goal"]) if d.get("owner_goal") else None,
            ledger=FinanceLedger.from_dict(d.get("ledger", {})),
            wins=d.get("wins", 0),
            losses=d.get("losses", 0),
            draws=d.get("draws", 0),
            runs_scored=d.get("runs_scored", 0),
            runs_allowed=d.get("runs_allowed", 0),
            home_attendance=d.get("home_attendance", 0),
            home_games_played=d.get("home_games_played", 0),
            recent_results=list(d.get("recent_results", [])),
            streak=d.get("streak", 0),
            history=[TeamYearHistory.from_dict(h) for h in d.get("history", [])],
            low_funds_warned=d.get("low_funds_warned", False),
        )


@dataclass
class GameSummary:
    game_id: str
    date_str: str
    card_index: int
    game_in_card: int
    stage: str
    home_id: str
    away_id: str
    home_score: int
    away_score: int
    home_innings: List[int]
    away_innings: List[int]
    home_hits: int
    away_hits: int
    win_pitcher: str
    loss_pitcher: str
    save_pitcher: str
    hr_hitters: List[str]
    attendance: int
    revenue_man: int
    mvp_text: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "GameSummary":
        return cls(**d)


@dataclass
class CardSchedule:
    card_index: int
    dates: List[str]
    is_interleague: bool
    games_count: int
    matchups: List[Tuple[str, str]]
    days_completed: int = 0
    results: List[GameSummary] = field(default_factory=list)

    @property
    def is_completed(self) -> bool:
        return self.days_completed >= self.games_count

    def to_dict(self) -> Dict[str, Any]:
        return {
            "card_index": self.card_index,
            "dates": list(self.dates),
            "is_interleague": self.is_interleague,
            "games_count": self.games_count,
            "matchups": [list(m) for m in self.matchups],
            "days_completed": self.days_completed,
            "results": [r.to_dict() for r in self.results],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "CardSchedule":
        return cls(
            card_index=d["card_index"],
            dates=list(d["dates"]),
            is_interleague=d["is_interleague"],
            games_count=d["games_count"],
            matchups=[(m[0], m[1]) for m in d["matchups"]],
            days_completed=d.get("days_completed", 0),
            results=[GameSummary.from_dict(r) for r in d.get("results", [])],
        )


@dataclass
class GameEvent:
    id: str
    year: int
    date_str: str
    category: str  # "card_result", "injury", "awakening", "two_way", "milestone", "finance", "trade_offer", "postseason", "system"
    severity: str  # "info", "important", "critical"
    title: str
    message: str
    team_id: str = ""
    player_id: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "GameEvent":
        return cls(**d)


@dataclass
class DraftProspect:
    player: Player
    origin: str  # "高校生", "大学生", "社会人"
    scouted_level: int = 1  # 1..5
    noisy_overall: int = 50
    noisy_potential: int = 60
    drafted_by: Optional[str] = None
    draft_round: int = 0
    comment: str = ""

    def displayed_overall_rank(self) -> str:
        if self.scouted_level >= 4:
            return rating_to_rank(self.player.overall_rating)
        return rating_to_rank(self.noisy_overall)

    def displayed_potential_rank(self) -> str:
        true_pot = self.player.pit_ratings.potential if self.player.is_pitcher else self.player.bat_ratings.potential
        if self.scouted_level >= 5:
            return f"{rating_to_rank(true_pot)} ({true_pot})"
        if self.scouted_level >= 3:
            est = int((true_pot + self.noisy_potential) / 2)
            return f"{rating_to_rank(est)} (~{est})"
        return f"{rating_to_rank(self.noisy_potential)} (?)"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "player": self.player.to_dict(),
            "origin": self.origin,
            "scouted_level": self.scouted_level,
            "noisy_overall": self.noisy_overall,
            "noisy_potential": self.noisy_potential,
            "drafted_by": self.drafted_by,
            "draft_round": self.draft_round,
            "comment": self.comment,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "DraftProspect":
        return cls(
            player=Player.from_dict(d["player"]),
            origin=d["origin"],
            scouted_level=d.get("scouted_level", 1),
            noisy_overall=d.get("noisy_overall", 50),
            noisy_potential=d.get("noisy_potential", 60),
            drafted_by=d.get("drafted_by"),
            draft_round=d.get("draft_round", 0),
            comment=d.get("comment", ""),
        )


@dataclass
class TradeProposal:
    id: str
    from_team_id: str
    to_team_id: str
    give_player_ids: List[str]
    receive_player_ids: List[str]
    cash_man: int = 0  # positive = from_team pays cash to to_team
    message: str = ""
    resolved: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "TradeProposal":
        return cls(**d)


@dataclass
class PostseasonSeries:
    stage_key: str
    title: str
    higher_team_id: str
    lower_team_id: str
    higher_wins: int = 0
    lower_wins: int = 0
    draws: int = 0
    wins_needed: int = 2
    max_games: int = 3
    games_played: int = 0
    advantage_wins: int = 0
    winner_id: Optional[str] = None
    results: List[GameSummary] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "stage_key": self.stage_key,
            "title": self.title,
            "higher_team_id": self.higher_team_id,
            "lower_team_id": self.lower_team_id,
            "higher_wins": self.higher_wins,
            "lower_wins": self.lower_wins,
            "draws": self.draws,
            "wins_needed": self.wins_needed,
            "max_games": self.max_games,
            "games_played": self.games_played,
            "advantage_wins": self.advantage_wins,
            "winner_id": self.winner_id,
            "results": [r.to_dict() for r in self.results],
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "PostseasonSeries":
        return cls(
            stage_key=d["stage_key"],
            title=d["title"],
            higher_team_id=d["higher_team_id"],
            lower_team_id=d["lower_team_id"],
            higher_wins=d.get("higher_wins", 0),
            lower_wins=d.get("lower_wins", 0),
            draws=d.get("draws", 0),
            wins_needed=d.get("wins_needed", 2),
            max_games=d.get("max_games", 3),
            games_played=d.get("games_played", 0),
            advantage_wins=d.get("advantage_wins", 0),
            winner_id=d.get("winner_id"),
            results=[GameSummary.from_dict(r) for r in d.get("results", [])],
        )


@dataclass
class LeagueState:
    year: int
    phase: str  # "regular", "postseason", "offseason"
    offseason_step: str  # "", "awards", "retire_cut", "draft", "contract", "stove", "preseason"
    current_card_idx: int
    current_date: str
    player_team_id: str
    teams: Dict[str, Team] = field(default_factory=dict)
    cards: List[CardSchedule] = field(default_factory=list)
    postseason_series: List[PostseasonSeries] = field(default_factory=list)
    draft_pool: List[DraftProspect] = field(default_factory=list)
    draft_state: Dict[str, Any] = field(default_factory=dict)
    free_agents: List[Player] = field(default_factory=list)
    fa_declarations: List[Dict[str, Any]] = field(default_factory=list)
    foreign_market: List[Player] = field(default_factory=list)
    pending_trades: List[TradeProposal] = field(default_factory=list)
    events_log: List[GameEvent] = field(default_factory=list)
    card_summaries_log: List[Dict[str, Any]] = field(default_factory=list)
    league_history: List[Dict[str, Any]] = field(default_factory=list)
    hall_of_fame: List[HallOfFameEntry] = field(default_factory=list)
    pause_settings: Dict[str, bool] = field(
        default_factory=lambda: {
            "card": True,
            "injury": True,
            "awakening": True,
            "finance": True,
        }
    )
    next_seq: int = 10000

    @property
    def player_team(self) -> Team:
        return self.teams[self.player_team_id]

    def alloc_id(self, prefix: str = "P") -> str:
        self.next_seq += 1
        return f"{prefix}{self.next_seq}"

    def league_teams(self, league_name: str) -> List[Team]:
        teams = [t for t in self.teams.values() if t.league == league_name]
        teams.sort(key=lambda t: (-t.win_pct, -t.wins, t.losses, -t.run_diff, t.id))
        return teams

    def team_rank(self, team_id: str) -> int:
        team = self.teams[team_id]
        ordered = self.league_teams(team.league)
        for idx, t in enumerate(ordered, start=1):
            if t.id == team_id:
                return idx
        return 6

    def games_behind(self, leader: Team, target: Team) -> str:
        if leader.id == target.id:
            return "-"
        diff = ((leader.wins - target.wins) + (target.losses - leader.losses)) / 2.0
        return f"{diff:.1f}"

    @property
    def trade_deadline_passed(self) -> bool:
        return self.phase != "regular" or self.current_card_idx > 31

    def to_dict(self) -> Dict[str, Any]:
        return {
            "year": self.year,
            "phase": self.phase,
            "offseason_step": self.offseason_step,
            "current_card_idx": self.current_card_idx,
            "current_date": self.current_date,
            "player_team_id": self.player_team_id,
            "teams": {k: v.to_dict() for k, v in self.teams.items()},
            "cards": [c.to_dict() for c in self.cards],
            "postseason_series": [s.to_dict() for s in self.postseason_series],
            "draft_pool": [p.to_dict() for p in self.draft_pool],
            "draft_state": self.draft_state,
            "free_agents": [p.to_dict() for p in self.free_agents],
            "fa_declarations": list(self.fa_declarations),
            "foreign_market": [p.to_dict() for p in self.foreign_market],
            "pending_trades": [t.to_dict() for t in self.pending_trades],
            "events_log": [e.to_dict() for e in self.events_log[-250:]],
            "card_summaries_log": list(self.card_summaries_log[-80:]),
            "league_history": list(self.league_history),
            "hall_of_fame": [h.to_dict() for h in self.hall_of_fame],
            "pause_settings": dict(self.pause_settings),
            "next_seq": self.next_seq,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "LeagueState":
        return cls(
            year=d["year"],
            phase=d["phase"],
            offseason_step=d.get("offseason_step", ""),
            current_card_idx=d["current_card_idx"],
            current_date=d["current_date"],
            player_team_id=d["player_team_id"],
            teams={k: Team.from_dict(v) for k, v in d["teams"].items()},
            cards=[CardSchedule.from_dict(c) for c in d.get("cards", [])],
            postseason_series=[PostseasonSeries.from_dict(s) for s in d.get("postseason_series", [])],
            draft_pool=[DraftProspect.from_dict(p) for p in d.get("draft_pool", [])],
            draft_state=d.get("draft_state", {}),
            free_agents=[Player.from_dict(p) for p in d.get("free_agents", [])],
            fa_declarations=list(d.get("fa_declarations", [])),
            foreign_market=[Player.from_dict(p) for p in d.get("foreign_market", [])],
            pending_trades=[TradeProposal.from_dict(t) for t in d.get("pending_trades", [])],
            events_log=[GameEvent.from_dict(e) for e in d.get("events_log", [])],
            card_summaries_log=list(d.get("card_summaries_log", [])),
            league_history=list(d.get("league_history", [])),
            hall_of_fame=[HallOfFameEntry.from_dict(h) for h in d.get("hall_of_fame", [])],
            pause_settings=dict(d.get("pause_settings", {"card": True, "injury": True, "awakening": True, "finance": True})),
            next_seq=d.get("next_seq", 10000),
        )
