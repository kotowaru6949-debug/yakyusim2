from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from management import run_promotion, upgrade_facility
from models import FACILITY_DEFS, LeagueState, format_money
from sim_engine import PROMO_EVENTS, predict_attendance
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_PANEL,
    BORDER,
    ScrollableFrame,
    TEXT_DIM,
    TEXT_MAIN,
    TEXT_MUTED,
    draw_demand_curve,
)


class ManagementView(tk.Frame):
    """Ballpark pricing, demand curve, 6 facility upgrades, promotions, sponsor, P&L & owner goals."""

    def __init__(self, parent: tk.Widget, font_family: str, on_state_changed: Callable[[], None]) -> None:
        super().__init__(parent, bg=BG_PANEL)
        self.font_family = font_family
        self.on_state_changed = on_state_changed
        self._state: Optional[LeagueState] = None

        hdr = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        hdr.pack(fill="x", padx=12, pady=(10, 6))
        self.lbl_park = tk.Label(hdr, text="ボールパーク経営・財務", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 11, "bold"))
        self.lbl_park.pack(side="left")
        self.lbl_funds = tk.Label(hdr, text="", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 11, "bold"))
        self.lbl_funds.pack(side="right")

        scroll = ScrollableFrame(self, bg=BG_PANEL)
        scroll.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        body = scroll.inner
        body.grid_columnconfigure(0, weight=1, uniform="mgmt_col")
        body.grid_columnconfigure(1, weight=1, uniform="mgmt_col")

        # Top-left: Ticket pricing & demand curve
        t_box = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        t_box.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=(0, 8))
        tk.Label(t_box, text="🎫 チケット価格設定 ＆ 需要予測シミュレーション", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 10, "bold"), anchor="w").pack(fill="x")

        sl_row = tk.Frame(t_box, bg=BG_CARD)
        sl_row.pack(fill="x", pady=(8, 4))
        self.price_var = tk.IntVar(value=3500)
        self.scale_price = ttk.Scale(sl_row, from_=1800, to=6500, orient="horizontal", command=self._on_price_drag)
        self.scale_price.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.lbl_price = tk.Label(sl_row, text="3,500円", bg=BG_CARD, fg=TEXT_MAIN, font=(font_family, 11, "bold"), width=9)
        self.lbl_price.pack(side="left")
        ttk.Button(sl_row, text="価格を適用", style="Primary.TButton", command=self._apply_price).pack(side="right")

        self.lbl_pred = tk.Label(t_box, text="", bg=BG_CARD, fg=ACCENT_GREEN, font=(font_family, 9, "bold"), anchor="w", wraplength=460, justify="left")
        self.lbl_pred.pack(fill="x", pady=(2, 6))

        self._last_demand_size = (-1, -1)
        self._last_f_wrap = -1
        self._last_t_wrap = -1

        def _on_demand_cfg(e: tk.Event) -> None:
            sz = (e.width, e.height)
            if e.width <= 1 or (abs(sz[0] - self._last_demand_size[0]) < 8 and abs(sz[1] - self._last_demand_size[1]) < 8):
                return
            self._last_demand_size = sz
            self._update_price_preview(self.price_var.get())

        self.demand_canvas = tk.Canvas(t_box, width=480, height=200, bg=BG_CARD, highlightthickness=0)
        self.demand_canvas.pack(fill="both", expand=True)
        self.demand_canvas.bind("<Configure>", _on_demand_cfg)

        # Top-right: Finance P&L + Sponsor + Owner Goal
        f_box = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        f_box.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=(0, 8))
        tk.Label(f_box, text="💰 今季収支 (P&L) ・スポンサー・親会社目標", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 10, "bold"), anchor="w").pack(fill="x")

        self.pnl_text = tk.Label(f_box, text="", bg="#0e1729", fg=TEXT_MAIN, font=(font_family, 9), justify="left", anchor="nw", padx=10, pady=8, wraplength=440)
        self.pnl_text.pack(fill="x", pady=(6, 6))

        self.lbl_sponsor = tk.Label(f_box, text="", bg="#0e1729", fg=ACCENT_GOLD, font=(font_family, 9), justify="left", anchor="w", padx=10, pady=7, wraplength=440)
        self.lbl_sponsor.pack(fill="x", pady=(0, 6))

        self.lbl_goal = tk.Label(f_box, text="", bg="#0e1729", fg=ACCENT_GREEN, font=(font_family, 9), justify="left", anchor="w", padx=10, pady=7, wraplength=440)
        self.lbl_goal.pack(fill="x")

        def _sync_f_wrap(event: tk.Event) -> None:
            if event.width <= 1 or abs(event.width - self._last_f_wrap) < 16:
                return
            self._last_f_wrap = event.width
            wl = max(240, event.width - 48)
            self.pnl_text.configure(wraplength=wl)
            self.lbl_sponsor.configure(wraplength=wl)
            self.lbl_goal.configure(wraplength=wl)

        def _sync_t_wrap(event: tk.Event) -> None:
            if event.width <= 1 or abs(event.width - self._last_t_wrap) < 16:
                return
            self._last_t_wrap = event.width
            self.lbl_pred.configure(wraplength=max(240, event.width - 30))

        f_box.bind("<Configure>", _sync_f_wrap)
        t_box.bind("<Configure>", _sync_t_wrap)

        # Bottom-left: 6 Facilities Investment
        fac_box = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        fac_box.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=(4, 8))
        tk.Label(fac_box, text="🏗️ ボールパーク＆ホームタウン施設投資", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.fac_container = tk.Frame(fac_box, bg=BG_CARD)
        self.fac_container.pack(fill="both", expand=True)

        # Bottom-right: Promotions & Fan initiatives
        pr_box = tk.Frame(body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=10)
        pr_box.grid(row=1, column=1, sticky="nsew", padx=(6, 0), pady=(4, 8))
        tk.Label(pr_box, text="📣 ファン獲得・プロモーション施策（各年1回）", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.promo_container = tk.Frame(pr_box, bg=BG_CARD)
        self.promo_container.pack(fill="both", expand=True)

    def refresh(self, state: LeagueState) -> None:
        self._state = state
        pt = state.player_team
        self.lbl_park.configure(text=f"🏟️ {pt.ballpark.name} （収容 {pt.ballpark.capacity:,}人 / パークファクター {pt.ballpark.park_factor:.2f}）")
        self.lbl_funds.configure(text=f"資金残高: {format_money(pt.funds)}", fg=ACCENT_RED if pt.funds < 30000 else ACCENT_GOLD)

        self.price_var.set(pt.ballpark.ticket_price)
        self.scale_price.set(pt.ballpark.ticket_price)
        self._update_price_preview(pt.ballpark.ticket_price)

        # P&L
        ld = pt.ledger
        net = ld.net_profit
        lines = [
            f"【収入合計】 {format_money(ld.total_revenue)}",
            f"  チケット: {format_money(ld.ticket_rev)}  /  飲食・グッズ: {format_money(ld.merch_rev)}",
            f"  スポンサー: {format_money(ld.sponsor_rev)}  /  放映権: {format_money(ld.broadcast_rev)}  /  CS・他: {format_money(ld.postseason_rev + ld.owner_support + ld.other_rev)}",
            f"【支出合計】 {format_money(ld.total_expense)}",
            f"  選手年俸: {format_money(ld.payroll_exp)}  /  球場維持: {format_money(ld.stadium_maint_exp)}  /  スカウト・育成: {format_money(ld.staff_scout_exp)}",
            f"  設備投資: {format_money(ld.facility_invest_exp)}  /  補強・企画: {format_money(ld.signing_trade_exp + ld.promo_exp)}",
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
            f"【今季純損益】 {'+' if net >= 0 else ''}{format_money(net)}",
        ]
        self.pnl_text.configure(text="\n".join(lines))

        if pt.sponsor:
            sp = pt.sponsor
            st = "達成済" if sp.achieved else "挑戦中"
            self.lbl_sponsor.configure(text=f"スポンサー: {sp.name} [{sp.style}] ({st})\n基本 {format_money(sp.base_pay)} ＋ 条件達成ボーナス {format_money(sp.bonus_pay)}\n{sp.description}")

        if pt.owner_goal:
            g = pt.owner_goal
            self.lbl_goal.configure(text=f"親会社目標: {g.title} [{g.status}] | GM信頼度 {pt.gm_trust}/100\n{g.description}")

        # Rebuild facilities cards
        for w in self.fac_container.winfo_children():
            w.destroy()
        for key, fdef in FACILITY_DEFS.items():
            lv = pt.ballpark.levels.get(key, 1)
            val = fdef["values"][lv - 1]
            row = tk.Frame(self.fac_container, bg="#0e1729", highlightbackground=BORDER, highlightthickness=1, padx=8, pady=6)
            row.pack(fill="x", pady=3)
            if lv >= 5:
                ttk.Button(row, text="MAX", state="disabled", width=11).pack(side="right", padx=(6, 0))
            else:
                cost = fdef["costs"][lv]
                ttk.Button(row, text=f"増強 {format_money(cost)}", style="Success.TButton", command=lambda k=key: self._upgrade(k)).pack(side="right", padx=(6, 0))
            info = tk.Frame(row, bg="#0e1729")
            info.pack(side="left", fill="x", expand=True)
            tk.Label(info, text=f"{fdef['icon']} {fdef['name']} Lv.{lv}/5 ({val:,}{fdef['unit']})", bg="#0e1729", fg=TEXT_MAIN, font=(self.font_family, 9, "bold"), anchor="w", justify="left", wraplength=340).pack(fill="x")
            tk.Label(info, text=fdef["desc"], bg="#0e1729", fg=TEXT_DIM, font=(self.font_family, 8), anchor="w", justify="left", wraplength=340).pack(fill="x")

        # Rebuild promotions
        for w in self.promo_container.winfo_children():
            w.destroy()
        for key, pdef in PROMO_EVENTS.items():
            used = key in pt.ballpark.promotions_used
            row = tk.Frame(self.promo_container, bg="#0e1729", highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
            row.pack(fill="x", pady=4)
            btn = ttk.Button(
                row,
                text="実施済" if used else "実施する",
                style="Warn.TButton" if not used else "TButton",
                state="disabled" if used else "normal",
                command=lambda k=key: self._promo(k),
            )
            btn.pack(side="right", padx=(6, 0))
            info = tk.Frame(row, bg="#0e1729")
            info.pack(side="left", fill="x", expand=True)
            tk.Label(info, text=f"{pdef['name']} (費用 {format_money(pdef['cost'])})", bg="#0e1729", fg=TEXT_MAIN, font=(self.font_family, 9, "bold"), anchor="w", justify="left", wraplength=340).pack(fill="x")
            tk.Label(info, text=f"{pdef['desc']} / 期待ファン増 +{pdef['fan_gain']:,}人", bg="#0e1729", fg=TEXT_MUTED, font=(self.font_family, 8), anchor="w", justify="left", wraplength=340).pack(fill="x")

    def _on_price_drag(self, val_str: str) -> None:
        if not self._state:
            return
        price = int(round(float(val_str) / 100.0) * 100)
        self.price_var.set(price)
        self._update_price_preview(price)

    def _update_price_preview(self, price: int) -> None:
        if not self._state:
            return
        pt = self._state.player_team
        self.lbl_price.configure(text=f"{price:,}円")
        pred = predict_attendance(pt, price)
        self.lbl_pred.configure(
            text=f"予想1試合動員: {pred['attendance']:,}人 (稼働率 {pred['fill_pct']}%) | 予想売上: {format_money(pred['total_rev'])}"
        )
        pts = [(p, predict_attendance(pt, p)["total_rev"]) for p in range(1800, 6600, 200)]
        draw_demand_curve(self.demand_canvas, pts, price, font_family=self.font_family)

    def _apply_price(self) -> None:
        if not self._state:
            return
        self._state.player_team.ballpark.ticket_price = self.price_var.get()
        self.on_state_changed()

    def _upgrade(self, fac_key: str) -> None:
        if not self._state:
            return
        ok, msg = upgrade_facility(self._state.player_team, fac_key)
        if ok:
            messagebox.showinfo("設備投資完了", msg)
            self.on_state_changed()
        else:
            messagebox.showwarning("投資不可", msg)

    def _promo(self, promo_key: str) -> None:
        if not self._state:
            return
        ok, msg = run_promotion(self._state.player_team, promo_key)
        if ok:
            messagebox.showinfo("プロモーション実施", msg)
            self.on_state_changed()
        else:
            messagebox.showwarning("実施不可", msg)
