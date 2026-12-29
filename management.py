from __future__ import annotations

import random
from typing import Any, Dict, List, Optional, Tuple

from generator import (
    SPONSOR_CATALOG,
    assign_initial_owner_goal,
    estimate_salary_from_rating,
    generate_draft_pool,
    generate_foreign_market,
    generate_season_schedule,
    make_sponsor_from_preset,
)
from models import (
    DraftProspect,
    FACILITY_DEFS,
    FinanceLedger,
    GameEvent,
    HallOfFameEntry,
    LeagueState,
    OwnerGoal,
    Player,
    SeasonBattingStats,
    SeasonPitchingStats,
    Team,
    TeamYearHistory,
    TradeProposal,
    YearlyRecord,
    format_money,
)


def _clamp(v: float, lo: int = 1, hi: int = 99) -> int:
    return max(lo, min(hi, int(round(v))))


def upgrade_facility(team: Team, fac_key: str) -> Tuple[bool, str]:
    if fac_key not in FACILITY_DEFS:
        return False, "不正な施設キーです。"
    cur_lv = team.ballpark.levels.get(fac_key, 1)
    if cur_lv >= 5:
        return False, "既に最大レベル（Lv.5）に到達しています。"
    cost = FACILITY_DEFS[fac_key]["costs"][cur_lv]
    if team.funds < cost:
        return False, f"資金が不足しています（必要: {format_money(cost)} / 現在: {format_money(team.funds)}）。"
    team.funds -= cost
    team.ledger.facility_invest_exp += cost
    team.ballpark.levels[fac_key] = cur_lv + 1
    if fac_key == "hometown":
        team.fan_base += 45000
    name = FACILITY_DEFS[fac_key]["name"]
    return True, f"『{name}』を Lv.{cur_lv + 1} に増強しました！（費用: {format_money(cost)}）"


def run_promotion(team: Team, promo_key: str) -> Tuple[bool, str]:
    from sim_engine import PROMO_EVENTS

    if promo_key not in PROMO_EVENTS:
        return False, "不明な施策です。"
    if promo_key in team.ballpark.promotions_used:
        return False, "この施策は今季すでに実施済みです。"
    pdef = PROMO_EVENTS[promo_key]
    if team.funds < pdef["cost"]:
        return False, f"資金が不足しています（必要: {format_money(pdef['cost'])}）。"
    team.funds -= pdef["cost"]
    team.ledger.promo_exp += pdef["cost"]
    team.fan_base += pdef["fan_gain"]
    team.ballpark.promotions_used.append(promo_key)
    if promo_key == "analytics_camp":
        for p in team.first_squad_players():
            p.morale = min(100, p.morale + 10)
            if p.condition < 5:
                p.condition += 1
    return True, f"『{pdef['name']}』を実施しました！（ファン +{pdef['fan_gain']:,}人）"


def advance_scouting_for_card(state: LeagueState, rng: random.Random) -> None:
    pt = state.player_team
    # Every card advances scouting level on a subset of prospects weighted by scout_focus
    num_checks = 4 + pt.scout_level * 3
    focus = pt.scout_focus
    undrafted = [pr for pr in state.draft_pool if pr.drafted_by is None]
    if not undrafted:
        return
    weights = []
    for pr in undrafted:
        w = 1.0
        if focus == "投手重視" and pr.player.is_pitcher:
            w = 3.0
        elif focus == "野手重視" and not pr.player.is_pitcher:
            w = 3.0
        elif focus == "高校生発掘" and pr.origin == "高校生":
            w = 3.0
        elif focus == "即戦力重視" and pr.origin in ("大学生", "社会人"):
            w = 3.0
        elif focus == "二刀流探索" and (pr.player.is_two_way or pr.player.two_way_progress >= 25):
            w = 5.0
        if pr.scouted_level >= 5:
            w *= 0.1
        weights.append(w)

    picked = rng.choices(undrafted, weights=weights, k=min(num_checks, len(undrafted)))
    for pr in picked:
        if pr.scouted_level < 5:
            pr.scouted_level += 1


def evaluate_player_trade_value(p: Player) -> float:
    ovr = p.overall_rating
    pot = max(p.pit_ratings.potential, p.bat_ratings.potential) if p.is_two_way else (
        p.pit_ratings.potential if p.is_pitcher else p.bat_ratings.potential
    )
    age_mult = 1.25 if p.age <= 24 else (1.05 if p.age <= 29 else max(0.45, 1.0 - (p.age - 29) * 0.08))
    tw_bonus = 22.0 if p.is_two_way else 0.0
    salary_penalty = (p.salary / 10000.0) * 1.4
    return max(5.0, (ovr * 0.72 + pot * 0.28 + tw_bonus) * age_mult - salary_penalty)


def execute_trade(
    state: LeagueState,
    from_team_id: str,
    to_team_id: str,
    give_ids: List[str],
    recv_ids: List[str],
    cash_man: int = 0,
    force_accept: bool = False,
) -> Tuple[bool, str]:
    if state.trade_deadline_passed and state.phase == "regular":
        return False, "今季のトレード期限（7月末）を過ぎています。"
    t_from = state.teams[from_team_id]
    t_to = state.teams[to_team_id]
    give_ps = [t_from.get_player(pid) for pid in give_ids]
    recv_ps = [t_to.get_player(pid) for pid in recv_ids]
    give_ps = [p for p in give_ps if p is not None]
    recv_ps = [p for p in recv_ps if p is not None]

    if not give_ps and not recv_ps:
        return False, "交換する選手を選択してください。"
    if cash_man > 0 and t_from.funds < cash_man:
        return False, "提示する金銭が球団資金を上回っています。"

    val_give = sum(evaluate_player_trade_value(p) for p in give_ps) + (cash_man / 1200.0)
    val_recv = sum(evaluate_player_trade_value(p) for p in recv_ps)

    if not force_accept:
        # AI demands at least 95% fair value
        if val_give < val_recv * 0.95:
            diff_pct = int(round((1.0 - val_give / max(1.0, val_recv)) * 100))
            return False, f"{t_to.short_name}に拒否されました（提示価値が約{diff_pct}%不足しています）。"

    # Execute roster swap
    for p in give_ps:
        t_from.players.remove(p)
        p.squad = "1軍" if p.overall_rating >= 58 else "2軍"
        t_to.players.append(p)
    for p in recv_ps:
        t_to.players.remove(p)
        p.squad = "1軍" if p.overall_rating >= 58 else "2軍"
        t_from.players.append(p)

    t_from.funds -= cash_man
    t_to.funds += cash_man
    if cash_man > 0:
        t_from.ledger.signing_trade_exp += cash_man
        t_to.ledger.other_rev += cash_man
    elif cash_man < 0:
        t_from.ledger.other_rev += abs(cash_man)
        t_to.ledger.signing_trade_exp += abs(cash_man)

    from sim_engine import auto_organize_team

    if t_from.manager_delegated or from_team_id != state.player_team_id:
        auto_organize_team(t_from)
    if t_to.manager_delegated or to_team_id != state.player_team_id:
        auto_organize_team(t_to)

    g_names = ", ".join(p.name for p in give_ps) or "なし"
    r_names = ", ".join(p.name for p in recv_ps) or "なし"
    cash_txt = f"＋金銭{format_money(cash_man)}" if cash_man > 0 else ""
    msg = f"トレード成立！ [{t_from.short_name}] {g_names}{cash_txt} ⇄ [{t_to.short_name}] {r_names}"
    state.events_log.append(
        GameEvent(
            id=state.alloc_id("E"),
            year=state.year,
            date_str=state.current_date,
            category="system",
            severity="important",
            title="🤝 トレード成立",
            message=msg,
            team_id=state.player_team_id,
        )
    )
    return True, msg


def maybe_generate_ai_trade_offer(state: LeagueState, rng: random.Random) -> Optional[TradeProposal]:
    pt = state.player_team
    others = [t for tid, t in state.teams.items() if tid != pt.id]
    ai_t = rng.choice(others)

    pt_cands = [p for p in pt.players if 22 <= p.age <= 32 and not p.is_two_way and p.overall_rating >= 52]
    ai_cands = [p for p in ai_t.players if 22 <= p.age <= 31 and not p.is_two_way and p.overall_rating >= 54]
    if not pt_cands or not ai_cands:
        return None
    target_pt = rng.choice(pt_cands)
    target_val = evaluate_player_trade_value(target_pt)
    matched = [p for p in ai_cands if abs(evaluate_player_trade_value(p) - target_val) <= 12.0]
    if not matched:
        return None
    give_ai = rng.choice(matched)
    prop = TradeProposal(
        id=state.alloc_id("TR"),
        from_team_id=ai_t.id,
        to_team_id=pt.id,
        give_player_ids=[give_ai.id],
        receive_player_ids=[target_pt.id],
        cash_man=0,
        message=(
            f"{ai_t.name}より電撃トレード打診！\n"
            f"相手提示: {give_ai.name} ({give_ai.pos_label}, {give_ai.age}歳, 総合{give_ai.overall_rating})\n"
            f"獲得希望: {target_pt.name} ({target_pt.pos_label}, {target_pt.age}歳, 総合{target_pt.overall_rating})"
        ),
    )
    state.pending_trades.append(prop)
    return prop


def sign_market_player(state: LeagueState, player_id: str, source: str) -> Tuple[bool, str]:
    pt = state.player_team
    if len(pt.players) >= 70:
        return False, "支配下登録上限（70名）に達しています。"
    pool = state.foreign_market if source == "foreign" else state.free_agents
    target = next((p for p in pool if p.id == player_id), None)
    if not target:
        return False, "対象選手が見つかりません。"
    cost = target.salary
    if pt.funds < cost:
        return False, f"資金が不足しています（契約費用: {format_money(cost)}）。"
    pool.remove(target)
    pt.funds -= cost
    pt.ledger.signing_trade_exp += cost
    target.squad = "1軍" if target.overall_rating >= 58 else "2軍"
    pt.players.append(target)
    return True, f"{target.name}（{target.pos_label}）と契約しました！（契約費用: {format_money(cost)}）"


def _team_postseason_label(state: LeagueState, team_id: str) -> str:
    keys = {s.stage_key: s for s in state.postseason_series}
    if "japan_series" in keys:
        js = keys["japan_series"]
        if js.winner_id == team_id:
            return "日本一 🏆"
        if team_id in (js.higher_team_id, js.lower_team_id):
            return "日本シリーズ進出"
    for k in ("cs_final_c", "cs_final_p"):
        if k in keys and team_id in (keys[k].higher_team_id, keys[k].lower_team_id):
            return "CSファイナル"
    for k in ("cs_first_c", "cs_first_p"):
        if k in keys and team_id in (keys[k].higher_team_id, keys[k].lower_team_id):
            return "CS 1st"
    return f"{state.team_rank(team_id)}位"


def finalize_season_awards_and_archive(state: LeagueState, rng: random.Random) -> GameEvent:
    """Compute annual league titles, MVP, Rookie of the Year, Sawamura, Hall of Fame, goals & archives."""
    summary_lines: List[str] = [f"【{state.year}年 シーズン表彰・決算サマリー】"]
    awards_bundle: Dict[str, Any] = {"year": state.year, "leagues": {}}

    for lg in ("セントラル", "パシフィック"):
        teams = state.league_teams(lg)
        all_p = [p for t in teams for p in t.players]
        qual_bat = [p for p in all_p if p.current_bat.pa >= 400]
        qual_pit = [p for p in all_p if p.current_pit.ip_outs >= 120 * 3]

        lg_awards: Dict[str, str] = {}

        def _grant(p: Optional[Player], title: str) -> None:
            if not p:
                return
            label = f"{state.year} {title}"
            p.awards.append(label)
            p.popularity = min(99, p.popularity + 10)
            team_abbr = next((t.short_name for t in teams if p in t.players), "")
            lg_awards[title] = f"{p.name} ({team_abbr})"

        if qual_bat:
            _grant(max(qual_bat, key=lambda p: p.current_bat.avg), f"{lg[:2]}首位打者")
        _grant(max(all_p, key=lambda p: p.current_bat.hr), f"{lg[:2]}本塁打王")
        _grant(max(all_p, key=lambda p: p.current_bat.rbi), f"{lg[:2]}打点王")
        _grant(max(all_p, key=lambda p: p.current_bat.sb), f"{lg[:2]}盗塁王")
        if qual_pit:
            _grant(min(qual_pit, key=lambda p: p.current_pit.era), f"{lg[:2]}最優秀防御率")
        _grant(max(all_p, key=lambda p: p.current_pit.w), f"{lg[:2]}最多勝")
        _grant(max(all_p, key=lambda p: p.current_pit.so), f"{lg[:2]}最多奪三振")
        _grant(max(all_p, key=lambda p: p.current_pit.sv), f"{lg[:2]}最多セーブ")

        # MVP (champion team bias + total WAR)
        champ = teams[0]
        mvp_p = max(all_p, key=lambda p: p.total_war + (1.2 if p in champ.players else 0.0))
        _grant(mvp_p, f"{lg[:2]}MVP")

        # Rookie of the year
        rookies = [p for p in all_p if p.is_rookie_eligible and (p.current_bat.pa >= 80 or p.current_pit.ip_outs >= 60)]
        if rookies:
            _grant(max(rookies, key=lambda p: p.total_war), f"{lg[:2]}新人王")

        awards_bundle["leagues"][lg] = {
            "champion": champ.name,
            "standings": [f"{i+1}位 {t.short_name} ({t.wins}-{t.losses}-{t.draws})" for i, t in enumerate(teams)],
            "awards": lg_awards,
        }
        summary_lines.append(f"\n[{lg}・リーグ] 優勝: {champ.name}")
        summary_lines.append(f"  MVP: {lg_awards.get(f'{lg[:2]}MVP', '-')} / 首位打者: {lg_awards.get(f'{lg[:2]}首位打者', '-')} / 本塁打王: {lg_awards.get(f'{lg[:2]}本塁打王', '-')} / 最多勝: {lg_awards.get(f'{lg[:2]}最多勝', '-')}")

    # Sawamura award (best SP across both leagues)
    all_sp = [p for t in state.teams.values() for p in t.players if p.current_pit.ip_outs >= 140 * 3]
    if all_sp:
        sw = max(all_sp, key=lambda p: p.current_pit.w * 0.4 + p.current_pit.qs * 0.35 + (4.5 - p.current_pit.era) * 3.0)
        sw.awards.append(f"{state.year} 沢村賞")
        t_sw = next((t.short_name for t in state.teams.values() if sw in t.players), "")
        awards_bundle["sawamura"] = f"{sw.name} ({t_sw})"
        summary_lines.append(f"\n沢村賞: {sw.name} ({t_sw})")

    # Japan Series winner
    js = next((s for s in state.postseason_series if s.stage_key == "japan_series"), None)
    awards_bundle["japan_champion"] = state.teams[js.winner_id].name if (js and js.winner_id) else "-"
    summary_lines.append(f"日本一: {awards_bundle['japan_champion']}")

    # Evaluate sponsors & owner goals + archive team year history + player yearly records
    for team in state.teams.values():
        rk = state.team_rank(team.id)
        if team.sponsor and not team.sponsor.achieved:
            sp = team.sponsor
            ok = (
                (sp.condition_type == "rank" and rk <= sp.condition_target)
                or (sp.condition_type == "attendance" and team.home_attendance >= sp.condition_target)
                or (sp.condition_type == "wins" and team.wins >= sp.condition_target)
            )
            if ok:
                sp.achieved = True
                team.funds += sp.bonus_pay
                team.ledger.sponsor_rev += sp.bonus_pay
                if team.id == state.player_team_id:
                    summary_lines.append(f"\n🎉 スポンサー目標達成！ +{format_money(sp.bonus_pay)} ({sp.name})")

        if team.owner_goal:
            g = team.owner_goal
            ok = (
                (g.goal_type == "profit" and team.ledger.net_profit >= g.target_value)
                or (g.goal_type == "attendance" and team.home_attendance >= g.target_value)
                or (g.goal_type == "rank" and rk <= g.target_value)
                or (g.goal_type == "wins" and team.wins >= g.target_value)
            )
            if ok:
                g.status = "達成"
                team.funds += g.reward_funds
                team.ledger.owner_support += g.reward_funds
                team.gm_trust = min(100, team.gm_trust + 14)
                if team.id == state.player_team_id:
                    summary_lines.append(f"🎯 親会社目標達成: 『{g.title}』 (+{format_money(g.reward_funds)})")
            else:
                g.status = "未達"
                team.gm_trust = max(15, team.gm_trust - 12)
                if team.id == state.player_team_id:
                    summary_lines.append(f"⚠ 親会社目標未達: 『{g.title}』 (GM信頼度低下)")

        # Record yearly stats for each player
        for p in team.players:
            yr_awards = [a.replace(f"{state.year} ", "") for a in p.awards if a.startswith(f"{state.year} ")]
            if p.current_bat.pa > 0 or p.current_pit.ip_outs > 0:
                p.career_history.append(
                    YearlyRecord(
                        year=state.year,
                        team_id=team.id,
                        team_abbr=team.short_name,
                        age=p.age,
                        salary=p.salary,
                        bat=SeasonBattingStats.from_dict(p.current_bat.to_dict()),
                        pit=SeasonPitchingStats.from_dict(p.current_pit.to_dict()),
                        awards=yr_awards,
                    )
                )

        team_mvp_p = max(team.players, key=lambda p: p.total_war)
        team.history.append(
            TeamYearHistory(
                year=state.year,
                rank=rk,
                wins=team.wins,
                losses=team.losses,
                draws=team.draws,
                postseason_result=_team_postseason_label(state, team.id),
                attendance=team.home_attendance,
                net_profit=team.ledger.net_profit,
                funds_end=team.funds,
                fan_base=team.fan_base,
                team_mvp=f"{team_mvp_p.name} (WAR {team_mvp_p.total_war:.1f})",
                draft_first_pick="-",
            )
        )

    state.league_history.append(awards_bundle)
    return GameEvent(
        id=state.alloc_id("E"),
        year=state.year,
        date_str=state.current_date,
        category="postseason",
        severity="critical",
        title=f"🏆 {state.year}年 シーズン終了・年間表彰",
        message="\n".join(summary_lines),
        team_id=state.player_team_id,
    )


def run_retire_and_cut(state: LeagueState, rng: random.Random) -> List[str]:
    """Process player retirements, Hall of Fame inductions, and AI non-tender cuts."""
    logs: List[str] = []
    for team in state.teams.values():
        to_remove: List[Player] = []
        for p in team.players:
            retire_prob = 0.0
            if p.age >= 40:
                retire_prob = 0.72
            elif p.age >= 37 and p.overall_rating <= 58:
                retire_prob = 0.45
            elif p.age >= 35 and p.overall_rating <= 46:
                retire_prob = 0.35
            elif p.is_foreign and p.overall_rating <= 54:
                retire_prob = 0.40

            if rng.random() < retire_prob and len(team.players) - len(to_remove) > 32:
                to_remove.append(p)
                cb = p.career_bat_total
                cp = p.career_pit_total
                if cb.h >= 2000 or cb.hr >= 350 or cp.w >= 170 or cp.sv >= 220 or p.career_war_total >= 45.0:
                    summ = f"通算 {cb.h}安打 {cb.hr}HR" if not p.is_pitcher else f"通算 {cp.w}勝 {cp.sv}S {cp.so}奪三振"
                    state.hall_of_fame.append(
                        HallOfFameEntry(
                            year_inducted=state.year,
                            player_name=p.name,
                            team_abbr=team.short_name,
                            pos=p.pos_label,
                            summary=summ,
                            career_war=p.career_war_total,
                        )
                    )
                    logs.append(f"【殿堂入り候補・引退】{team.short_name} {p.name}（{summ} / WAR {p.career_war_total:.1f}）")
                elif team.id == state.player_team_id:
                    logs.append(f"【現役引退】{p.name} ({p.pos_label}, {p.age}歳)")
        for p in to_remove:
            team.players.remove(p)

        # AI trims weak older players if roster > 64
        if team.id != state.player_team_id:
            while len(team.players) > 64:
                weakest = min(team.players, key=lambda p: p.overall_rating + (20 if p.age <= 22 else 0))
                team.players.remove(weakest)
                state.free_agents.append(weakest)

    # Reveal all draft prospects moderately right before draft
    for pr in state.draft_pool:
        pr.scouted_level = max(pr.scouted_level, 3)

    state.offseason_step = "draft"
    _init_draft_state(state)
    return logs


def _init_draft_state(state: LeagueState) -> None:
    # Waiver order: worst overall win_pct first
    all_teams = sorted(state.teams.values(), key=lambda t: (t.win_pct, t.wins, -t.run_diff, t.id))
    state.draft_state = {
        "round": 1,
        "max_rounds": 5,
        "order": [t.id for t in all_teams],
        "pick_idx": 0,
        "logs": [],
        "finished": False,
        "first_picks": {},
    }


def draft_first_round_bid(state: LeagueState, prospect_player_id: str, rng: random.Random) -> Tuple[bool, List[str]]:
    """Execute 1st-round simultaneous bids with lottery for contested stars + retry picks."""
    ds = state.draft_state
    if ds.get("round", 1) != 1 or ds.get("finished"):
        return False, ["1巡目入札フェーズではありません。"]

    target = next((pr for pr in state.draft_pool if pr.player.id == prospect_player_id and pr.drafted_by is None), None)
    if not target:
        return False, ["指定された候補が見つかりません。"]

    logs: List[str] = ["=== ドラフト1巡目 入札結果 ==="]
    unassigned = list(ds["order"])
    attempt = 1

    while unassigned and attempt <= 5:
        bids: Dict[str, List[str]] = {}
        avail = [pr for pr in state.draft_pool if pr.drafted_by is None]
        if not avail:
            break
        avail.sort(
            key=lambda pr: -(
                pr.player.overall_rating * 0.55
                + (pr.player.pit_ratings.potential if pr.player.is_pitcher else pr.player.bat_ratings.potential) * 0.45
            )
        )

        for tid in unassigned:
            if attempt == 1 and tid == state.player_team_id:
                choice_id = target.player.id
            else:
                top_slice = avail[: max(1, min(6, len(avail)))]
                # Higher priority on top 2 prospects
                ws = [max(1, 7 - i) for i in range(len(top_slice))]
                choice_id = rng.choices(top_slice, weights=ws, k=1)[0].player.id
            bids.setdefault(choice_id, []).append(tid)

        next_unassigned: List[str] = []
        for pid, bidders in bids.items():
            pr = next(x for x in state.draft_pool if x.player.id == pid)
            if len(bidders) == 1:
                winner = bidders[0]
                pr.drafted_by = winner
                pr.draft_round = 1
                _sign_draftee(state, state.teams[winner], pr)
                ds["first_picks"][winner] = f"{pr.player.name}({pr.player.pos_label})"
                prefix = "単独1位!" if attempt == 1 else f"外れ{attempt-1}位確定!"
                logs.append(f"  {prefix} {state.teams[winner].short_name} → {pr.player.name} ({pr.origin} {pr.player.pos_label})")
            else:
                winner = rng.choice(bidders)
                pr.drafted_by = winner
                pr.draft_round = 1
                _sign_draftee(state, state.teams[winner], pr)
                ds["first_picks"][winner] = f"{pr.player.name}({pr.player.pos_label})"
                b_names = ", ".join(state.teams[b].short_name for b in bidders)
                logs.append(f"  ★競合抽選 ({len(bidders)}球団: {b_names}) → {pr.player.name} … 当選: {state.teams[winner].short_name}！")
                for loser in bidders:
                    if loser != winner:
                        next_unassigned.append(loser)

        unassigned = next_unassigned
        attempt += 1

    # Record 1st pick in team history
    for tid, fp_name in ds["first_picks"].items():
        if state.teams[tid].history:
            state.teams[tid].history[-1].draft_first_pick = fp_name

    ds["round"] = 2
    ds["pick_idx"] = 0
    ds["logs"].extend(logs)
    _advance_ai_draft_picks_until_player(state)
    return True, logs


def _sign_draftee(state: LeagueState, team: Team, pr: DraftProspect) -> None:
    p = pr.player
    p.is_rookie_eligible = True
    p.squad = "2軍"
    p.salary = 1500 if pr.draft_round == 1 else (1000 if pr.draft_round == 2 else 700)
    p.draft_info = f"{state.year}年 ドラフト{pr.draft_round}位"
    team.players.append(p)
    signing_fee = 9000 if pr.draft_round == 1 else (5000 if pr.draft_round == 2 else 2500)
    team.funds -= signing_fee
    team.ledger.signing_trade_exp += signing_fee


def _pick_order_for_round(ds: Dict[str, Any]) -> List[str]:
    base = ds["order"]
    return list(base) if ds["round"] % 2 == 0 else list(reversed(base))


def _advance_ai_draft_picks_until_player(state: LeagueState) -> List[str]:
    ds = state.draft_state
    logs: List[str] = []
    while ds["round"] <= ds["max_rounds"]:
        order = _pick_order_for_round(ds)
        while ds["pick_idx"] < len(order):
            tid = order[ds["pick_idx"]]
            if tid == state.player_team_id:
                return logs
            avail = [pr for pr in state.draft_pool if pr.drafted_by is None]
            if not avail:
                ds["finished"] = True
                return logs
            avail.sort(
                key=lambda pr: -(
                    pr.player.overall_rating * 0.55
                    + (pr.player.pit_ratings.potential if pr.player.is_pitcher else pr.player.bat_ratings.potential) * 0.45
                )
            )
            chosen = avail[0]
            chosen.drafted_by = tid
            chosen.draft_round = ds["round"]
            _sign_draftee(state, state.teams[tid], chosen)
            logs.append(f"{ds['round']}位 {state.teams[tid].short_name} → {chosen.player.name} ({chosen.player.pos_label})")
            ds["pick_idx"] += 1
        ds["round"] += 1
        ds["pick_idx"] = 0
    ds["finished"] = True
    ds["logs"].extend(logs)
    return logs


def draft_player_pick(state: LeagueState, prospect_player_id: str) -> Tuple[bool, str]:
    ds = state.draft_state
    if ds.get("finished"):
        return False, "ドラフト会議は終了しています。"
    order = _pick_order_for_round(ds)
    if ds["pick_idx"] >= len(order) or order[ds["pick_idx"]] != state.player_team_id:
        return False, "現在は自球団の指名順ではありません。"
    target = next((pr for pr in state.draft_pool if pr.player.id == prospect_player_id and pr.drafted_by is None), None)
    if not target:
        return False, "候補選手が見つかりません。"
    target.drafted_by = state.player_team_id
    target.draft_round = ds["round"]
    _sign_draftee(state, state.player_team, target)
    msg = f"{ds['round']}位指名: {target.player.name} ({target.origin} {target.player.pos_label}) 交渉権獲得！"
    ds["logs"].append(msg)
    ds["pick_idx"] += 1
    if ds["pick_idx"] >= len(order):
        ds["round"] += 1
        ds["pick_idx"] = 0
    more_logs = _advance_ai_draft_picks_until_player(state)
    ds["logs"].extend(more_logs)
    return True, msg


def auto_finish_draft(state: LeagueState, rng: random.Random) -> List[str]:
    ds = state.draft_state
    logs: List[str] = []
    if ds.get("round", 1) == 1 and not ds.get("finished"):
        avail = [pr for pr in state.draft_pool if pr.drafted_by is None]
        if avail:
            _, l1 = draft_first_round_bid(state, avail[0].player.id, rng)
            logs.extend(l1)
    while not ds.get("finished"):
        order = _pick_order_for_round(ds)
        if ds["pick_idx"] < len(order) and order[ds["pick_idx"]] == state.player_team_id:
            avail = [pr for pr in state.draft_pool if pr.drafted_by is None]
            if not avail:
                ds["finished"] = True
                break
            _, msg = draft_player_pick(state, avail[0].player.id)
            logs.append(msg)
        else:
            logs.extend(_advance_ai_draft_picks_until_player(state))
    state.offseason_step = "contract"
    return logs


def estimate_requested_salary(p: Player) -> int:
    base = estimate_salary_from_rating(p.overall_rating, p.age, is_foreign=p.is_foreign)
    war = p.total_war
    perf_mult = 1.0 + max(-0.22, min(0.55, (war - 1.0) * 0.08))
    req = int(round(max(p.salary * 0.78, min(base * 1.25, p.salary * 1.65)) * perf_mult / 50.0) * 50)
    return max(550, req)


def bulk_renew_contracts(state: LeagueState) -> List[str]:
    logs: List[str] = []
    pt = state.player_team
    # Renew AI teams automatically
    for tid, team in state.teams.items():
        for p in team.players:
            p.contract_years = max(0, p.contract_years - 1)
            if p.contract_years == 0:
                new_sal = estimate_requested_salary(p)
                p.salary = new_sal
                p.contract_years = 1
        if tid == pt.id:
            logs.append(f"全選手の契約更改が完了しました（今季総年俸: {format_money(pt.total_payroll)}）")

    # Prepare FA declarations
    _prepare_fa_declarations(state)
    state.offseason_step = "stove"
    return logs


def _prepare_fa_declarations(state: LeagueState) -> None:
    state.fa_declarations = []
    for tid, team in state.teams.items():
        for p in list(team.players):
            if p.fa_years >= 8 and not p.fa_acquired and not p.is_foreign and p.overall_rating >= 66 and p.age <= 34:
                # 35% chance star players test FA market
                if random.random() < 0.35:
                    req = int(round(estimate_requested_salary(p) * 1.25 / 100.0) * 100)
                    state.fa_declarations.append(
                        {
                            "player_id": p.id,
                            "from_team_id": tid,
                            "name": p.name,
                            "pos": p.pos_label,
                            "age": p.age,
                            "ovr": p.overall_rating,
                            "war": p.total_war,
                            "expected_salary": req,
                            "resolved": False,
                            "winner": "",
                        }
                    )


def bid_on_fa(state: LeagueState, player_id: str, offer_salary: int, years: int) -> Tuple[bool, str]:
    entry = next((x for x in state.fa_declarations if x["player_id"] == player_id and not x["resolved"]), None)
    if not entry:
        return False, "該当するFA選手が見つかりません。"
    pt = state.player_team
    from_t = state.teams[entry["from_team_id"]]
    player = from_t.get_player(player_id)
    if not player:
        entry["resolved"] = True
        return False, "選手データが存在しません。"
    if pt.funds < offer_salary:
        return False, f"資金が不足しています（初年度年俸: {format_money(offer_salary)}）。"

    # Competing AI score
    player_score = offer_salary * (1.0 + (years - 1) * 0.16) * (0.95 + pt.ballpark.hometown_level * 0.04 + pt.win_pct * 0.25)
    ai_best_team = from_t
    ai_best_score = entry["expected_salary"] * 1.05 * (0.95 + from_t.win_pct * 0.20)
    for t in state.teams.values():
        if t.id in (pt.id, from_t.id):
            continue
        if t.funds >= entry["expected_salary"] * 1.4 and t.tier in ("名門", "中堅"):
            sc = entry["expected_salary"] * (1.0 + random.uniform(0.0, 0.30))
            if sc > ai_best_score:
                ai_best_score = sc
                ai_best_team = t

    entry["resolved"] = True
    if player_score >= ai_best_score:
        from_t.players.remove(player)
        player.salary = offer_salary
        player.contract_years = years
        player.fa_acquired = True
        player.squad = "1軍"
        pt.players.append(player)
        pt.funds -= offer_salary
        pt.ledger.signing_trade_exp += offer_salary
        entry["winner"] = pt.short_name
        return True, f"🎉 FA獲得成功！ {player.name} が {format_money(offer_salary)} × {years}年契約で入団しました！"
    else:
        if ai_best_team.id != from_t.id:
            from_t.players.remove(player)
            player.fa_acquired = True
            player.salary = int(entry["expected_salary"] * 1.15)
            ai_best_team.players.append(player)
        entry["winner"] = ai_best_team.short_name
        return False, f"残念ながら {player.name} は {ai_best_team.name} を選択しました。"


def _apply_offseason_aging_and_growth(team: Team, rng: random.Random) -> None:
    lab_mult = team.ballpark.lab_bonus
    for p in team.players:
        p.age += 1
        p.pro_years += 1
        if not p.is_foreign and p.squad == "1軍":
            p.fa_years += 1
        p.fatigue = 0
        p.rest_days_needed = 0
        p.injury_days = 0
        p.injury_name = ""
        p.is_rookie_eligible = False

        # Reset season stats
        p.current_bat = SeasonBattingStats(def_pos=p.primary_pos if not p.is_pitcher else "DH")
        p.current_pit = SeasonPitchingStats()

        # Age growth curve
        peak = {"早熟": 25, "普通": 28, "晩成": 31, "持続": 33}.get(p.growth_type, 28)
        if p.age < peak:
            delta = rng.uniform(1.0, 4.5) * lab_mult
        elif p.age <= peak + 2:
            delta = rng.uniform(-0.8, 1.8) * lab_mult
        else:
            decline_base = -((p.age - (peak + 2)) * 1.15 + rng.uniform(0.3, 2.6))
            if p.growth_type == "持続":
                decline_base *= 0.65
            delta = decline_base

        if p.can_pitch_regularly:
            pr = p.pit_ratings
            cap = pr.potential if delta > 0 else 99
            if delta > 0 and pr.overall >= cap:
                d_eff = 0.0
            else:
                d_eff = delta
            pr.control = _clamp(pr.control + d_eff + rng.gauss(0, 0.8))
            pr.stamina = _clamp(pr.stamina + d_eff * 0.8 + rng.gauss(0, 0.7))
            if d_eff >= 2.0 and pr.velocity < 163 and rng.random() < 0.6:
                pr.velocity += 1
            elif d_eff <= -2.5 and pr.velocity > 134 and rng.random() < 0.65:
                pr.velocity -= 1

        if p.can_bat_regularly:
            br = p.bat_ratings
            cap = br.potential if delta > 0 else 99
            if delta > 0 and br.overall >= cap:
                d_eff = 0.0
            else:
                d_eff = delta
            br.contact = _clamp(br.contact + d_eff + rng.gauss(0, 0.8))
            br.power = _clamp(br.power + d_eff + rng.gauss(0, 0.9))
            br.eye = _clamp(br.eye + d_eff * 0.7 + rng.gauss(0, 0.6))
            br.speed = _clamp(br.speed + (d_eff * 0.4 if d_eff > 0 else d_eff * 1.0))
            br.fielding = _clamp(br.fielding + (d_eff * 0.6 if d_eff > 0 else d_eff * 0.7))


def available_sponsors_for_team(team: Team) -> List[Dict[str, Any]]:
    ht = team.ballpark.hometown_level
    return [sp for sp in SPONSOR_CATALOG if sp["min_hometown_lv"] <= ht]


def start_next_season(state: LeagueState, selected_sponsor_id: Optional[str] = None, rng: Optional[random.Random] = None) -> GameEvent:
    """Transition from offseason preseason directly into the new regular season."""
    if rng is None:
        rng = random.Random()

    state.year += 1
    state.phase = "regular"
    state.offseason_step = ""
    state.current_card_idx = 0
    state.postseason_series = []
    state.pending_trades = []
    state.fa_declarations = []
    state.card_summaries_log = []

    for team in state.teams.values():
        team.wins = 0
        team.losses = 0
        team.draws = 0
        team.runs_scored = 0
        team.runs_allowed = 0
        team.home_attendance = 0
        team.home_games_played = 0
        team.recent_results = []
        team.streak = 0
        team.ballpark.promotions_used = []
        team.ledger = FinanceLedger()
        team.low_funds_warned = False

        # Hometown permanent fan growth
        team.fan_base += team.ballpark.hometown_level * 22000

        # Aging & stat reset
        _apply_offseason_aging_and_growth(team, rng)

        # Assign sponsor
        avail_sp = available_sponsors_for_team(team)
        if team.id == state.player_team_id and selected_sponsor_id:
            sp_preset = next((s for s in avail_sp if s["id"] == selected_sponsor_id), avail_sp[0])
        else:
            sp_preset = avail_sp[-1] if team.tier == "名門" else avail_sp[0]
        team.sponsor = make_sponsor_from_preset(sp_preset)

        # Dynamic owner goal scaling with team progress
        if team.funds < 90000:
            team.owner_goal = OwnerGoal(
                title="黒字経営の徹底",
                goal_type="profit",
                target_value=1,
                reward_funds=45000,
                description="年間黒字を達成し財務体質を健全化せよ（達成報酬 +4.5億円）。",
            )
        elif team.tier == "弱小" and (team.history and team.history[-1].rank >= 4):
            team.owner_goal = OwnerGoal(
                title="シーズン65勝＆観客動員拡大",
                goal_type="wins",
                target_value=65,
                reward_funds=55000,
                description="再建の成果を示し、65勝以上を達成せよ（達成報酬 +5.5億円）。",
            )
        elif team.tier == "名門" or (team.history and team.history[-1].rank <= 2):
            team.owner_goal = OwnerGoal(
                title="リーグ優勝＆黄金期構築",
                goal_type="rank",
                target_value=1,
                reward_funds=90000,
                description="頂点に立ちリーグ優勝を達成せよ（達成報酬 +9億円）。",
            )
        else:
            team.owner_goal = assign_initial_owner_goal(team)

        # Opening cashflow
        bcast = 90000 if team.tier == "名門" else (65000 if team.tier == "中堅" else 48000)
        team.funds += team.sponsor.base_pay + bcast
        team.ledger.sponsor_rev += team.sponsor.base_pay
        team.ledger.broadcast_rev += bcast

        from sim_engine import auto_organize_team

        auto_organize_team(team)

    central_ids = [t.id for t in state.teams.values() if t.league == "セントラル"]
    pacific_ids = [t.id for t in state.teams.values() if t.league == "パシフィック"]
    state.cards = generate_season_schedule(state.year, central_ids, pacific_ids, rng)
    state.current_date = state.cards[0].dates[0]
    state.draft_pool = generate_draft_pool(state, rng)
    state.foreign_market = generate_foreign_market(state, rng)

    ev = GameEvent(
        id=state.alloc_id("E"),
        year=state.year,
        date_str=state.current_date,
        category="system",
        severity="critical",
        title=f"⚾ {state.year}年シーズン 開幕！",
        message=f"{state.year}年プロ野球ペナントレースが開幕しました！\n目標: {state.player_team.owner_goal.title}\nスポンサー: {state.player_team.sponsor.name}",
        team_id=state.player_team_id,
    )
    state.events_log.append(ev)
    return ev
