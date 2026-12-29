from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable, Optional

from models import GameEvent, LeagueState, format_money
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_PANEL,
    BORDER,
    SortableTreeview,
    TEXT_DIM,
    TEXT_MAIN,
    TEXT_MUTED,
    make_kpi_card,
)


class DashboardView(tk.Frame):
    """Home hub optimized for no-watch GM simulation: latest card summary, standings & live event feed."""

    def __init__(self, parent: tk.Widget, font_family: str, on_open_player: Callable[[str], None], on_nav: Callable[[str], None]) -> None:
        super().__init__(parent, bg=BG_PANEL)
        self.font_family = font_family
        self.on_open_player = on_open_player
        self.on_nav = on_nav

        # KPI Strip
        kpi_row = tk.Frame(self, bg=BG_PANEL)
        kpi_row.pack(fill="x", padx=12, pady=(10, 8))
        self.kpi_rank = make_kpi_card(kpi_row, "順位・戦績", "-", "", ACCENT_BLUE, font_family)
        self.kpi_funds = make_kpi_card(kpi_row, "球団資金残高", "-", "", ACCENT_GOLD, font_family)
        self.kpi_profit = make_kpi_card(kpi_row, "今季収支 (P&L)", "-", "", ACCENT_GREEN, font_family)
        self.kpi_att = make_kpi_card(kpi_row, "主催観客動員", "-", "", TEXT_MAIN, font_family)
        self.kpi_fan = make_kpi_card(kpi_row, "ファン人口 / 信頼", "-", "", ACCENT_BLUE, font_family)
        for card in (self.kpi_rank, self.kpi_funds, self.kpi_profit, self.kpi_att, self.kpi_fan):
            card["frame"].pack(side="left", fill="x", expand=True, padx=4)

        # Main 2-column area
        grid = tk.Frame(self, bg=BG_PANEL)
        grid.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        grid.grid_columnconfigure(0, weight=1, uniform="dash_col")
        grid.grid_columnconfigure(1, weight=1, uniform="dash_col")
        grid.grid_rowconfigure(0, weight=5)
        grid.grid_rowconfigure(1, weight=5)

        # Top-left: Latest Card Result / Postseason Bracket / Next Card Preview
        self.card_box = tk.Frame(grid, bg=BG_CARD, highlightbackground=ACCENT_BLUE, highlightthickness=1, padx=10, pady=8)
        self.card_box.grid(row=0, column=0, sticky="nsew", padx=(4, 6), pady=(0, 6))
        self.lbl_card_title = tk.Label(self.card_box, text="最新カード結果", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 10, "bold"), anchor="w", justify="left", wraplength=520)
        self.lbl_card_title.pack(fill="x")
        self.lbl_card_sub = tk.Label(self.card_box, text="", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 8), anchor="w", justify="left", wraplength=520)
        self.lbl_card_sub.pack(fill="x", pady=(1, 4))

        self.card_games_tv = SortableTreeview(
            self.card_box,
            [
                ("date", "日付", 64, "center"),
                ("match", "スコア", 126, "center"),
                ("res", "勝敗", 42, "center"),
                ("pit", "責任投手", 160, "w"),
                ("hr", "本塁打", 140, "w"),
            ],
            height=4,
            stretch_columns=True,
        )
        self.card_games_tv.pack(fill="both", expand=True)

        self.lbl_next_card = tk.Label(self.card_box, text="", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 9, "bold"), anchor="w", justify="left", wraplength=520)
        self.lbl_next_card.pack(fill="x", pady=(6, 0))

        self._last_card_wrap = -1

        def _sync_card_wrap(e: tk.Event) -> None:
            if e.width <= 1 or abs(e.width - self._last_card_wrap) < 16:
                return
            self._last_card_wrap = e.width
            wl = max(240, e.width - 28)
            self.lbl_card_title.configure(wraplength=wl)
            self.lbl_card_sub.configure(wraplength=wl)
            self.lbl_next_card.configure(wraplength=wl)

        self.card_box.bind("<Configure>", _sync_card_wrap)

        # Top-right: Standings (both leagues)
        st_box = tk.Frame(grid, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        st_box.grid(row=0, column=1, sticky="nsew", padx=(6, 4), pady=(0, 6))
        tk.Label(st_box, text="セ・パ順位表", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        st_nb = ttk.Notebook(st_box)
        st_nb.pack(fill="both", expand=True)
        st_cols = [
            ("rk", "位", 34, "center"),
            ("team", "球団", 140, "w"),
            ("w", "勝", 40, "e"),
            ("l", "敗", 40, "e"),
            ("d", "分", 34, "e"),
            ("pct", "勝率", 56, "e"),
            ("gb", "差", 46, "e"),
            ("diff", "得失", 52, "e"),
            ("strk", "連勝敗", 60, "center"),
        ]
        cf = ttk.Frame(st_nb)
        pf = ttk.Frame(st_nb)
        self.st_nb = st_nb
        st_nb.add(cf, text="セントラル")
        st_nb.add(pf, text="パシフィック")
        self.tv_central = SortableTreeview(cf, st_cols, height=6, stretch_columns=True)
        self.tv_central.pack(fill="both", expand=True)
        self.tv_pacific = SortableTreeview(pf, st_cols, height=6, stretch_columns=True)
        self.tv_pacific.pack(fill="both", expand=True)

        # Bottom-left: Recent Card Log
        log_box = tk.Frame(grid, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        log_box.grid(row=1, column=0, sticky="nsew", padx=(4, 6), pady=(6, 0))
        tk.Label(log_box, text="カード別 戦績＆興行ログ", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.tv_cards = SortableTreeview(
            log_box,
            [
                ("no", "節", 44, "center"),
                ("date", "日程", 104, "center"),
                ("opp", "対戦相手", 110, "w"),
                ("loc", "場", 42, "center"),
                ("rec", "結果", 70, "center"),
                ("att", "動員", 74, "e"),
                ("rev", "興行収入", 90, "e"),
            ],
            height=9,
            stretch_columns=True,
        )
        self.tv_cards.pack(fill="both", expand=True)

        # Bottom-right: Events & Owner Goal Panel
        ev_box = tk.Frame(grid, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        ev_box.grid(row=1, column=1, sticky="nsew", padx=(6, 4), pady=(6, 0))

        ev_hdr = tk.Frame(ev_box, bg=BG_CARD)
        ev_hdr.pack(fill="x", pady=(0, 4))
        tk.Label(ev_hdr, text="球団イベント・速報ログ", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 10, "bold")).pack(side="left")
        ttk.Button(ev_hdr, text="編成へ", command=lambda: self.on_nav("roster")).pack(side="right", padx=2)
        ttk.Button(ev_hdr, text="経営へ", command=lambda: self.on_nav("management")).pack(side="right", padx=2)

        self._last_ev_wrap = -1
        self.lbl_goal = tk.Label(ev_box, text="", bg="#0e1729", fg=ACCENT_GOLD, font=(font_family, 8, "bold"), anchor="w", padx=8, pady=5, justify="left", wraplength=500)
        self.lbl_goal.pack(fill="x", pady=(0, 6))

        def _sync_ev_wrap(e: tk.Event) -> None:
            if e.width <= 1 or abs(e.width - self._last_ev_wrap) < 16:
                return
            self._last_ev_wrap = e.width
            self.lbl_goal.configure(wraplength=max(240, e.width - 36))

        ev_box.bind("<Configure>", _sync_ev_wrap)

        self.ev_text = tk.Text(
            ev_box,
            bg="#0e1729",
            fg=TEXT_MAIN,
            relief="flat",
            wrap="word",
            font=(font_family, 9),
            padx=8,
            pady=6,
            state="disabled",
            height=10,
        )
        self.ev_text.tag_configure("critical", foreground="#fda4af", font=(font_family, 9, "bold"))
        self.ev_text.tag_configure("important", foreground="#fde047", font=(font_family, 9, "bold"))
        self.ev_text.tag_configure("info", foreground="#94a3b8", font=(font_family, 8))
        self.ev_text.tag_configure("date", foreground=ACCENT_BLUE, font=(font_family, 8, "bold"))

        vsb = ttk.Scrollbar(ev_box, orient="vertical", command=self.ev_text.yview)
        self.ev_text.configure(yscrollcommand=vsb.set)
        self.ev_text.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

    def refresh(self, state: LeagueState) -> None:
        pt = state.player_team
        rk = state.team_rank(pt.id)
        self.kpi_rank["value"].configure(text=f"{rk}位 {pt.wins}勝{pt.losses}敗", fg=ACCENT_GOLD if rk == 1 else (ACCENT_GREEN if rk <= 3 else TEXT_MAIN))
        self.kpi_rank["sub"].configure(text=f"勝率 {pt.win_pct:.3f} | 差 {state.games_behind(state.league_teams(pt.league)[0], pt)} | {pt.streak_str}")

        self.kpi_funds["value"].configure(text=format_money(pt.funds), fg=ACCENT_RED if pt.funds < 30000 else ACCENT_GOLD)
        self.kpi_funds["sub"].configure(text=f"総年俸 {format_money(pt.total_payroll)}")

        net = pt.ledger.net_profit
        self.kpi_profit["value"].configure(text=f"{'+' if net >= 0 else ''}{format_money(net)}", fg=ACCENT_GREEN if net >= 0 else ACCENT_RED)
        self.kpi_profit["sub"].configure(text=f"収入 {format_money(pt.ledger.total_revenue)} / 支出 {format_money(pt.ledger.total_expense)}")

        avg_att = int(pt.home_attendance / pt.home_games_played) if pt.home_games_played > 0 else 0
        self.kpi_att["value"].configure(text=f"{pt.home_attendance:,}人")
        self.kpi_att["sub"].configure(text=f"1試合平均 {avg_att:,}人 / 収容 {pt.ballpark.capacity:,}人")

        self.kpi_fan["value"].configure(text=f"{pt.fan_base // 10000:,}万人")
        self.kpi_fan["sub"].configure(text=f"GM信頼度 {pt.gm_trust} / 100")

        # Select own league tab once
        if pt.league == "パシフィック":
            self.st_nb.select(1)
        else:
            self.st_nb.select(0)

        # Fill standings
        for lg_name, tv in (("セントラル", self.tv_central), ("パシフィック", self.tv_pacific)):
            teams = state.league_teams(lg_name)
            leader = teams[0]
            rows = []
            for idx, t in enumerate(teams, start=1):
                tag = ("player_team",) if t.id == pt.id else ()
                rows.append((
                    t.id,
                    (idx, f"{t.name}", t.wins, t.losses, t.draws, f"{t.win_pct:.3f}", state.games_behind(leader, t), f"{t.run_diff:+d}", t.streak_str),
                    tag,
                ))
            tv.set_rows(rows)

        # Latest card summary
        if state.phase == "postseason" and state.postseason_series:
            self.lbl_card_title.configure(text="🏆 ポストシーズン進行中（CS / 日本シリーズ）")
            self.lbl_card_sub.configure(text="1日/1カード進行ボタンでポストシーズンを進められます")
            rows = []
            for s in state.postseason_series:
                hi = state.teams[s.higher_team_id].short_name
                lo = state.teams[s.lower_team_id].short_name
                st_txt = f"勝者:{state.teams[s.winner_id].short_name}" if s.winner_id else "開催中"
                rows.append((s.stage_key, (s.title, f"{hi} {s.higher_wins}-{s.lower_wins} {lo}", st_txt, f"先勝{s.wins_needed}", f"全{s.max_games}戦"), ("gold" if s.winner_id else "player_team",)))
            self.card_games_tv.set_rows(rows)
            self.lbl_next_card.configure(text="ポストシーズン終了後、オフシーズン（表彰→引退→ドラフト→契約→FA）に移行します。")
        elif state.phase == "offseason":
            self.lbl_card_title.configure(text=f"📋 {state.year}年 オフシーズン ({state.offseason_step})")
            self.lbl_card_sub.configure(text="左メニューの『スカウト・移籍・オフ』からオフシーズン工程を進めてください。")
            self.card_games_tv.clear()
            self.lbl_next_card.configure(text="全工程を完了すると翌シーズン開幕へ進みます。")
        elif state.card_summaries_log:
            last = state.card_summaries_log[-1]
            tag = "交流戦 " if last["is_interleague"] else ""
            loc = "本拠地" if last["is_home"] else "敵地"
            draw_txt = f"{last['d']}分" if last["d"] else ""
            self.lbl_card_title.configure(
                text=f"{tag}第{last['card_index'] + 1}カード vs {last['opp_name']} ({loc}) 【{last['w']}勝{last['l']}敗{draw_txt}】"
            )
            att_txt = f"3連戦動員 {last['attendance']:,}人 / 収入 {format_money(last['revenue_man'])}" if last["is_home"] else "ビジター開催"
            self.lbl_card_sub.configure(text=f"{last['date_range']} | {att_txt}")
            rows = []
            for idx, g in enumerate(last["games"]):
                is_home = g["home_id"] == pt.id
                my_s = g["home_score"] if is_home else g["away_score"]
                op_s = g["away_score"] if is_home else g["home_score"]
                mark = "○" if my_s > op_s else ("●" if my_s < op_s else "△")
                tg = ("green",) if my_s > op_s else (("red",) if my_s < op_s else ())
                pit_txt = f"勝:{g['win_pitcher'] or '-'} / 敗:{g['loss_pitcher'] or '-'}"
                if g["save_pitcher"]:
                    pit_txt += f" / S:{g['save_pitcher']}"
                hr_txt = ", ".join(g["hr_hitters"][:2]) if g["hr_hitters"] else "-"
                rows.append((f"cg_{idx}", (g["date_str"], f"{pt.short_name} {my_s} - {op_s} {last['opp_short']}", mark, pit_txt, hr_txt), tg))
            self.card_games_tv.set_rows(rows)
        else:
            self.lbl_card_title.configure(text=f"{state.year}年 シーズン開幕前")
            self.lbl_card_sub.configure(text="上部の [1カード進行] または [▶ 自動進行] でシーズンを開始してください。")
            self.card_games_tv.clear()

        if state.phase == "regular" and state.current_card_idx < len(state.cards):
            nxt = state.cards[state.current_card_idx]
            pair = next((m for m in nxt.matchups if pt.id in m), None)
            if pair:
                is_h = pair[0] == pt.id
                opp = state.teams[pair[1] if is_h else pair[0]]
                tag = "【交流戦】" if nxt.is_interleague else ""
                loc = f"本拠地({pt.ballpark.name})" if is_h else f"敵地({opp.ballpark.name})"
                self.lbl_next_card.configure(text=f"次カード予告: {tag}第{nxt.card_index + 1}/48節 {nxt.dates[0]}〜 vs {opp.name} [{loc}]")

        # Card history log (newest first)
        c_rows = []
        for cs in reversed(state.card_summaries_log[-40:]):
            rec = f"{cs['w']}勝{cs['l']}敗" + (f"{cs['d']}分" if cs["d"] else "")
            tg = ("green",) if cs["w"] > cs["l"] else (("red",) if cs["w"] < cs["l"] else ())
            c_rows.append((
                f"cs_{cs['card_index']}",
                (
                    f"{cs['card_index'] + 1}",
                    cs["date_range"],
                    cs["opp_short"] + (" (交)" if cs["is_interleague"] else ""),
                    "H" if cs["is_home"] else "A",
                    rec,
                    f"{cs['attendance']:,}" if cs["is_home"] else "-",
                    format_money(cs["revenue_man"]) if cs["is_home"] else "-",
                ),
                tg,
            ))
        self.tv_cards.set_rows(c_rows)

        # Owner goal banner
        if pt.owner_goal:
            g = pt.owner_goal
            self.lbl_goal.configure(text=f"🎯 親会社目標: {g.title} — {g.description}  [{g.status}]")

        # Events log (newest first)
        self.ev_text.configure(state="normal")
        self.ev_text.delete("1.0", "end")
        shown = [e for e in reversed(state.events_log) if e.category != "card_result"][:40]
        if not shown:
            shown = list(reversed(state.events_log[-10:]))
        for ev in shown:
            self.ev_text.insert("end", f"[{ev.year} {ev.date_str}] ", "date")
            tag = "critical" if ev.severity == "critical" else ("important" if ev.severity == "important" else "info")
            self.ev_text.insert("end", f"{ev.title}\n", tag)
            first_line = ev.message.replace("\n", " / ")
            self.ev_text.insert("end", f"  {first_line}\n\n", "info")
        self.ev_text.configure(state="disabled")
