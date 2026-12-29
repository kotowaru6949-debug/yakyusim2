from __future__ import annotations

import math
import os
import random
import tempfile
import unittest

from generator import create_new_league
from management import (
    auto_finish_draft,
    bid_on_fa,
    bulk_renew_contracts,
    execute_trade,
    run_promotion,
    run_retire_and_cut,
    sign_market_player,
    start_next_season,
    upgrade_facility,
)
from models import LeagueState, format_ip
from sim_engine import advance_one_card, auto_organize_team
import storage


class TestBaseballGMCore(unittest.TestCase):
    def test_three_seasons_full_cycle_and_saber_sanity(self) -> None:
        rng = random.Random(42)
        state = create_new_league(player_team_id="C6", start_year=2027, seed=42)

        self.assertEqual(len(state.teams), 12)
        self.assertEqual(len(state.cards), 48)

        for year_idx in range(3):
            target_year = 2027 + year_idx
            self.assertEqual(state.year, target_year)
            self.assertEqual(state.phase, "regular")

            # Run regular season card-by-card
            card_guard = 0
            while state.phase == "regular" and card_guard < 60:
                advance_one_card(state, rng)
                card_guard += 1

            self.assertEqual(state.phase, "postseason", f"Failed to reach postseason in year {target_year}")

            # Verify every team played exactly 143 games
            tot_wins = 0
            tot_losses = 0
            for t in state.teams.values():
                self.assertEqual(t.games_played, 143, f"{t.name} played {t.games_played} games")
                tot_wins += t.wins
                tot_losses += t.losses
            self.assertEqual(tot_wins, tot_losses)

            # Verify league batting average & ERA sanity + no NaN/Inf
            tot_ab = tot_h = tot_ip_outs = tot_er = 0
            two_way_seen = False
            for t in state.teams.values():
                for p in t.players:
                    cb = p.current_bat
                    cp = p.current_pit
                    self.assertFalse(math.isnan(cb.ops) or math.isinf(cb.ops))
                    self.assertFalse(math.isnan(cb.war) or math.isinf(cb.war))
                    self.assertFalse(math.isnan(cp.era) or math.isinf(cp.era))
                    self.assertFalse(math.isnan(cp.fip) or math.isinf(cp.fip))
                    self.assertFalse(math.isnan(cp.war) or math.isinf(cp.war))
                    self.assertEqual(format_ip(cp.ip_outs), f"{cp.ip_outs // 3}.{cp.ip_outs % 3}")
                    tot_ab += cb.ab
                    tot_h += cb.h
                    tot_ip_outs += cp.ip_outs
                    tot_er += cp.er
                    if p.is_two_way and cb.pa > 0 and cp.ip_outs > 0:
                        two_way_seen = True
                        self.assertEqual(p.total_war, round(cb.war + cp.war, 1))

            lg_avg = tot_h / max(1, tot_ab)
            lg_era = (tot_er * 9.0) / max(1.0, tot_ip_outs / 3.0)
            print(f"[Year {target_year}] lg_AVG={lg_avg:.3f} lg_ERA={lg_era:.2f} two_way_active={two_way_seen}")
            self.assertGreater(lg_avg, 0.215)
            self.assertLess(lg_avg, 0.305)
            self.assertGreater(lg_era, 2.30)
            self.assertLess(lg_era, 5.50)

            # Test management actions during year 0
            if year_idx == 0:
                pt = state.player_team
                ok_promo, _ = run_promotion(pt, "kids_day")
                self.assertIsInstance(ok_promo, bool)
                old_cap = pt.ballpark.capacity
                pt.funds += 200000
                ok_up, _ = upgrade_facility(pt, "capacity")
                self.assertTrue(ok_up)
                self.assertGreater(pt.ballpark.capacity, old_cap)

            # Run postseason until offseason
            ps_guard = 0
            while state.phase == "postseason" and ps_guard < 30:
                advance_one_card(state, rng)
                ps_guard += 1
            self.assertEqual(state.phase, "offseason")
            self.assertEqual(state.offseason_step, "awards")

            # Run offseason steps
            run_retire_and_cut(state, rng)
            self.assertEqual(state.offseason_step, "draft")
            auto_finish_draft(state, rng)
            self.assertEqual(state.offseason_step, "contract")
            bulk_renew_contracts(state)
            self.assertEqual(state.offseason_step, "stove")

            if state.fa_declarations:
                fa = state.fa_declarations[0]
                state.player_team.funds += 200000
                bid_on_fa(state, fa["player_id"], fa["expected_salary"] + 15000, 3)

            start_next_season(state, rng=rng)
            self.assertEqual(state.year, target_year + 1)
            self.assertEqual(state.phase, "regular")

        self.assertEqual(len(state.league_history), 3)
        self.assertEqual(len(state.player_team.history), 3)

    def test_save_load_roundtrip(self) -> None:
        rng = random.Random(7)
        state = create_new_league(player_team_id="P6", start_year=2027, seed=7)
        for _ in range(3):
            advance_one_card(state, rng)

        with tempfile.TemporaryDirectory() as tmpdir:
            orig_dir = storage.SAVES_DIR
            storage.SAVES_DIR = tmpdir
            try:
                storage.save_game(state, "unittest_slot")
                loaded = storage.load_game("unittest_slot")
            finally:
                storage.SAVES_DIR = orig_dir

        self.assertEqual(loaded.year, state.year)
        self.assertEqual(loaded.current_card_idx, state.current_card_idx)
        self.assertEqual(loaded.player_team.wins, state.player_team.wins)
        self.assertEqual(loaded.player_team.funds, state.player_team.funds)
        self.assertEqual(len(loaded.player_team.players), len(state.player_team.players))
        self.assertEqual(loaded.to_dict(), state.to_dict())

    def test_trade_and_market_signing(self) -> None:
        state = create_new_league(player_team_id="C6", start_year=2027, seed=99)
        pt = state.player_team
        pt.funds += 300000
        old_cnt = len(pt.players)
        ok, msg = sign_market_player(state, state.foreign_market[0].id, "foreign")
        self.assertTrue(ok, msg)
        self.assertEqual(len(pt.players), old_cnt + 1)

        other = state.teams["C1"]
        give_p = min(pt.players, key=lambda p: p.overall_rating)
        recv_p = min(other.players, key=lambda p: p.overall_rating)
        ok_t, msg_t = execute_trade(state, pt.id, other.id, [give_p.id], [recv_p.id], cash_man=80000, force_accept=False)
        self.assertTrue(ok_t, msg_t)

    def test_gui_smoke_all_views_and_modal(self) -> None:
        import tkinter as tk
        from models import GameEvent
        from ui.app import BallparkGMApp, EventPauseDialog, NewGameDialog
        from ui.views_player_modal import PlayerDetailModal

        root = tk.Tk()
        root.withdraw()
        try:
            state = create_new_league(player_team_id="C6", start_year=2027, seed=123)
            app = BallparkGMApp(root, state=state, skip_dialog=True)
            app.step_card()
            app.step_day()

            for view_key in ("dashboard", "roster", "stats", "management", "transactions"):
                app.show_view(view_key)
                root.update_idletasks()

            # Test NewGameDialog and EventPauseDialog construction
            ng = NewGameDialog(root, app.font_family)
            root.update_idletasks()
            ng.destroy()

            ev = GameEvent(
                id="E_TEST",
                year=2027,
                date_str="5月1日",
                category="injury",
                severity="critical",
                title="テスト長期イベント通知",
                message="長いメッセージテスト\n" * 12,
                team_id="C6",
            )
            ep = EventPauseDialog(root, ev, app.font_family, lambda _a: None)
            root.update_idletasks()
            ep.destroy()

            # Test two-way player detail modal
            tw_p = next((p for p in app.state.player_team.players if p.is_two_way), app.state.player_team.players[0])
            modal = PlayerDetailModal(root, tw_p, app.state.player_team.name, app.font_family)
            root.update_idletasks()
            modal.destroy()

            # Verify offseason rendering as well (awards & preseason)
            rng = random.Random(123)
            guard = 0
            while app.state.phase != "offseason" and guard < 80:
                advance_one_card(app.state, rng)
                guard += 1
            self.assertEqual(app.state.phase, "offseason")
            app.show_view("transactions")
            app.views["transactions"].select_offseason_tab()
            root.update_idletasks()

            app.state.offseason_step = "preseason"
            app.refresh_all()
            root.update_idletasks()
        finally:
            root.destroy()

    def test_npb_real_data_season(self) -> None:
        from npb_data import create_npb_league, get_available_npb_years, has_local_npb_data

        self.assertTrue(has_local_npb_data())
        years = get_available_npb_years()
        self.assertIn(2026, years)
        self.assertIn(2005, years)

        state = create_npb_league(player_team_id="NPB_T", year=2026, seed=42)
        self.assertEqual(len(state.teams), 12)
        self.assertEqual(state.year, 2026)

        tigers = state.teams["NPB_T"]
        names = [p.name for p in tigers.players]
        self.assertTrue(any("佐藤" in n and "輝明" in n for n in names), f"Missing real player in {names[:15]}")
        sato = next(p for p in tigers.players if "佐藤" in p.name and "輝明" in p.name)
        self.assertGreaterEqual(sato.bat_ratings.power, 90)
        self.assertGreaterEqual(len(tigers.players), 44)

        rng = random.Random(42)
        guard = 0
        while state.phase == "regular" and guard < 60:
            advance_one_card(state, rng)
            guard += 1
        self.assertEqual(state.phase, "postseason")
        for t in state.teams.values():
            self.assertEqual(t.games_played, 143)

        # Postseason -> offseason
        ps_guard = 0
        while state.phase == "postseason" and ps_guard < 30:
            advance_one_card(state, rng)
            ps_guard += 1
        self.assertEqual(state.phase, "offseason")

        # Save/load roundtrip on real NPB state
        with tempfile.TemporaryDirectory() as tmpdir:
            orig_dir = storage.SAVES_DIR
            storage.SAVES_DIR = tmpdir
            try:
                storage.save_game(state, "npb_slot")
                loaded = storage.load_game("npb_slot")
            finally:
                storage.SAVES_DIR = orig_dir
        self.assertEqual(loaded.year, 2026)
        self.assertEqual(loaded.player_team.name, "阪神タイガース")


if __name__ == "__main__":
    unittest.main()
