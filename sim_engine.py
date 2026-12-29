from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from models import (
    CardSchedule,
    FIELD_POSITIONS,
    GameEvent,
    GameSummary,
    LeagueState,
    LineupSlot,
    Player,
    PostseasonSeries,
    Team,
    format_money,
)


INJURY_TYPES = [
    ("軽度の肉離れ", 8, 16),
    ("足首捻挫", 7, 14),
    ("腰痛", 10, 22),
    ("肩の張り", 12, 26),
    ("肘の炎症", 18, 38),
    ("ハムストリング損傷", 16, 32),
    ("手首打撲", 6, 12),
]

PROMO_EVENTS = {
    "kids_day": {"name": "ファミリー＆キッズDAY", "cost": 8000, "fan_gain": 18000, "desc": "招待企画でファミリー層と新規ファンを拡大"},
    "uniform_giveaway": {"name": "限定ユニフォーム配布", "cost": 16000, "fan_gain": 34000, "desc": "超大型集客企画でファン数大幅UP"},
    "local_fes": {"name": "ホームタウン球場フェス", "cost": 12000, "fan_gain": 26000, "desc": "地元グルメ＆音楽イベントで地域支持強化"},
    "analytics_camp": {"name": "臨時データ強化キャンプ", "cost": 15000, "fan_gain": 4000, "desc": "1軍選手の士気とコンディション底上げ"},
}


def _clamp(v: float, lo: float = 1, hi: float = 99) -> int:
    return max(lo, min(hi, int(round(v))))


def _batter_score_for_pos(p: Player, pos: str) -> float:
    base = p.bat_ratings.contact * 0.34 + p.bat_ratings.power * 0.34 + p.bat_ratings.eye * 0.16 + p.bat_ratings.speed * 0.10 + p.bat_ratings.fielding * 0.06
    if pos == "DH":
        return base + (4.0 if p.is_two_way else 0.0)
    apt = p.bat_ratings.pos_aptitude.get(pos, 15)
    def_w = 0.24 if pos in ("C", "SS", "CF", "2B") else 0.12
    return base * (0.72 + (apt / 100.0) * 0.28) + p.bat_ratings.fielding * def_w * 0.25


def _lineup_slot_score(p: Player, order: int) -> float:
    c = p.bat_ratings.contact
    pw = p.bat_ratings.power
    ey = p.bat_ratings.eye
    sp = p.bat_ratings.speed
    if order == 1:
        return c * 0.35 + ey * 0.35 + sp * 0.30
    if order == 2:
        return c * 0.40 + pw * 0.25 + ey * 0.25 + sp * 0.10
    if order == 3:
        return c * 0.40 + pw * 0.40 + ey * 0.20
    if order == 4:
        return pw * 0.55 + c * 0.30 + ey * 0.15
    if order == 5:
        return pw * 0.48 + c * 0.34 + ey * 0.18
    return c * 0.40 + pw * 0.38 + ey * 0.14 + sp * 0.08


def auto_organize_team(team: Team) -> None:
    """Automatically select healthy 1st squad (28 players), optimal lineup, 6-man rotation & bullpen."""
    healthy_pit = [p for p in team.players if p.can_pitch_regularly and p.injury_days <= 0]
    if len(healthy_pit) < 10:
        healthy_pit = [p for p in team.players if p.can_pitch_regularly]

    # Pick 6 best starters
    sp_candidates = sorted(
        healthy_pit,
        key=lambda p: -(
            p.pit_ratings.overall * 0.72
            + p.pit_ratings.stamina * 0.20
            + p.pit_ratings.role_aptitude.get("SP", 50) * 0.20
            + (8 if p.is_two_way else 0)
        ),
    )
    rotation_players = sp_candidates[:6]
    rot_ids = {p.id for p in rotation_players}

    # Remaining healthy pitchers -> pick 7 best relievers (1 closer, 2 setup, 3 middle, 1 long)
    rp_candidates = [p for p in healthy_pit if p.id not in rot_ids]
    rp_candidates.sort(
        key=lambda p: -(
            p.pit_ratings.overall * 0.75
            + p.pit_ratings.role_aptitude.get("RP", 50) * 0.22
            + p.pit_ratings.velocity_rating * 0.10
        )
    )
    bullpen_players = rp_candidates[:7]
    closer_pool = sorted(bullpen_players, key=lambda p: -(p.pit_ratings.role_aptitude.get("CL", 50) * 0.4 + p.pit_ratings.overall * 0.6))
    closer_id = closer_pool[0].id if closer_pool else ""
    rem_bp = [p for p in bullpen_players if p.id != closer_id]
    setup_ids = [p.id for p in rem_bp[:2]]
    middle_ids = [p.id for p in rem_bp[2:5]]
    long_ids = [p.id for p in rem_bp[5:7]]

    active_pit_ids = rot_ids | {p.id for p in bullpen_players}

    # Pick 15 best field players (must include at least 2 catchers)
    healthy_bat = [p for p in team.players if p.can_bat_regularly and p.injury_days <= 0 and p.id not in active_pit_ids]
    # Note: two-way players are already in active_pit_ids; include them for lineup consideration!
    two_way_bats = [p for p in team.players if p.is_two_way and p.injury_days <= 0 and p.id in active_pit_ids]

    catchers = sorted(healthy_bat, key=lambda p: -_batter_score_for_pos(p, "C"))
    chosen_bat_ids: set[str] = set()
    chosen_bats: List[Player] = []

    for c in [p for p in catchers if p.primary_pos == "C" or p.bat_ratings.pos_aptitude.get("C", 0) >= 55][:2]:
        if c.id not in chosen_bat_ids:
            chosen_bat_ids.add(c.id)
            chosen_bats.append(c)

    # Guarantee coverage across each position
    for pos in FIELD_POSITIONS:
        if any(p.primary_pos == pos for p in chosen_bats):
            continue
        cands = [p for p in healthy_bat if p.id not in chosen_bat_ids]
        if cands:
            best = max(cands, key=lambda p: _batter_score_for_pos(p, pos))
            chosen_bat_ids.add(best.id)
            chosen_bats.append(best)

    # Fill up to 15 position players (28 - 13 pitchers = 15)
    remaining_needed = max(0, 28 - len(active_pit_ids) - len(chosen_bats))
    rem_cands = sorted(
        [p for p in healthy_bat if p.id not in chosen_bat_ids],
        key=lambda p: -p.bat_ratings.overall,
    )
    for p in rem_cands[:remaining_needed]:
        chosen_bat_ids.add(p.id)
        chosen_bats.append(p)

    # Update squad tags
    first_ids = active_pit_ids | chosen_bat_ids
    for p in team.players:
        p.squad = "1軍" if p.id in first_ids else "2軍"

    # Build starting 9 (with DH slot as 9th; Central league replaces DH with pitcher during game sim)
    lineup_candidates = list(chosen_bats) + two_way_bats
    assigned: Dict[str, Player] = {}
    used_ids: set[str] = set()

    # Assign harder defensive positions first
    pos_order = ["C", "SS", "CF", "2B", "3B", "RF", "LF", "1B", "DH"]
    for pos in pos_order:
        pool = [p for p in lineup_candidates if p.id not in used_ids]
        if not pool:
            break
        if pos == "DH":
            # Prefer two-way hitter or best pure bat
            best = max(pool, key=lambda p: _batter_score_for_pos(p, "DH"))
        else:
            # Avoid putting pitcher-primary two-way player at catcher
            if pos == "C":
                non_p = [p for p in pool if not p.is_pitcher]
                if non_p:
                    pool = non_p
            best = max(pool, key=lambda p: _batter_score_for_pos(p, pos))
        assigned[pos] = best
        used_ids.add(best.id)

    # Fallback safety if roster is tiny
    if len(assigned) < 9:
        for pos in pos_order:
            if pos not in assigned:
                fallback = [p for p in team.players if p.id not in used_ids]
                if fallback:
                    assigned[pos] = fallback[0]
                    used_ids.add(fallback[0].id)

    # Order batters 1..9 strategically
    starters_list = [(pos, p) for pos, p in assigned.items()]
    lineup_slots: List[LineupSlot] = []
    remaining = list(starters_list)
    order_seq = [4, 3, 1, 2, 5, 6, 7, 8, 9]
    slot_map: Dict[int, LineupSlot] = {}
    for ord_num in order_seq:
        if not remaining:
            break
        best_idx = max(range(len(remaining)), key=lambda i: _lineup_slot_score(remaining[i][1], ord_num))
        pos, player = remaining.pop(best_idx)
        slot_map[ord_num] = LineupSlot(order=ord_num, player_id=player.id, pos=pos)

    for ord_num in sorted(slot_map.keys()):
        lineup_slots.append(slot_map[ord_num])

    team.lineup = lineup_slots
    team.rotation = [p.id for p in rotation_players]
    if team.rotation:
        team.rotation_idx %= len(team.rotation)
    team.bullpen = {
        "closer": [closer_id] if closer_id else [],
        "setup": setup_ids,
        "middle": middle_ids,
        "long": long_ids,
    }


def _pick_starting_pitcher(team: Team) -> Player:
    if not team.rotation:
        auto_organize_team(team)
    for offset in range(max(1, len(team.rotation))):
        idx = (team.rotation_idx + offset) % len(team.rotation)
        p = team.get_player(team.rotation[idx])
        if p and p.injury_days <= 0 and p.rest_days_needed <= 0:
            team.rotation_idx = (idx + 1) % len(team.rotation)
            return p
    # Fallback: least fatigued healthy pitcher
    cands = [p for p in team.players if p.can_pitch_regularly and p.injury_days <= 0]
    if not cands:
        cands = [p for p in team.players if p.can_pitch_regularly]
    if not cands:
        cands = list(team.players)
    chosen = min(cands, key=lambda p: (p.rest_days_needed, p.fatigue, -p.pit_ratings.overall))
    if team.rotation:
        team.rotation_idx = (team.rotation_idx + 1) % len(team.rotation)
    return chosen


def _pick_reliever(team: Team, role_pref: List[str], used_ids: set[str]) -> Optional[Player]:
    for role in role_pref:
        ids = team.bullpen.get(role, [])
        cands = []
        for pid in ids:
            p = team.get_player(pid)
            if p and p.id not in used_ids and p.injury_days <= 0:
                cands.append(p)
        if cands:
            cands.sort(key=lambda p: (p.fatigue, -p.pit_ratings.overall))
            return cands[0]
    # Fallback: any healthy 1st-squad reliever/pitcher not in rotation
    rot_set = set(team.rotation)
    fallback = [
        p
        for p in team.first_squad_players()
        if p.can_pitch_regularly and p.id not in used_ids and p.id not in rot_set and p.injury_days <= 0
    ]
    if fallback:
        return min(fallback, key=lambda p: (p.fatigue, -p.pit_ratings.overall))
    any_p = [p for p in team.players if p.can_pitch_regularly and p.id not in used_ids and p.injury_days <= 0]
    return min(any_p, key=lambda p: p.fatigue) if any_p else None


def _build_game_lineup(team: Team, starter: Player, use_dh: bool) -> List[Tuple[Player, str]]:
    """Build 9-man batting order for a single game, honoring Ohtani two-way rule."""
    if len(team.lineup) < 9:
        auto_organize_team(team)

    lineup: List[Tuple[Player, str]] = []
    used: set[str] = set()
    for slot in sorted(team.lineup, key=lambda s: s.order):
        p = team.get_player(slot.player_id)
        if not p or p.injury_days > 0:
            # Find healthy replacement
            cands = [
                x
                for x in team.first_squad_players()
                if x.can_bat_regularly and x.injury_days <= 0 and x.id not in used
            ]
            if not cands:
                cands = [x for x in team.players if x.can_bat_regularly and x.id not in used]
            if not cands:
                continue
            p = max(cands, key=lambda x: _batter_score_for_pos(x, slot.pos))
        used.add(p.id)
        lineup.append((p, slot.pos))

    while len(lineup) < 9:
        cands = [x for x in team.players if x.id not in used]
        if not cands:
            break
        lineup.append((cands[0], "DH"))
        used.add(cands[0].id)

    if use_dh:
        # Ohtani rule: if starting pitcher is a two-way player and not already in lineup, slot them at DH
        if starter.is_two_way and starter.id not in {p.id for p, _ in lineup}:
            for idx, (_, pos) in enumerate(lineup):
                if pos == "DH":
                    lineup[idx] = (starter, "DH")
                    break
    else:
        # Non-DH league: replace DH slot with starting pitcher
        replaced = False
        for idx, (_, pos) in enumerate(lineup):
            if pos == "DH":
                lineup[idx] = (starter, "P")
                replaced = True
                break
        if not replaced and lineup:
            lineup[-1] = (starter, "P")

    return lineup


def _calc_attendance_and_revenue(home: Team, away: Team, stage: str, rng: random.Random) -> Tuple[int, int, int]:
    """Compute realistic attendance, ticket revenue (万円), merch revenue (万円)."""
    bp = home.ballpark
    win_mult = 0.72 + home.win_pct * 0.72
    if home.streak >= 3:
        streak_mult = 1.0 + min(0.18, home.streak * 0.025)
    elif home.streak <= -3:
        streak_mult = max(0.84, 1.0 + home.streak * 0.02)
    else:
        streak_mult = 1.0

    top_stars = sorted([p.popularity for p in home.first_squad_players()], reverse=True)[:3]
    star_mult = 0.90 + (sum(top_stars) / max(1, len(top_stars))) * 0.0038
    two_way_bonus = 1.06 if any(p.is_two_way and p.squad == "1軍" for p in home.players) else 1.0
    opp_bonus = 1.12 if away.tier == "名門" else (1.03 if away.tier == "中堅" else 0.96)
    stage_bonus = 1.0 if stage == "regular" else (1.28 if stage == "interleague" else 1.48)

    # Price elasticity around 3500 yen (strong teams / loyal fanbases absorb higher prices)
    ref_price = 3400 + home.win_pct * 550 + bp.hometown_level * 120
    ratio = bp.ticket_price / max(1000.0, ref_price)
    if ratio <= 1.0:
        price_mult = 1.0 + (1.0 - ratio) * 0.75
    else:
        price_mult = max(0.28, 1.0 - ((ratio - 1.0) ** 1.25) * 1.45)

    noise = rng.uniform(0.91, 1.09)
    raw = (
        home.fan_base
        * 0.042
        * bp.vision_bonus
        * win_mult
        * streak_mult
        * star_mult
        * two_way_bonus
        * opp_bonus
        * stage_bonus
        * price_mult
        * noise
    )
    attendance = int(max(3500, min(bp.capacity, round(raw))))
    ticket_rev_man = int(round((attendance * bp.ticket_price) / 10000.0))
    merch_mult = 0.95 + (sum(top_stars) / 300.0) * 0.25
    merch_rev_man = int(round((attendance * bp.merch_spend_per_fan * merch_mult) / 10000.0))
    return attendance, ticket_rev_man, merch_rev_man


def predict_attendance(home: Team, price_override: Optional[int] = None) -> Dict[str, Any]:
    """Deterministic expected demand curve helper for management screen preview."""
    bp = home.ballpark
    price = price_override if price_override is not None else bp.ticket_price
    win_mult = 0.72 + home.win_pct * 0.72
    top_stars = sorted([p.popularity for p in home.first_squad_players()], reverse=True)[:3]
    star_mult = 0.90 + (sum(top_stars) / max(1, len(top_stars))) * 0.0038
    two_way_bonus = 1.06 if any(p.is_two_way and p.squad == "1軍" for p in home.players) else 1.0
    ref_price = 3400 + home.win_pct * 550 + bp.hometown_level * 120
    ratio = price / max(1000.0, ref_price)
    price_mult = 1.0 + (1.0 - ratio) * 0.75 if ratio <= 1.0 else max(0.28, 1.0 - ((ratio - 1.0) ** 1.25) * 1.45)
    raw = home.fan_base * 0.042 * bp.vision_bonus * win_mult * star_mult * two_way_bonus * price_mult
    att = int(max(3500, min(bp.capacity, round(raw))))
    t_rev = int(round(att * price / 10000.0))
    m_rev = int(round(att * bp.merch_spend_per_fan / 10000.0))
    fill_pct = round(att / max(1, bp.capacity) * 100.0, 1)
    return {"attendance": att, "fill_pct": fill_pct, "ticket_rev": t_rev, "merch_rev": m_rev, "total_rev": t_rev + m_rev}


def _pa_probabilities(batter: Player, pitcher: Player, park_factor: float, def_avg: float) -> Tuple[float, float, float, float, float, float, float, float]:
    """Return (bb, hbp, so, single, double, triple, hr, out) probabilities summing to 1.0."""
    b_cond = 1.0 + (batter.condition - 3) * 0.045 - (batter.fatigue / 100.0) * 0.08
    p_cond = 1.0 + (pitcher.condition - 3) * 0.045 - (pitcher.fatigue / 100.0) * 0.14

    if batter.is_pitcher and not batter.is_two_way:
        con = max(12, batter.bat_ratings.contact * 0.65)
        pwr = max(10, batter.bat_ratings.power * 0.55)
        eye = max(15, batter.bat_ratings.eye * 0.60)
        spd = batter.bat_ratings.speed
    else:
        con = batter.bat_ratings.contact * b_cond
        pwr = batter.bat_ratings.power * b_cond
        eye = batter.bat_ratings.eye * b_cond
        spd = batter.bat_ratings.speed

    p_vel = pitcher.pit_ratings.velocity_rating * p_cond
    p_ctl = pitcher.pit_ratings.control * p_cond
    p_brk = pitcher.pit_ratings.breaking_rating * p_cond
    p_stuff = (p_vel * 0.45 + p_brk * 0.55)

    # Trait modifiers
    if "アベレージヒッター" in batter.traits:
        con += 6
    if "パワーヒッター" in batter.traits:
        pwr += 8
    if "威圧感" in batter.traits:
        eye += 8
        pwr += 4
    if "選球眼◎" in batter.traits:
        eye += 8
    if "三振癖" in batter.traits:
        con -= 5
    if "奪三振" in pitcher.traits:
        p_brk += 7
    if "ノビ◎" in pitcher.traits:
        p_vel += 6
    if "四球癖" in pitcher.traits:
        p_ctl -= 8
    if "一発病" in pitcher.traits:
        pwr += 7

    # Walk / HBP / Strikeout
    p_bb = max(0.035, min(0.165, 0.076 + (eye - p_ctl) * 0.00105))
    p_hbp = 0.008
    p_so = max(0.080, min(0.36, 0.180 + (p_stuff - con) * 0.0019 + (0.07 if (batter.is_pitcher and not batter.is_two_way) else 0.0)))

    # Home run
    p_hr = max(0.004, min(0.078, (0.025 + (pwr - 55) * 0.00065 - (p_stuff - 55) * 0.00024) * park_factor))

    # Balls in play -> BABIP around .300 (typical NPB .250-.260 AVG)
    bip_prob = max(0.30, 1.0 - p_bb - p_hbp - p_so - p_hr)
    def_adj = (55.0 - def_avg) * 0.00075
    babip = max(0.21, min(0.40, 0.298 + (con - p_stuff) * 0.0010 + def_adj))
    p_hit_bip = bip_prob * babip
    p_2b = p_hit_bip * (0.145 + max(0, pwr - 45) * 0.0012 + max(0, spd - 50) * 0.0008)
    p_3b = p_hit_bip * (0.010 + max(0, spd - 55) * 0.0009)
    p_1b = max(0.0, p_hit_bip - p_2b - p_3b)
    p_out = max(0.0, 1.0 - (p_bb + p_hbp + p_so + p_hr + p_1b + p_2b + p_3b))

    return p_bb, p_hbp, p_so, p_1b, p_2b, p_3b, p_hr, p_out


def simulate_game(
    state: LeagueState,
    home: Team,
    away: Team,
    date_str: str,
    card_index: int,
    game_in_card: int,
    stage: str,
    rng: random.Random,
    record_season_stats: bool = True,
) -> GameSummary:
    """Fast box-score level baseball simulation with full saber stats, bullpen & Ohtani rule."""
    # Determine DH rule: Pacific home uses DH; Central home has no DH
    use_dh = (home.league == "パシフィック")
    park_factor = home.ballpark.park_factor

    h_sp = _pick_starting_pitcher(home)
    a_sp = _pick_starting_pitcher(away)
    h_lineup = _build_game_lineup(home, h_sp, use_dh)
    a_lineup = _build_game_lineup(away, a_sp, use_dh)

    h_def_avg = sum(p.bat_ratings.fielding for p, pos in h_lineup if pos != "P") / max(1, len(h_lineup))
    a_def_avg = sum(p.bat_ratings.fielding for p, pos in a_lineup if pos != "P") / max(1, len(a_lineup))

    # Track per-game pitching lines for accurate W / L / S / H / QS
    pit_lines: Dict[str, Dict[str, Any]] = {}
    h_used_p: set[str] = {h_sp.id}
    a_used_p: set[str] = {a_sp.id}
    h_cur_p = h_sp
    a_cur_p = a_sp

    def ensure_line(p: Player, is_starter: bool, is_home: bool) -> Dict[str, Any]:
        if p.id not in pit_lines:
            pit_lines[p.id] = {
                "player": p,
                "is_home": is_home,
                "is_starter": is_starter,
                "outs": 0,
                "er": 0,
                "r": 0,
                "h": 0,
                "hr": 0,
                "bb": 0,
                "hbp": 0,
                "so": 0,
                "bf": 0,
                "entered_diff": 0,
                "entered_inn": 1,
                "last_out": False,
            }
        return pit_lines[p.id]

    ensure_line(h_sp, True, True)
    ensure_line(a_sp, True, False)

    h_innings: List[int] = []
    a_innings: List[int] = []
    h_score = 0
    a_score = 0
    h_hits = 0
    a_hits = 0
    hr_hitters: List[str] = []
    h_bat_idx = 0
    a_bat_idx = 0
    lead_holder_id: Optional[str] = None
    lead_side: Optional[str] = None  # "home" or "away"
    h_played_bat: set[str] = set()
    a_played_bat: set[str] = set()
    h_game_hr: Dict[str, int] = {}
    a_game_hr: Dict[str, int] = {}

    def maybe_change_pitcher(is_home_def: bool, inning: int, diff: int) -> Player:
        nonlocal h_cur_p, a_cur_p
        cur_p = h_cur_p if is_home_def else a_cur_p
        team = home if is_home_def else away
        used = h_used_p if is_home_def else a_used_p
        line = pit_lines[cur_p.id]
        max_outs = int(16 + (cur_p.pit_ratings.stamina - 45) * 0.16)
        should_pull = False
        if line["is_starter"]:
            if line["outs"] >= max_outs or line["er"] >= 6 or (inning >= 7 and line["er"] >= 4 and diff <= 2):
                should_pull = True
        else:
            if line["outs"] >= 4 and inning < 11:
                should_pull = True
            elif line["er"] >= 3:
                should_pull = True

        if not should_pull:
            return cur_p

        if inning >= 9 and 1 <= diff <= 3:
            prefs = ["closer", "setup", "middle"]
        elif inning >= 7 and -2 <= diff <= 3:
            prefs = ["setup", "middle", "long"]
        elif diff <= -4:
            prefs = ["long", "middle"]
        else:
            prefs = ["middle", "setup", "long"]

        nxt = _pick_reliever(team, prefs, used)
        if not nxt:
            return cur_p
        used.add(nxt.id)
        nl = ensure_line(nxt, False, is_home_def)
        nl["entered_diff"] = diff
        nl["entered_inn"] = inning
        if is_home_def:
            h_cur_p = nxt
        else:
            a_cur_p = nxt
        return nxt

    max_innings = 12
    for inning in range(1, max_innings + 1):
        # Top half: away bats vs home pitcher
        def_diff = h_score - a_score
        if inning >= 2:
            h_cur_p = maybe_change_pitcher(True, inning, def_diff)
        outs = 0
        bases = [None, None, None]  # store batter Player or None
        inn_runs = 0
        while outs < 3:
            batter, bpos = a_lineup[a_bat_idx % len(a_lineup)]
            a_bat_idx += 1
            a_played_bat.add(batter.id)
            p_line = pit_lines[h_cur_p.id]
            probs = _pa_probabilities(batter, h_cur_p, park_factor, h_def_avg)
            p_bb, p_hbp, p_so, p_1b, p_2b, p_3b, p_hr, _ = probs
            r = rng.random()
            p_line["bf"] += 1
            if record_season_stats:
                batter.current_bat.pa += 1
                batter.current_bat.def_pos = bpos

            if r < p_bb:
                p_line["bb"] += 1
                if record_season_stats:
                    batter.current_bat.bb += 1
                scored = None
                if bases[0] and bases[1] and bases[2]:
                    scored = bases[2]
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0] and bases[1]:
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0]:
                    bases[1] = bases[0]
                bases[0] = batter
                if scored:
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.rbi += 1
                        scored.current_bat.r += 1
            elif r < p_bb + p_hbp:
                p_line["hbp"] += 1
                if record_season_stats:
                    batter.current_bat.hbp += 1
                scored = None
                if bases[0] and bases[1] and bases[2]:
                    scored = bases[2]
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0] and bases[1]:
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0]:
                    bases[1] = bases[0]
                bases[0] = batter
                if scored:
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.rbi += 1
                        scored.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so:
                outs += 1
                p_line["outs"] += 1
                p_line["so"] += 1
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.so += 1
            elif r < p_bb + p_hbp + p_so + p_hr:
                a_hits += 1
                p_line["h"] += 1
                p_line["hr"] += 1
                hr_hitters.append(f"{batter.name}({away.short_name})")
                a_game_hr[batter.id] = a_game_hr.get(batter.id, 0) + 1
                scorers = [x for x in bases if x is not None] + [batter]
                bases = [None, None, None]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.hr += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b:
                a_hits += 1
                p_line["h"] += 1
                scorers = []
                if bases[2]:
                    scorers.append(bases[2])
                    bases[2] = None
                if bases[1]:
                    if rng.random() < 0.56:
                        scorers.append(bases[1])
                    else:
                        bases[2] = bases[1]
                    bases[1] = None
                if bases[0]:
                    if bases[2] is None and rng.random() < 0.25:
                        bases[2] = bases[0]
                    else:
                        bases[1] = bases[0]
                bases[0] = batter
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
                # Steal attempt
                if bases[0] and not bases[1] and outs < 2 and bases[0].bat_ratings.speed >= 68 and rng.random() < 0.14:
                    sb_rate = min(0.84, 0.52 + (bases[0].bat_ratings.speed - 60) * 0.008)
                    if rng.random() < sb_rate:
                        if record_season_stats:
                            bases[0].current_bat.sb += 1
                        bases[1] = bases[0]
                        bases[0] = None
                    else:
                        if record_season_stats:
                            bases[0].current_bat.cs += 1
                        bases[0] = None
                        outs += 1
                        p_line["outs"] += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b + p_2b:
                a_hits += 1
                p_line["h"] += 1
                scorers = []
                if bases[2]:
                    scorers.append(bases[2])
                if bases[1]:
                    scorers.append(bases[1])
                new_b2 = None
                if bases[0]:
                    if rng.random() < 0.44:
                        scorers.append(bases[0])
                    else:
                        new_b2 = bases[0]
                bases = [None, batter, new_b2]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.doubles += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b + p_2b + p_3b:
                a_hits += 1
                p_line["h"] += 1
                scorers = [x for x in bases if x is not None]
                bases = [None, None, batter]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.triples += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            else:
                # Out (sac fly / GDP possible)
                if bases[2] and outs < 2 and rng.random() < 0.28:
                    sc = bases[2]
                    bases[2] = None
                    outs += 1
                    p_line["outs"] += 1
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.sf += 1
                        batter.current_bat.rbi += 1
                        sc.current_bat.r += 1
                elif bases[0] and outs < 2 and rng.random() < 0.14:
                    bases[0] = None
                    outs += 2
                    p_line["outs"] += 2
                    if record_season_stats:
                        batter.current_bat.ab += 1
                        batter.current_bat.gdp += 1
                else:
                    outs += 1
                    p_line["outs"] += 1
                    if record_season_stats:
                        batter.current_bat.ab += 1

        a_innings.append(inn_runs)
        prev_lead = "away" if a_score > h_score else ("home" if h_score > a_score else None)
        a_score += inn_runs
        new_lead = "away" if a_score > h_score else ("home" if h_score > a_score else None)
        if new_lead == "away" and prev_lead != "away":
            lead_side = "away"
            lead_holder_id = a_cur_p.id
        elif new_lead is None:
            lead_side = None
            lead_holder_id = None

        # Bottom 9+ skip if home already leads
        if inning >= 9 and h_score > a_score:
            h_innings.append(-1)  # "X"
            break

        # Bottom half: home bats vs away pitcher
        def_diff = a_score - h_score
        if inning >= 2:
            a_cur_p = maybe_change_pitcher(False, inning, def_diff)
        outs = 0
        bases = [None, None, None]
        inn_runs = 0
        walkoff = False
        while outs < 3:
            batter, bpos = h_lineup[h_bat_idx % len(h_lineup)]
            h_bat_idx += 1
            h_played_bat.add(batter.id)
            p_line = pit_lines[a_cur_p.id]
            probs = _pa_probabilities(batter, a_cur_p, park_factor, a_def_avg)
            p_bb, p_hbp, p_so, p_1b, p_2b, p_3b, p_hr, _ = probs
            r = rng.random()
            p_line["bf"] += 1
            if record_season_stats:
                batter.current_bat.pa += 1
                batter.current_bat.def_pos = bpos

            if r < p_bb:
                p_line["bb"] += 1
                if record_season_stats:
                    batter.current_bat.bb += 1
                scored = None
                if bases[0] and bases[1] and bases[2]:
                    scored = bases[2]
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0] and bases[1]:
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0]:
                    bases[1] = bases[0]
                bases[0] = batter
                if scored:
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.rbi += 1
                        scored.current_bat.r += 1
            elif r < p_bb + p_hbp:
                p_line["hbp"] += 1
                if record_season_stats:
                    batter.current_bat.hbp += 1
                scored = None
                if bases[0] and bases[1] and bases[2]:
                    scored = bases[2]
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0] and bases[1]:
                    bases[2] = bases[1]
                    bases[1] = bases[0]
                elif bases[0]:
                    bases[1] = bases[0]
                bases[0] = batter
                if scored:
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.rbi += 1
                        scored.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so:
                outs += 1
                p_line["outs"] += 1
                p_line["so"] += 1
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.so += 1
            elif r < p_bb + p_hbp + p_so + p_hr:
                h_hits += 1
                p_line["h"] += 1
                p_line["hr"] += 1
                hr_hitters.append(f"{batter.name}({home.short_name})")
                h_game_hr[batter.id] = h_game_hr.get(batter.id, 0) + 1
                scorers = [x for x in bases if x is not None] + [batter]
                bases = [None, None, None]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.hr += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b:
                h_hits += 1
                p_line["h"] += 1
                scorers = []
                if bases[2]:
                    scorers.append(bases[2])
                    bases[2] = None
                if bases[1]:
                    if rng.random() < 0.56:
                        scorers.append(bases[1])
                    else:
                        bases[2] = bases[1]
                    bases[1] = None
                if bases[0]:
                    if bases[2] is None and rng.random() < 0.25:
                        bases[2] = bases[0]
                    else:
                        bases[1] = bases[0]
                bases[0] = batter
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b + p_2b:
                h_hits += 1
                p_line["h"] += 1
                scorers = []
                if bases[2]:
                    scorers.append(bases[2])
                if bases[1]:
                    scorers.append(bases[1])
                new_b2 = None
                if bases[0]:
                    if rng.random() < 0.44:
                        scorers.append(bases[0])
                    else:
                        new_b2 = bases[0]
                bases = [None, batter, new_b2]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.doubles += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            elif r < p_bb + p_hbp + p_so + p_hr + p_1b + p_2b + p_3b:
                h_hits += 1
                p_line["h"] += 1
                scorers = [x for x in bases if x is not None]
                bases = [None, None, batter]
                inn_runs += len(scorers)
                p_line["r"] += len(scorers)
                p_line["er"] += len(scorers)
                if record_season_stats:
                    batter.current_bat.ab += 1
                    batter.current_bat.h += 1
                    batter.current_bat.triples += 1
                    batter.current_bat.rbi += len(scorers)
                    for sc in scorers:
                        sc.current_bat.r += 1
            else:
                if bases[2] and outs < 2 and rng.random() < 0.28:
                    sc = bases[2]
                    bases[2] = None
                    outs += 1
                    p_line["outs"] += 1
                    inn_runs += 1
                    p_line["r"] += 1
                    p_line["er"] += 1
                    if record_season_stats:
                        batter.current_bat.sf += 1
                        batter.current_bat.rbi += 1
                        sc.current_bat.r += 1
                elif bases[0] and outs < 2 and rng.random() < 0.14:
                    bases[0] = None
                    outs += 2
                    p_line["outs"] += 2
                    if record_season_stats:
                        batter.current_bat.ab += 1
                        batter.current_bat.gdp += 1
                else:
                    outs += 1
                    p_line["outs"] += 1
                    if record_season_stats:
                        batter.current_bat.ab += 1

            if inning >= 9 and h_score + inn_runs > a_score:
                walkoff = True
                break

        h_innings.append(inn_runs)
        prev_lead = "away" if a_score > h_score else ("home" if h_score > a_score else None)
        h_score += inn_runs
        new_lead = "away" if a_score > h_score else ("home" if h_score > a_score else None)
        if new_lead == "home" and prev_lead != "home":
            lead_side = "home"
            lead_holder_id = h_cur_p.id
        elif new_lead is None:
            lead_side = None
            lead_holder_id = None

        if walkoff or (inning >= 9 and h_score != a_score):
            break

    # Mark final pitchers
    pit_lines[h_cur_p.id]["last_out"] = True
    pit_lines[a_cur_p.id]["last_out"] = True

    # Attendance & revenue for home club
    attendance, t_rev, m_rev = _calc_attendance_and_revenue(home, away, stage, rng)
    home.home_attendance += attendance
    home.home_games_played += 1
    if stage in ("regular", "interleague"):
        home.ledger.ticket_rev += t_rev
        home.ledger.merch_rev += m_rev
    else:
        home.ledger.postseason_rev += t_rev + m_rev
    home.funds += t_rev + m_rev

    # Update standings & decisions
    win_p_name = ""
    loss_p_name = ""
    save_p_name = ""
    win_side: Optional[str] = "home" if h_score > a_score else ("away" if a_score > h_score else None)

    if record_season_stats:
        home.runs_scored += h_score
        home.runs_allowed += a_score
        away.runs_scored += a_score
        away.runs_allowed += h_score

        if win_side == "home":
            home.wins += 1
            away.losses += 1
            home.recent_results.append("W")
            away.recent_results.append("L")
            home.streak = home.streak + 1 if home.streak >= 0 else 1
            away.streak = away.streak - 1 if away.streak <= 0 else -1
        elif win_side == "away":
            away.wins += 1
            home.losses += 1
            away.recent_results.append("W")
            home.recent_results.append("L")
            away.streak = away.streak + 1 if away.streak >= 0 else 1
            home.streak = home.streak - 1 if home.streak <= 0 else -1
        else:
            home.draws += 1
            away.draws += 1
            home.recent_results.append("D")
            away.recent_results.append("D")
            home.streak = 0
            away.streak = 0

        # Games played & fielding runs accrual
        for p, pos in h_lineup:
            if p.id in h_played_bat:
                p.current_bat.g += 1
                if pos != "DH" and pos != "P":
                    p.current_bat.def_innings += len(h_innings)
                    p.current_bat.fielding_runs_raw += (p.bat_ratings.fielding - 55.0) * 0.0020
                p.fatigue = min(100, p.fatigue + 2)
        for p, pos in a_lineup:
            if p.id in a_played_bat:
                p.current_bat.g += 1
                if pos != "DH" and pos != "P":
                    p.current_bat.def_innings += len(a_innings)
                    p.current_bat.fielding_runs_raw += (p.bat_ratings.fielding - 55.0) * 0.0020
                p.fatigue = min(100, p.fatigue + 2)

        # Pitcher decisions & season stat writeback
        win_pid = None
        loss_pid = None
        save_pid = None
        if win_side is not None:
            win_is_home = (win_side == "home")
            if lead_side == win_side and lead_holder_id:
                wp_line = pit_lines[lead_holder_id]
                if wp_line["is_starter"] and wp_line["outs"] < 15:
                    rels = [lid for lid, d in pit_lines.items() if d["is_home"] == win_is_home and not d["is_starter"]]
                    win_pid = rels[0] if rels else lead_holder_id
                else:
                    win_pid = lead_holder_id
            else:
                win_pid = h_cur_p.id if win_is_home else a_cur_p.id

            # Losing pitcher: starter if they surrendered lead, else pitcher who allowed most runs
            lose_lines = [d for d in pit_lines.values() if d["is_home"] != win_is_home]
            lose_lines.sort(key=lambda d: (-d["er"], 0 if d["is_starter"] else 1))
            loss_pid = lose_lines[0]["player"].id if lose_lines else None

            # Save: final winning reliever if margin <= 3 (and not winner)
            finisher = h_cur_p if win_is_home else a_cur_p
            if finisher.id != win_pid and not pit_lines[finisher.id]["is_starter"] and abs(h_score - a_score) <= 3:
                save_pid = finisher.id

            win_p_name = pit_lines[win_pid]["player"].name if win_pid in pit_lines else ""
            loss_p_name = pit_lines[loss_pid]["player"].name if loss_pid in pit_lines else ""
            save_p_name = pit_lines[save_pid]["player"].name if save_pid in pit_lines else ""

            # Holds for middle relievers on winning side
            for lid, d in pit_lines.items():
                if d["is_home"] == win_is_home and not d["is_starter"] and lid not in (win_pid, save_pid):
                    if 0 < d["entered_diff"] <= 3 and d["er"] <= 1:
                        d["player"].current_pit.hld += 1

        for lid, d in pit_lines.items():
            p: Player = d["player"]
            ps = p.current_pit
            ps.g += 1
            if d["is_starter"]:
                ps.gs += 1
                if d["outs"] >= 18 and d["er"] <= 3:
                    ps.qs += 1
                if d["last_out"] and d["outs"] >= 27:
                    ps.cg += 1
                    if d["r"] == 0:
                        ps.sho += 1
                p.rest_days_needed = 5
                p.fatigue = min(100, p.fatigue + 28)
            else:
                p.rest_days_needed = 1 if d["outs"] >= 3 else 0
                p.fatigue = min(100, p.fatigue + 12)
            ps.ip_outs += d["outs"]
            ps.bf += d["bf"]
            ps.h += d["h"]
            ps.hr += d["hr"]
            ps.bb += d["bb"]
            ps.hbp += d["hbp"]
            ps.so += d["so"]
            ps.r += d["r"]
            ps.er += d["er"]
            if lid == win_pid:
                ps.w += 1
            if lid == loss_pid:
                ps.l += 1
            if lid == save_pid:
                ps.sv += 1
    else:
        win_p_name = h_sp.name if win_side == "home" else (a_sp.name if win_side == "away" else "")
        loss_p_name = a_sp.name if win_side == "home" else (h_sp.name if win_side == "away" else "")

    mvp_text = ""
    if hr_hitters:
        mvp_text = f"HR: {', '.join(hr_hitters[:3])}"
    elif win_p_name:
        mvp_text = f"勝利投手: {win_p_name}"

    return GameSummary(
        game_id=state.alloc_id("G"),
        date_str=date_str,
        card_index=card_index,
        game_in_card=game_in_card,
        stage=stage,
        home_id=home.id,
        away_id=away.id,
        home_score=h_score,
        away_score=a_score,
        home_innings=h_innings,
        away_innings=a_innings,
        home_hits=h_hits,
        away_hits=a_hits,
        win_pitcher=win_p_name,
        loss_pitcher=loss_p_name,
        save_pitcher=save_p_name,
        hr_hitters=hr_hitters,
        attendance=attendance,
        revenue_man=t_rev + m_rev,
        mvp_text=mvp_text,
    )


def _apply_daily_recovery_and_events(state: LeagueState, team: Team, rng: random.Random, is_player_team: bool) -> List[GameEvent]:
    events: List[GameEvent] = []
    med_mult = team.ballpark.medical_injury_mult
    lab_mult = team.ballpark.lab_bonus

    for p in team.players:
        # Rest recovery
        if p.rest_days_needed > 0:
            p.rest_days_needed = max(0, p.rest_days_needed - 1)
        rec_amt = 6 if p.squad == "2軍" else 4
        if p.injury_days > 0:
            heal_step = 2 if (team.ballpark.levels.get("medical", 1) >= 4 and rng.random() < 0.35) else 1
            p.injury_days = max(0, p.injury_days - heal_step)
            p.fatigue = max(0, p.fatigue - 10)
            if p.injury_days == 0:
                old_inj = p.injury_name
                p.injury_name = ""
                if is_player_team:
                    events.append(
                        GameEvent(
                            id=state.alloc_id("E"),
                            year=state.year,
                            date_str=state.current_date,
                            category="injury",
                            severity="info",
                            title=f"🏥 故障復帰: {p.name}",
                            message=f"{p.name}が『{old_inj}』から完治し実戦復帰可能になりました。",
                            team_id=team.id,
                            player_id=p.id,
                        )
                    )
        else:
            p.fatigue = max(0, p.fatigue - rec_amt)

        # Condition fluctuation
        if rng.random() < 0.08:
            p.condition = _clamp(p.condition + rng.choice([-1, 1]), 1, 5)

        # Injury roll (only healthy 1st squad players)
        if p.squad == "1軍" and p.injury_days == 0:
            base_prob = 0.0014 * (1.0 + (p.fatigue / 100.0) * 1.45) * med_mult
            if "ケガしにくい" in p.traits:
                base_prob *= 0.60
            if "ガラスの膝" in p.traits or "ガラスの肩" in p.traits:
                base_prob *= 1.85
            if rng.random() < base_prob:
                inj_name, lo, hi = rng.choice(INJURY_TYPES)
                days = int(round(rng.randint(lo, hi) * max(0.6, med_mult)))
                p.injury_days = max(5, days)
                p.injury_name = inj_name
                p.squad = "2軍"
                if is_player_team:
                    events.append(
                        GameEvent(
                            id=state.alloc_id("E"),
                            year=state.year,
                            date_str=state.current_date,
                            category="injury",
                            severity="critical",
                            title=f"🚑 主力離脱: {p.name} ({p.pos_label})",
                            message=f"{p.name}が『{inj_name}』で全治{p.injury_days}日の離脱となりました。\n監督おまかせ編成で代役を補充するか、編成画面で1軍入れ替えを行ってください。",
                            team_id=team.id,
                            player_id=p.id,
                        )
                    )

        # In-season training progress & two-way development
        if p.injury_days == 0 and p.age <= 30:
            focus = p.training_focus
            if focus == "二刀流挑戦" and not p.is_two_way:
                if rng.random() < 0.09 * lab_mult:
                    p.two_way_progress = min(100, p.two_way_progress + rng.randint(4, 9))
                    if p.two_way_progress >= 100:
                        p.is_two_way = True
                        if not p.sub_positions:
                            p.sub_positions.append("RF" if p.is_pitcher else "P")
                        # Boost weak side to playable floor
                        if p.is_pitcher:
                            p.bat_ratings.contact = max(p.bat_ratings.contact, 58)
                            p.bat_ratings.power = max(p.bat_ratings.power, 62)
                            p.bat_ratings.eye = max(p.bat_ratings.eye, 56)
                        else:
                            p.pit_ratings.velocity = max(p.pit_ratings.velocity, 149)
                            p.pit_ratings.control = max(p.pit_ratings.control, 56)
                            p.pit_ratings.stamina = max(p.pit_ratings.stamina, 58)
                            if len(p.pit_ratings.pitches) < 2:
                                p.pit_ratings.pitches["スライダー"] = 3
                        p.popularity = min(99, p.popularity + 22)
                        if is_player_team:
                            events.append(
                                GameEvent(
                                    id=state.alloc_id("E"),
                                    year=state.year,
                                    date_str=state.current_date,
                                    category="two_way",
                                    severity="critical",
                                    title=f"🌟 二刀流開眼！ {p.name}",
                                    message=f"{p.name}が投打二刀流の壁を突破し、公式戦での二刀流起用が解禁されました！\nファン人気も急上昇し集客に大きく貢献します。",
                                    team_id=team.id,
                                    player_id=p.id,
                                )
                            )
            elif rng.random() < 0.015 * lab_mult:
                _apply_micro_training(p, focus)

        # Awakening miracle event (once per player, age <= 28)
        if not p.awakened and p.age <= 28 and p.injury_days == 0:
            awake_prob = (0.00055 if is_player_team else 0.00030) * lab_mult
            if p.growth_type == "晩成" and 23 <= p.age <= 28:
                awake_prob *= 1.4
            if rng.random() < awake_prob:
                p.awakened = True
                gain = rng.randint(8, 15)
                if p.is_pitcher:
                    p.pit_ratings.velocity = min(165, p.pit_ratings.velocity + rng.randint(2, 5))
                    p.pit_ratings.control = _clamp(p.pit_ratings.control + gain)
                    p.pit_ratings.stamina = _clamp(p.pit_ratings.stamina + gain // 2)
                    p.pit_ratings.potential = _clamp(p.pit_ratings.potential + 12)
                    for k in list(p.pit_ratings.pitches.keys())[:2]:
                        p.pit_ratings.pitches[k] = min(7, p.pit_ratings.pitches[k] + 1)
                    if "ノビ◎" not in p.traits:
                        p.traits.append("ノビ◎")
                else:
                    p.bat_ratings.contact = _clamp(p.bat_ratings.contact + gain)
                    p.bat_ratings.power = _clamp(p.bat_ratings.power + gain)
                    p.bat_ratings.eye = _clamp(p.bat_ratings.eye + gain // 2)
                    p.bat_ratings.potential = _clamp(p.bat_ratings.potential + 12)
                    if "アベレージヒッター" not in p.traits:
                        p.traits.append("アベレージヒッター")
                p.popularity = min(99, p.popularity + 16)
                if is_player_team:
                    events.append(
                        GameEvent(
                            id=state.alloc_id("E"),
                            year=state.year,
                            date_str=state.current_date,
                            category="awakening",
                            severity="critical",
                            title=f"⚡ 選手覚醒！ {p.name} ({p.age}歳)",
                            message=f"{p.name}が才能を一気に開花させ『覚醒』しました！\n主要能力が大幅に上昇（+{gain}前後）し特殊能力を獲得しました。",
                            team_id=team.id,
                            player_id=p.id,
                        )
                    )

        # Career milestone checks
        if is_player_team:
            cb = p.career_bat_total
            cp = p.career_pit_total
            checks = [
                (cb.h, 1000, "1000安打"),
                (cb.h, 1500, "1500安打"),
                (cb.h, 2000, "2000安打"),
                (cb.hr, 100, "100本塁打"),
                (cb.hr, 200, "200本塁打"),
                (cb.hr, 300, "300本塁打"),
                (cp.w, 100, "100勝"),
                (cp.w, 150, "150勝"),
                (cp.w, 200, "200勝"),
                (cp.sv, 100, "100セーブ"),
                (cp.sv, 200, "200セーブ"),
                (cp.sv, 250, "250セーブ"),
            ]
            for val, target, label in checks:
                if val >= target and label not in p.milestones_reached:
                    p.milestones_reached.append(label)
                    p.popularity = min(99, p.popularity + (18 if target in (2000, 200, 250, 300) else 8))
                    sev = "critical" if label in ("2000安打", "200勝", "250セーブ", "300本塁打") else "important"
                    events.append(
                        GameEvent(
                            id=state.alloc_id("E"),
                            year=state.year,
                            date_str=state.current_date,
                            category="milestone",
                            severity=sev,
                            title=f"🏆 通算記録達成: {p.name}『{label}』",
                            message=f"{team.name}の{p.name}が通算{label}の金字塔を打ち立てました！\n球場グッズ売上とファン支持も上昇します。",
                            team_id=team.id,
                            player_id=p.id,
                        )
                    )
                    team.fan_base += 12000 if sev == "critical" else 4000

    # Keep lineups healthy if delegated or missing critical slot
    if team.manager_delegated:
        auto_organize_team(team)
    return events


def _apply_micro_training(p: Player, focus: str) -> None:
    if p.is_pitcher:
        pr = p.pit_ratings
        if pr.overall >= pr.potential:
            return
        if focus == "球速アップ":
            pr.velocity = min(165, pr.velocity + 1)
        elif focus == "制球・コマンド":
            pr.control = _clamp(pr.control + 1)
        elif focus == "スタミナ強化":
            pr.stamina = _clamp(pr.stamina + 1)
        elif focus == "変化球磨き":
            if pr.pitches:
                k = next(iter(pr.pitches.keys()))
                pr.pitches[k] = min(7, pr.pitches[k] + 1)
        else:
            pr.control = _clamp(pr.control + 1)
    else:
        br = p.bat_ratings
        if br.overall >= br.potential:
            return
        if focus == "ミート強化":
            br.contact = _clamp(br.contact + 1)
        elif focus == "長打・パワー改造":
            br.power = _clamp(br.power + 1)
        elif focus == "選球眼・出塁":
            br.eye = _clamp(br.eye + 1)
        elif focus == "走塁・スピード":
            br.speed = _clamp(br.speed + 1)
        elif focus == "守備・送球鍛錬":
            br.fielding = _clamp(br.fielding + 1)
            br.catching = _clamp(br.catching + 1)
        else:
            br.contact = _clamp(br.contact + 1)


def _charge_card_expenses(state: LeagueState, team: Team) -> List[GameEvent]:
    """Spread payroll, stadium maintenance, and staff costs evenly across 48 cards."""
    events: List[GameEvent] = []
    payroll_slice = int(round(team.total_payroll / 48.0))
    lv_sum = sum(team.ballpark.levels.values())
    maint_slice = int(round((14000 + lv_sum * 3200) / 48.0))
    scout_slice = int(round((12000 + team.scout_level * 4500 + team.coach_level * 4000) / 48.0))
    tot = payroll_slice + maint_slice + scout_slice

    team.ledger.payroll_exp += payroll_slice
    team.ledger.stadium_maint_exp += maint_slice
    team.ledger.staff_scout_exp += scout_slice
    team.funds -= tot

    if team.id == state.player_team_id and team.funds < 30000 and not team.low_funds_warned:
        team.low_funds_warned = True
        events.append(
            GameEvent(
                id=state.alloc_id("E"),
                year=state.year,
                date_str=state.current_date,
                category="finance",
                severity="critical",
                title="⚠ 資金残高アラート",
                message=f"球団資金が {format_money(team.funds)} まで低下しています。\nチケット価格や設備投資・トレードによる年俸見直しをご検討ください。",
                team_id=team.id,
            )
        )
    elif team.id == state.player_team_id and team.funds >= 60000:
        team.low_funds_warned = False
    return events


def advance_one_day(state: LeagueState, rng: Optional[random.Random] = None) -> List[GameEvent]:
    """Simulate a single day across all 12 clubs (or 1 postseason game day)."""
    if rng is None:
        rng = random.Random()

    if state.phase == "offseason":
        return []

    if state.phase == "postseason":
        return _advance_postseason_day(state, rng)

    if state.current_card_idx >= len(state.cards):
        return _start_postseason(state)

    card = state.cards[state.current_card_idx]
    day_idx = card.days_completed
    date_str = card.dates[min(day_idx, len(card.dates) - 1)]
    state.current_date = date_str
    stage = "interleague" if card.is_interleague else "regular"

    events: List[GameEvent] = []
    for home_id, away_id in card.matchups:
        home = state.teams[home_id]
        away = state.teams[away_id]
        gs = simulate_game(state, home, away, date_str, card.card_index, day_idx + 1, stage, rng, record_season_stats=True)
        card.results.append(gs)

    card.days_completed += 1

    # Daily recovery, injuries, awakenings, milestones
    for tid, team in state.teams.items():
        evs = _apply_daily_recovery_and_events(state, team, rng, is_player_team=(tid == state.player_team_id))
        events.extend(evs)

    # Check if card just completed
    if card.is_completed:
        # Advance scouting progress
        from management import advance_scouting_for_card, maybe_generate_ai_trade_offer

        advance_scouting_for_card(state, rng)

        # Charge periodic expenses & check finance warning
        for team in state.teams.values():
            events.extend(_charge_card_expenses(state, team))

        # Build player team card result summary
        pt_id = state.player_team_id
        pt_games = [g for g in card.results if g.home_id == pt_id or g.away_id == pt_id]
        if pt_games:
            w = sum(
                1
                for g in pt_games
                if (g.home_id == pt_id and g.home_score > g.away_score)
                or (g.away_id == pt_id and g.away_score > g.home_score)
            )
            l = sum(
                1
                for g in pt_games
                if (g.home_id == pt_id and g.home_score < g.away_score)
                or (g.away_id == pt_id and g.away_score < g.home_score)
            )
            d = len(pt_games) - w - l
            opp_id = pt_games[0].away_id if pt_games[0].home_id == pt_id else pt_games[0].home_id
            opp = state.teams[opp_id]
            is_home_card = (pt_games[0].home_id == pt_id)
            tot_att = sum(g.attendance for g in pt_games if g.home_id == pt_id)
            tot_rev = sum(g.revenue_man for g in pt_games if g.home_id == pt_id)

            # Fan base adjustment based on results
            pt = state.player_team
            if w > l:
                pt.fan_base += int(round((w - l) * 2800 * pt.ballpark.vision_bonus))
            elif l > w:
                pt.fan_base = max(180000, pt.fan_base - (l - w) * 900)

            summary_obj = {
                "card_index": card.card_index,
                "date_range": f"{card.dates[0]}〜{card.dates[-1]}",
                "is_interleague": card.is_interleague,
                "opp_name": opp.name,
                "opp_short": opp.short_name,
                "is_home": is_home_card,
                "w": w,
                "l": l,
                "d": d,
                "attendance": tot_att,
                "revenue_man": tot_rev,
                "games": [g.to_dict() for g in pt_games],
            }
            state.card_summaries_log.append(summary_obj)

            tag = "交流戦 " if card.is_interleague else ""
            loc = "本拠地" if is_home_card else "敵地"
            score_lines = []
            for g in pt_games:
                my_s = g.home_score if g.home_id == pt_id else g.away_score
                op_s = g.away_score if g.home_id == pt_id else g.home_score
                mark = "○" if my_s > op_s else ("●" if my_s < op_s else "△")
                score_lines.append(f"{g.date_str} {mark} {my_s}-{op_s} (勝:{g.win_pitcher or '-'} / 敗:{g.loss_pitcher or '-'})")
            card_ev = GameEvent(
                id=state.alloc_id("E"),
                year=state.year,
                date_str=card.dates[-1],
                category="card_result",
                severity="info",
                title=f"{tag}第{card.card_index + 1}カード終了 vs {opp.short_name} ({loc}) 【{w}勝{l}敗{f'{d}分' if d else ''}】",
                message="\n".join(score_lines),
                team_id=pt_id,
                payload=summary_obj,
            )
            events.append(card_ev)

        # Occasional AI trade offer before deadline
        if not state.trade_deadline_passed and 4 <= card.card_index <= 30 and rng.random() < 0.14:
            offer = maybe_generate_ai_trade_offer(state, rng)
            if offer:
                from_t = state.teams[offer.from_team_id]
                events.append(
                    GameEvent(
                        id=state.alloc_id("E"),
                        year=state.year,
                        date_str=card.dates[-1],
                        category="trade_offer",
                        severity="important",
                        title=f"🤝 トレード打診: {from_t.name}",
                        message=offer.message,
                        team_id=offer.from_team_id,
                        payload={"trade_id": offer.id},
                    )
                )

        # Trade deadline notice
        if card.card_index == 31:
            events.append(
                GameEvent(
                    id=state.alloc_id("E"),
                    year=state.year,
                    date_str=card.dates[-1],
                    category="finance",
                    severity="important",
                    title="📅 トレード・新外国人補強期限が終了",
                    message="今季のトレードおよび期中補強期間が締め切られました。現有戦力でシーズン終盤戦を戦い抜きます。",
                    team_id=pt_id,
                )
            )

        state.current_card_idx += 1
        if state.current_card_idx >= len(state.cards):
            events.extend(_start_postseason(state))
        else:
            state.current_date = state.cards[state.current_card_idx].dates[0]

    for ev in events:
        state.events_log.append(ev)
    return events


def advance_one_card(state: LeagueState, rng: Optional[random.Random] = None) -> List[GameEvent]:
    """Advance until the current card (or postseason round step) finishes."""
    if rng is None:
        rng = random.Random()
    if state.phase == "offseason":
        return []
    if state.phase == "postseason":
        return _advance_postseason_day(state, rng)

    collected: List[GameEvent] = []
    start_card = state.current_card_idx
    safety = 0
    while state.phase == "regular" and state.current_card_idx == start_card and safety < 6:
        safety += 1
        evs = advance_one_day(state, rng)
        collected.extend(evs)
        if state.phase != "regular":
            break
    return collected


def _start_postseason(state: LeagueState) -> List[GameEvent]:
    state.phase = "postseason"
    state.current_date = "10月10日"
    c_top = state.league_teams("セントラル")[:3]
    p_top = state.league_teams("パシフィック")[:3]
    state.postseason_series = [
        PostseasonSeries(
            stage_key="cs_first_c",
            title="セ・リーグ CS 1stステージ",
            higher_team_id=c_top[1].id,
            lower_team_id=c_top[2].id,
            wins_needed=2,
            max_games=3,
        ),
        PostseasonSeries(
            stage_key="cs_first_p",
            title="パ・リーグ CS 1stステージ",
            higher_team_id=p_top[1].id,
            lower_team_id=p_top[2].id,
            wins_needed=2,
            max_games=3,
        ),
    ]
    pt_rank = state.team_rank(state.player_team_id)
    if pt_rank <= 3:
        msg = f"祝！{state.player_team.name}は{pt_rank}位でレギュラーシーズンを終え、クライマックスシリーズ進出を決めました！"
    else:
        msg = f"{state.player_team.name}は{pt_rank}位でシーズン終了。ポストシーズン（CS・日本シリーズ）を進行してオフシーズンへ進めます。"
    return [
        GameEvent(
            id=state.alloc_id("E"),
            year=state.year,
            date_str=state.current_date,
            category="postseason",
            severity="critical",
            title="🏁 レギュラーシーズン全日程終了！",
            message=msg,
            team_id=state.player_team_id,
        )
    ]


def _advance_postseason_day(state: LeagueState, rng: random.Random) -> List[GameEvent]:
    events: List[GameEvent] = []
    active = [s for s in state.postseason_series if s.winner_id is None]
    if not active:
        return _enter_offseason(state, rng)

    for s in active:
        s.games_played += 1
        # Home field advantage for higher seed
        higher_home = (s.games_played in (1, 2, 5, 6, 7)) if s.stage_key == "japan_series" else True
        home_id = s.higher_team_id if higher_home else s.lower_team_id
        away_id = s.lower_team_id if higher_home else s.higher_team_id
        gs = simulate_game(
            state,
            state.teams[home_id],
            state.teams[away_id],
            state.current_date,
            99,
            s.games_played,
            "postseason",
            rng,
            record_season_stats=False,
        )
        s.results.append(gs)
        if gs.home_score == gs.away_score:
            s.draws += 1
        else:
            win_id = home_id if gs.home_score > gs.away_score else away_id
            if win_id == s.higher_team_id:
                s.higher_wins += 1
            else:
                s.lower_wins += 1

        if s.higher_wins >= s.wins_needed:
            s.winner_id = s.higher_team_id
        elif s.lower_wins >= s.wins_needed:
            s.winner_id = s.lower_team_id
        elif s.games_played >= s.max_games:
            s.winner_id = s.higher_team_id if s.higher_wins >= s.lower_wins else s.lower_team_id

        if s.winner_id:
            w_name = state.teams[s.winner_id].name
            events.append(
                GameEvent(
                    id=state.alloc_id("E"),
                    year=state.year,
                    date_str=state.current_date,
                    category="postseason",
                    severity="critical" if s.stage_key == "japan_series" else "important",
                    title=f"🏆 {s.title} 決着！ {w_name} 勝利",
                    message=f"{s.higher_wins}勝{s.lower_wins}敗で{w_name}が勝ち上がりました。",
                    team_id=s.winner_id,
                )
            )

    # Progress stages
    keys = {s.stage_key: s for s in state.postseason_series}
    if (
        "cs_final_c" not in keys
        and keys["cs_first_c"].winner_id
        and keys["cs_first_p"].winner_id
    ):
        c1 = state.league_teams("セントラル")[0].id
        p1 = state.league_teams("パシフィック")[0].id
        state.postseason_series.append(
            PostseasonSeries(
                stage_key="cs_final_c",
                title="セ・リーグ CS ファイナル",
                higher_team_id=c1,
                lower_team_id=keys["cs_first_c"].winner_id,
                higher_wins=1,
                advantage_wins=1,
                wins_needed=4,
                max_games=6,
            )
        )
        state.postseason_series.append(
            PostseasonSeries(
                stage_key="cs_final_p",
                title="パ・リーグ CS ファイナル",
                higher_team_id=p1,
                lower_team_id=keys["cs_first_p"].winner_id,
                higher_wins=1,
                advantage_wins=1,
                wins_needed=4,
                max_games=6,
            )
        )
        state.current_date = "10月16日"
    elif (
        "japan_series" not in keys
        and "cs_final_c" in keys
        and keys["cs_final_c"].winner_id
        and keys["cs_final_p"].winner_id
    ):
        c_win = keys["cs_final_c"].winner_id
        p_win = keys["cs_final_p"].winner_id
        # Alternate home field by year
        hi, lo = (p_win, c_win) if (state.year % 2 == 1) else (c_win, p_win)
        state.postseason_series.append(
            PostseasonSeries(
                stage_key="japan_series",
                title=f"{state.year} 日本シリーズ",
                higher_team_id=hi,
                lower_team_id=lo,
                wins_needed=4,
                max_games=7,
            )
        )
        state.current_date = "10月25日"
    elif "japan_series" in keys and keys["japan_series"].winner_id:
        events.extend(_enter_offseason(state, rng))

    for ev in events:
        state.events_log.append(ev)
    return events


def _enter_offseason(state: LeagueState, rng: random.Random) -> List[GameEvent]:
    state.phase = "offseason"
    state.offseason_step = "awards"
    state.current_date = "11月1日"
    from management import finalize_season_awards_and_archive

    summary_ev = finalize_season_awards_and_archive(state, rng)
    return [summary_ev]
