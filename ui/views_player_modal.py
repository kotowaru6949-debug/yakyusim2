from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Optional

from models import (
    Player,
    TRAINING_OPTIONS_BATTER,
    TRAINING_OPTIONS_PITCHER,
    format_money,
    rating_to_rank,
    velocity_to_rank,
)
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_PANEL,
    BG_ROOT,
    BORDER,
    RANK_COLORS,
    ScrollableFrame,
    SortableTreeview,
    TEXT_DIM,
    TEXT_MAIN,
    TEXT_MUTED,
    draw_radar_chart,
)


class PlayerDetailModal(tk.Toplevel):
    """Comprehensive player profile with radar chart, ratings S-G, traits, two-way progress & career saber history."""

    def __init__(self, parent: tk.Misc, player: Player, team_name: str, font_family: str, allow_edit: bool = True, on_updated=None) -> None:
        super().__init__(parent)
        self.player = player
        self.font_family = font_family
        self.on_updated = on_updated

        self.title(f"選手詳細 - {player.name} ({team_name})")
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{min(sw - 100, 1080)}x{min(sh - 100, 780)}")
        self.minsize(820, 560)
        self.configure(bg=BG_ROOT)
        self.transient(parent.winfo_toplevel())

        # Pack footer FIRST so Close button is never clipped
        foot = tk.Frame(self, bg=BG_ROOT)
        foot.pack(side="bottom", fill="x", padx=12, pady=(4, 10))
        ttk.Button(foot, text="閉じる", command=self.destroy).pack(side="right")

        # Header
        hdr = tk.Frame(self, bg="#0e1729", highlightbackground=BORDER, highlightthickness=1, padx=16, pady=12)
        hdr.pack(fill="x", padx=12, pady=(12, 6))

        left = tk.Frame(hdr, bg="#0e1729")
        left.pack(side="left", fill="x", expand=True)

        name_txt = f"{player.name}"
        if player.is_two_way:
            name_txt += "  [★二刀流]"
        if player.awakened:
            name_txt += "  [⚡覚醒済]"
        tk.Label(left, text=name_txt, bg="#0e1729", fg=ACCENT_GOLD if player.is_two_way else TEXT_MAIN, font=(font_family, 15, "bold")).pack(anchor="w")

        meta = (
            f"{team_name} | {player.pos_label} | {player.age}歳 | {player.throws}投{player.bats}打 | "
            f"成長: {player.growth_type} | {player.squad} | 調子: {player.condition_label} | 疲労: {player.fatigue}%"
        )
        tk.Label(left, text=meta, bg="#0e1729", fg=TEXT_MUTED, font=(font_family, 9)).pack(anchor="w", pady=(3, 0))

        fa_txt = "FA権取得済" if player.fa_acquired else f"FA権まで{max(0, 8 - player.fa_years)}年"
        contract = f"年俸 {format_money(player.salary)} ({player.contract_years}年契約) | {fa_txt} | 人気 {player.popularity} | {player.draft_info}"
        tk.Label(left, text=contract, bg="#0e1729", fg=ACCENT_BLUE, font=(font_family, 8)).pack(anchor="w", pady=(2, 0))

        ovr = player.overall_rating
        rk = rating_to_rank(ovr)
        ovr_box = tk.Frame(hdr, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=6)
        ovr_box.pack(side="right")
        tk.Label(ovr_box, text="総合", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 8)).pack()
        tk.Label(ovr_box, text=f"{rk} {ovr}", bg=BG_CARD, fg=RANK_COLORS.get(rk, TEXT_MAIN), font=(font_family, 16, "bold")).pack()
        tk.Label(ovr_box, text=f"WAR {player.total_war:+.1f}", bg=BG_CARD, fg=ACCENT_GREEN if player.total_war >= 0 else ACCENT_RED, font=(font_family, 8, "bold")).pack()

        # Body grid inside ScrollableFrame so two-way players never clip
        scroll = ScrollableFrame(self, bg=BG_ROOT)
        scroll.pack(fill="both", expand=True, padx=12, pady=4)
        body = scroll.inner

        top_row = tk.Frame(body, bg=BG_ROOT)
        top_row.pack(fill="x", pady=(0, 6))

        # Left: Ratings panel
        ratings_frame = tk.Frame(top_row, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        ratings_frame.pack(side="left", fill="both", expand=True, padx=(0, 6))

        if player.can_bat_regularly or player.is_two_way:
            self._render_batter_ratings(ratings_frame)
        if player.can_pitch_regularly or player.is_two_way:
            self._render_pitcher_ratings(ratings_frame)

        # Traits & awards
        traits_txt = " / ".join(player.traits) if player.traits else "なし"
        tk.Label(ratings_frame, text="特殊能力:", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 9, "bold")).pack(anchor="w", pady=(8, 1))
        tk.Label(ratings_frame, text=traits_txt, bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 9), wraplength=440, justify="left").pack(anchor="w")

        if player.awards:
            tk.Label(ratings_frame, text="主なタイトル: " + " / ".join(player.awards[-8:]), bg=BG_CARD, fg=ACCENT_GREEN, font=(font_family, 8), wraplength=440, justify="left").pack(anchor="w", pady=(4, 0))
        if player.milestones_reached:
            tk.Label(ratings_frame, text="達成記録: " + " / ".join(player.milestones_reached), bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 8)).pack(anchor="w", pady=(2, 0))

        # Right: Radar chart + training focus
        right_col = tk.Frame(top_row, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        right_col.pack(side="right", fill="y")

        canvas = tk.Canvas(right_col, width=280, height=235, bg=BG_CARD, highlightthickness=0)
        canvas.pack()
        if player.is_pitcher and not player.is_two_way:
            pr = player.pit_ratings
            draw_radar_chart(
                canvas,
                ["球速", "制球", "変化球", "スタミナ", "先発", "救援"],
                [
                    pr.velocity_rating,
                    pr.control,
                    pr.breaking_rating,
                    pr.stamina,
                    pr.role_aptitude.get("SP", 50),
                    pr.role_aptitude.get("RP", 50),
                ],
                font_family=font_family,
            )
        else:
            br = player.bat_ratings
            draw_radar_chart(
                canvas,
                ["ミート", "パワー", "選球眼", "走力", "守備", "肩力"],
                [br.contact, br.power, br.eye, br.speed, br.fielding, br.arm],
                color=ACCENT_GOLD if player.is_two_way else ACCENT_BLUE,
                font_family=font_family,
            )

        if allow_edit:
            tr_box = tk.Frame(right_col, bg=BG_CARD)
            tr_box.pack(fill="x", pady=(6, 0))
            tk.Label(tr_box, text="育成プログラム:", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 8)).pack(anchor="w")
            opts = [o[0] for o in (TRAINING_OPTIONS_PITCHER if player.is_pitcher else TRAINING_OPTIONS_BATTER)]
            self.focus_var = tk.StringVar(value=player.training_focus if player.training_focus in opts else opts[0])
            cb = ttk.Combobox(tr_box, textvariable=self.focus_var, values=opts, state="readonly", width=20)
            cb.pack(fill="x", pady=2)
            ttk.Button(tr_box, text="育成方針を適用", style="Primary.TButton", command=self._apply_focus).pack(fill="x", pady=(4, 0))
            if player.training_focus == "二刀流挑戦" and not player.is_two_way:
                tk.Label(tr_box, text=f"二刀流適性進捗: {player.two_way_progress}%", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 8, "bold")).pack(anchor="w", pady=(3, 0))

        # Bottom: Yearly & Career Stats Tabs
        nb = ttk.Notebook(body)
        nb.pack(fill="both", expand=True)

        if player.can_bat_regularly or player.current_bat.pa > 0 or player.career_bat_total.pa > 0:
            bf = ttk.Frame(nb)
            nb.add(bf, text="  打撃成績（年度別・通算）  ")
            b_cols = [
                ("year", "年度", 62, "center"),
                ("team", "球団", 58, "center"),
                ("age", "齢", 40, "center"),
                ("g", "試合", 48, "e"),
                ("pa", "打席", 52, "e"),
                ("avg", "打率", 60, "e"),
                ("hr", "本塁打", 56, "e"),
                ("rbi", "打点", 50, "e"),
                ("sb", "盗塁", 48, "e"),
                ("obp", "出塁", 60, "e"),
                ("slg", "長打", 60, "e"),
                ("ops", "OPS", 62, "e"),
                ("wrc", "wRC+", 56, "e"),
                ("uzr", "UZR", 52, "e"),
                ("war", "WAR", 54, "e"),
            ]
            bt = SortableTreeview(bf, b_cols, height=7)
            bt.pack(fill="both", expand=True, padx=4, pady=4)
            rows = []
            for rec in reversed(player.career_history):
                bs = rec.bat
                if bs.pa <= 0:
                    continue
                rows.append((
                    f"by_{rec.year}",
                    (rec.year, rec.team_abbr, rec.age, bs.g, bs.pa, f"{bs.avg:.3f}", bs.hr, bs.rbi, bs.sb, f"{bs.obp:.3f}", f"{bs.slg:.3f}", f"{bs.ops:.3f}", bs.wrc_plus, f"{bs.uzr:+.1f}", f"{bs.war:+.1f}"),
                    (),
                ))
            cs = player.current_bat
            if cs.pa > 0:
                rows.insert(
                    0,
                    (
                        "b_cur",
                        ("今季", "-", player.age, cs.g, cs.pa, f"{cs.avg:.3f}", cs.hr, cs.rbi, cs.sb, f"{cs.obp:.3f}", f"{cs.slg:.3f}", f"{cs.ops:.3f}", cs.wrc_plus, f"{cs.uzr:+.1f}", f"{cs.war:+.1f}"),
                        ("player_team",),
                    ),
                )
            ct = player.career_bat_total
            if ct.pa > 0:
                rows.append((
                    "b_tot",
                    ("通算", "-", "-", ct.g, ct.pa, f"{ct.avg:.3f}", ct.hr, ct.rbi, ct.sb, f"{ct.obp:.3f}", f"{ct.slg:.3f}", f"{ct.ops:.3f}", ct.wrc_plus, f"{ct.uzr:+.1f}", f"{ct.war:+.1f}"),
                    ("gold",),
                ))
            bt.set_rows(rows)

        if player.can_pitch_regularly or player.current_pit.ip_outs > 0 or player.career_pit_total.ip_outs > 0:
            pf = ttk.Frame(nb)
            nb.add(pf, text="  投手成績（年度別・通算）  ")
            p_cols = [
                ("year", "年度", 62, "center"),
                ("team", "球団", 58, "center"),
                ("age", "齢", 40, "center"),
                ("g", "登板", 48, "e"),
                ("gs", "先発", 46, "e"),
                ("wl", "勝-敗", 62, "center"),
                ("sv", "S", 40, "e"),
                ("hld", "H", 40, "e"),
                ("ip", "投球回", 62, "e"),
                ("era", "防御率", 62, "e"),
                ("whip", "WHIP", 58, "e"),
                ("so", "奪三振", 58, "e"),
                ("k9", "K/9", 54, "e"),
                ("fip", "FIP", 54, "e"),
                ("war", "WAR", 54, "e"),
            ]
            pt = SortableTreeview(pf, p_cols, height=7)
            pt.pack(fill="both", expand=True, padx=4, pady=4)
            rows = []
            for rec in reversed(player.career_history):
                ps = rec.pit
                if ps.ip_outs <= 0:
                    continue
                rows.append((
                    f"py_{rec.year}",
                    (rec.year, rec.team_abbr, rec.age, ps.g, ps.gs, f"{ps.w}-{ps.l}", ps.sv, ps.hld, ps.ip_str, f"{ps.era:.2f}", f"{ps.whip:.2f}", ps.so, f"{ps.k9:.2f}", f"{ps.fip:.2f}", f"{ps.war:+.1f}"),
                    (),
                ))
            cs = player.current_pit
            if cs.ip_outs > 0:
                rows.insert(
                    0,
                    (
                        "p_cur",
                        ("今季", "-", player.age, cs.g, cs.gs, f"{cs.w}-{cs.l}", cs.sv, cs.hld, cs.ip_str, f"{cs.era:.2f}", f"{cs.whip:.2f}", cs.so, f"{cs.k9:.2f}", f"{cs.fip:.2f}", f"{cs.war:+.1f}"),
                        ("player_team",),
                    ),
                )
            ct = player.career_pit_total
            if ct.ip_outs > 0:
                rows.append((
                    "p_tot",
                    ("通算", "-", "-", ct.g, ct.gs, f"{ct.w}-{ct.l}", ct.sv, ct.hld, ct.ip_str, f"{ct.era:.2f}", f"{ct.whip:.2f}", ct.so, f"{ct.k9:.2f}", f"{ct.fip:.2f}", f"{ct.war:+.1f}"),
                    ("gold",),
                ))
            pt.set_rows(rows)

    def _rating_row(self, parent: tk.Widget, items: list[tuple[str, int, Optional[str]]]) -> None:
        row = tk.Frame(parent, bg=BG_CARD)
        row.pack(fill="x", pady=2)
        for label, val, display_override in items:
            rk = rating_to_rank(val) if display_override is None else velocity_to_rank(val)
            cell = tk.Frame(row, bg=BG_CARD)
            cell.pack(side="left", padx=(0, 12))
            tk.Label(cell, text=label, bg=BG_CARD, fg=TEXT_MUTED, font=(self.font_family, 8), anchor="w").pack(side="left", padx=(0, 4))
            txt = f"{rk} {val}" if display_override is None else f"{rk} {display_override}"
            tk.Label(cell, text=txt, bg=BG_CARD, fg=RANK_COLORS.get(rk, TEXT_MAIN), font=(self.font_family, 9, "bold"), anchor="w").pack(side="left")

    def _render_batter_ratings(self, parent: tk.Widget) -> None:
        br = self.player.bat_ratings
        tk.Label(parent, text=f"野手能力 (潜在値: {rating_to_rank(br.potential)} {br.potential})", bg=BG_CARD, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold")).pack(anchor="w", pady=(0, 2))
        self._rating_row(parent, [("ミート", br.contact, None), ("パワー", br.power, None), ("選球眼", br.eye, None), ("走力", br.speed, None)])
        self._rating_row(parent, [("肩力", br.arm, None), ("守備力", br.fielding, None), ("捕球", br.catching, None), ("総合", br.overall, None)])
        apts = " / ".join(f"{k}:{v}" for k, v in br.pos_aptitude.items() if v >= 50 and k != "DH")
        tk.Label(parent, text=f"守備適性: {apts or '-'}", bg=BG_CARD, fg=TEXT_DIM, font=(self.font_family, 8)).pack(anchor="w", pady=(1, 4))

    def _render_pitcher_ratings(self, parent: tk.Widget) -> None:
        pr = self.player.pit_ratings
        tk.Label(parent, text=f"投手能力 (潜在値: {rating_to_rank(pr.potential)} {pr.potential})", bg=BG_CARD, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold")).pack(anchor="w", pady=(4, 2))
        self._rating_row(
            parent,
            [
                ("球速", pr.velocity, f"{pr.velocity}km"),
                ("制球", pr.control, None),
                ("変化球", pr.breaking_rating, None),
                ("スタミナ", pr.stamina, None),
            ],
        )
        p_txt = " / ".join(f"{k} Lv.{v}" for k, v in pr.pitches.items())
        tk.Label(parent, text=f"持ち球: {p_txt or '-'}", bg=BG_CARD, fg=TEXT_DIM, font=(self.font_family, 8)).pack(anchor="w", pady=(1, 2))

    def _apply_focus(self) -> None:
        self.player.training_focus = self.focus_var.get()
        if self.on_updated:
            self.on_updated()
        self.destroy()
