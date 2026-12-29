from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from models import LeagueState, format_money
from ui.theme import ACCENT_BLUE, ACCENT_GOLD, BG_CARD, BG_PANEL, BORDER, SortableTreeview, TEXT_MAIN, TEXT_MUTED


class StatsView(tk.Frame):
    """Deep sabermetrics leaderboard, team stats comparison & club/league history archive."""

    def __init__(self, parent: tk.Widget, font_family: str, on_open_player: Callable[[str], None]) -> None:
        super().__init__(parent, bg=BG_PANEL)
        self.font_family = font_family
        self.on_open_player = on_open_player
        self._state: Optional[LeagueState] = None

        hdr = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        hdr.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(hdr, text="データ・セイバーメトリクス成績・球団史", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 11, "bold")).pack(side="left")

        self.scope_var = tk.StringVar(value="全12球団")
        ttk.Combobox(hdr, textvariable=self.scope_var, values=["全12球団", "セントラル", "パシフィック", "自球団のみ"], state="readonly", width=14).pack(side="right", padx=4)
        self.scope_var.trace_add("write", lambda *_: self._refresh_tables())

        self.qual_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(hdr, text="規定打席・規定投球回で絞る", variable=self.qual_var, style="Panel.TCheckbutton", command=self._refresh_tables).pack(side="right", padx=10)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # Tab 1: Batting leaders
        fb = ttk.Frame(nb)
        nb.add(fb, text="  打撃成績・指標  ")
        b_cols = [
            ("team", "球団", 56, "center"),
            ("name", "選手名", 132, "w"),
            ("pos", "位置", 72, "center"),
            ("g", "試合", 46, "e"),
            ("pa", "打席", 50, "e"),
            ("avg", "打率", 58, "e"),
            ("hr", "HR", 46, "e"),
            ("rbi", "打点", 48, "e"),
            ("sb", "盗塁", 46, "e"),
            ("obp", "出塁", 58, "e"),
            ("slg", "長打", 58, "e"),
            ("ops", "OPS", 60, "e"),
            ("bbp", "BB%", 54, "e"),
            ("kp", "K%", 54, "e"),
            ("woba", "wOBA", 58, "e"),
            ("wrc", "wRC+", 56, "e"),
            ("uzr", "UZR", 52, "e"),
            ("war", "WAR", 54, "e"),
        ]
        self.tv_bat = SortableTreeview(fb, b_cols, height=20, on_double_click=self.on_open_player)
        self.tv_bat.pack(fill="both", expand=True, padx=6, pady=6)

        # Tab 2: Pitching leaders
        fp = ttk.Frame(nb)
        nb.add(fp, text="  投手成績・指標  ")
        p_cols = [
            ("team", "球団", 56, "center"),
            ("name", "選手名", 132, "w"),
            ("g", "登板", 46, "e"),
            ("gs", "先発", 46, "e"),
            ("w", "勝", 38, "e"),
            ("l", "敗", 38, "e"),
            ("sv", "S", 38, "e"),
            ("hld", "H", 38, "e"),
            ("ip", "投球回", 62, "e"),
            ("era", "防御率", 60, "e"),
            ("whip", "WHIP", 56, "e"),
            ("so", "奪三振", 54, "e"),
            ("k9", "K/9", 52, "e"),
            ("bb9", "BB/9", 52, "e"),
            ("kbb", "K-BB%", 58, "e"),
            ("qs", "QS", 42, "e"),
            ("fip", "FIP", 54, "e"),
            ("war", "WAR", 54, "e"),
        ]
        self.tv_pit = SortableTreeview(fp, p_cols, height=20, on_double_click=self.on_open_player)
        self.tv_pit.pack(fill="both", expand=True, padx=6, pady=6)

        # Tab 3: Team comparison
        ft = ttk.Frame(nb)
        nb.add(ft, text="  12球団 指標比較  ")
        t_cols = [
            ("lg", "リーグ", 78, "center"),
            ("team", "球団", 160, "w"),
            ("rec", "勝-敗-分", 84, "center"),
            ("rs", "得点", 56, "e"),
            ("ra", "失点", 56, "e"),
            ("avg", "チーム打率", 74, "e"),
            ("hr", "チームHR", 72, "e"),
            ("ops", "チームOPS", 74, "e"),
            ("era", "チーム防御率", 82, "e"),
            ("payroll", "総年俸", 94, "e"),
            ("funds", "資金残高", 98, "e"),
            ("att", "観客動員", 90, "e"),
        ]
        self.tv_team = SortableTreeview(ft, t_cols, height=14)
        self.tv_team.pack(fill="both", expand=True, padx=6, pady=6)

        # Tab 4: Club & League History + Hall of Fame
        fh = ttk.Frame(nb)
        nb.add(fh, text="  球団史・歴代王者・殿堂入り  ")
        h_split = tk.Frame(fh, bg=BG_PANEL)
        h_split.pack(fill="both", expand=True, padx=6, pady=6)

        tk.Label(h_split, text="自球団 年度別ヒストリー", bg=BG_PANEL, fg=ACCENT_GOLD, font=(font_family, 10, "bold"), anchor="w").pack(fill="x")
        self.tv_hist = SortableTreeview(
            h_split,
            [
                ("year", "年度", 58, "center"),
                ("rank", "順位", 48, "center"),
                ("rec", "戦績", 88, "center"),
                ("ps", "ポストシーズン", 110, "center"),
                ("att", "動員", 86, "e"),
                ("profit", "収支", 104, "e"),
                ("funds", "期末資金", 104, "e"),
                ("mvp", "球団MVP", 160, "w"),
                ("draft", "ドラフト1位", 160, "w"),
            ],
            height=8,
        )
        self.tv_hist.pack(fill="x", pady=(2, 10))

        tk.Label(h_split, text="名球会・球界殿堂入りアーカイブ", bg=BG_PANEL, fg=ACCENT_BLUE, font=(font_family, 10, "bold"), anchor="w").pack(fill="x")
        self.tv_hof = SortableTreeview(
            h_split,
            [
                ("year", "選出年", 64, "center"),
                ("name", "選手名", 140, "w"),
                ("team", "球団", 72, "center"),
                ("pos", "位置", 80, "center"),
                ("sum", "通算成績", 260, "w"),
                ("war", "通算WAR", 80, "e"),
            ],
            height=7,
        )
        self.tv_hof.pack(fill="both", expand=True, pady=(2, 0))

    def refresh(self, state: LeagueState) -> None:
        self._state = state
        self._refresh_tables()

    def _refresh_tables(self) -> None:
        if not self._state:
            return
        state = self._state
        pt = state.player_team
        scope = self.scope_var.get()
        if scope == "自球団のみ":
            teams = [pt]
        elif scope == "セントラル":
            teams = state.league_teams("セントラル")
        elif scope == "パシフィック":
            teams = state.league_teams("パシフィック")
        else:
            teams = list(state.teams.values())

        max_g = max((t.games_played for t in teams), default=0)
        qual_pa = int(max_g * 2.4) if (self.qual_var.get() and max_g >= 10) else 1
        qual_ip_outs = int(max_g * 0.7 * 3) if (self.qual_var.get() and max_g >= 10) else 1

        # Batting
        bat_list = []
        for t in teams:
            for p in t.players:
                if p.current_bat.pa >= qual_pa:
                    bat_list.append((t, p))
        bat_list.sort(key=lambda pair: -pair[1].current_bat.ops)
        b_rows = []
        for t, p in bat_list[:140]:
            bs = p.current_bat
            tg = ("two_way",) if p.is_two_way else (("player_team",) if t.id == pt.id else ())
            b_rows.append((
                p.id,
                (
                    t.short_name,
                    p.name,
                    p.pos_label,
                    bs.g,
                    bs.pa,
                    f"{bs.avg:.3f}",
                    bs.hr,
                    bs.rbi,
                    bs.sb,
                    f"{bs.obp:.3f}",
                    f"{bs.slg:.3f}",
                    f"{bs.ops:.3f}",
                    f"{bs.bb_pct:.1f}%",
                    f"{bs.k_pct:.1f}%",
                    f"{bs.woba:.3f}",
                    bs.wrc_plus,
                    f"{bs.uzr:+.1f}",
                    f"{bs.war:+.1f}",
                ),
                tg,
            ))
        self.tv_bat.set_rows(b_rows)

        # Pitching
        pit_list = []
        for t in teams:
            for p in t.players:
                if p.current_pit.ip_outs >= qual_ip_outs:
                    pit_list.append((t, p))
        pit_list.sort(key=lambda pair: pair[1].current_pit.era)
        p_rows = []
        for t, p in pit_list[:140]:
            ps = p.current_pit
            tg = ("two_way",) if p.is_two_way else (("player_team",) if t.id == pt.id else ())
            p_rows.append((
                p.id,
                (
                    t.short_name,
                    p.name,
                    ps.g,
                    ps.gs,
                    ps.w,
                    ps.l,
                    ps.sv,
                    ps.hld,
                    ps.ip_str,
                    f"{ps.era:.2f}",
                    f"{ps.whip:.2f}",
                    ps.so,
                    f"{ps.k9:.2f}",
                    f"{ps.bb9:.2f}",
                    f"{ps.k_bb_pct:.1f}%",
                    ps.qs,
                    f"{ps.fip:.2f}",
                    f"{ps.war:+.1f}",
                ),
                tg,
            ))
        self.tv_pit.set_rows(p_rows)

        # Team comparison
        t_rows = []
        for t in sorted(state.teams.values(), key=lambda x: (x.league, -x.win_pct)):
            tot_ab = sum(p.current_bat.ab for p in t.players)
            tot_h = sum(p.current_bat.h for p in t.players)
            tot_hr = sum(p.current_bat.hr for p in t.players)
            tot_bb = sum(p.current_bat.bb for p in t.players)
            tot_tb = sum(p.current_bat.tb for p in t.players)
            tot_sf = sum(p.current_bat.sf for p in t.players)
            t_avg = tot_h / max(1, tot_ab)
            t_obp = (tot_h + tot_bb) / max(1, tot_ab + tot_bb + tot_sf)
            t_slg = tot_tb / max(1, tot_ab)
            tot_ip = sum(p.current_pit.ip_outs for p in t.players) / 3.0
            tot_er = sum(p.current_pit.er for p in t.players)
            t_era = tot_er * 9.0 / max(1.0, tot_ip)
            tg = ("player_team",) if t.id == pt.id else ()
            t_rows.append((
                t.id,
                (
                    t.league,
                    t.name,
                    f"{t.wins}-{t.losses}-{t.draws}",
                    t.runs_scored,
                    t.runs_allowed,
                    f"{t_avg:.3f}",
                    tot_hr,
                    f"{t_obp + t_slg:.3f}",
                    f"{t_era:.2f}",
                    format_money(t.total_payroll),
                    format_money(t.funds),
                    f"{t.home_attendance:,}",
                ),
                tg,
            ))
        self.tv_team.set_rows(t_rows)

        # History
        h_rows = []
        for h in reversed(pt.history):
            tg = ("gold",) if h.rank == 1 else ()
            h_rows.append((
                f"yh_{h.year}",
                (
                    h.year,
                    f"{h.rank}位",
                    f"{h.wins}-{h.losses}-{h.draws}",
                    h.postseason_result,
                    f"{h.attendance:,}",
                    f"{'+' if h.net_profit >= 0 else ''}{format_money(h.net_profit)}",
                    format_money(h.funds_end),
                    h.team_mvp,
                    h.draft_first_pick,
                ),
                tg,
            ))
        self.tv_hist.set_rows(h_rows)

        hof_rows = []
        for idx, entry in enumerate(reversed(state.hall_of_fame)):
            hof_rows.append((f"hof_{idx}", (entry.year_inducted, entry.player_name, entry.team_abbr, entry.pos, entry.summary, f"{entry.career_war:.1f}"), ("gold",)))
        self.tv_hof.set_rows(hof_rows)
