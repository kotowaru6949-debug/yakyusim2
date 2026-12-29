from __future__ import annotations

import random
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from management import (
    auto_finish_draft,
    available_sponsors_for_team,
    bid_on_fa,
    bulk_renew_contracts,
    draft_first_round_bid,
    draft_player_pick,
    evaluate_player_trade_value,
    execute_trade,
    run_retire_and_cut,
    sign_market_player,
    start_next_season,
)
from models import LeagueState, format_money, rating_to_rank
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_PANEL,
    BORDER,
    ScrollableFrame,
    SortableTreeview,
    TEXT_DIM,
    TEXT_MAIN,
    TEXT_MUTED,
)


class TransactionsView(tk.Frame):
    """Scouting, draft board, trades, foreign/FA market & 6-stage offseason wizard."""

    def __init__(self, parent: tk.Widget, font_family: str, on_open_player: Callable[[str], None], on_state_changed: Callable[[], None]) -> None:
        super().__init__(parent, bg=BG_PANEL)
        self.font_family = font_family
        self.on_open_player = on_open_player
        self.on_state_changed = on_state_changed
        self._state: Optional[LeagueState] = None

        hdr = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        hdr.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(hdr, text="スカウト・ドラフト・トレード・移籍・オフシーズン", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 11, "bold")).pack(side="left")
        self.lbl_phase = tk.Label(hdr, text="", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 9, "bold"))
        self.lbl_phase.pack(side="right")

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # Tab 1: Offseason wizard (shown prominently when in offseason)
        self.f_off = ttk.Frame(self.nb)
        self.nb.add(self.f_off, text="  オフシーズン進行  ")
        self._build_offseason_tab(self.f_off)

        # Tab 2: Scouting & Draft pool
        self.f_draft = ttk.Frame(self.nb)
        self.nb.add(self.f_draft, text="  スカウト・ドラフト候補  ")
        self._build_scout_tab(self.f_draft)

        # Tab 3: Trade & AI Offers
        self.f_trade = ttk.Frame(self.nb)
        self.nb.add(self.f_trade, text="  トレード交渉  ")
        self._build_trade_tab(self.f_trade)

        # Tab 4: Foreign & Free Agent market
        self.f_mkt = ttk.Frame(self.nb)
        self.nb.add(self.f_mkt, text="  外国人・自由契約獲得  ")
        self._build_market_tab(self.f_mkt)

    def _build_offseason_tab(self, parent: ttk.Frame) -> None:
        self.off_banner = tk.Label(parent, text="", bg="#0e1729", fg=ACCENT_GOLD, font=(self.font_family, 11, "bold"), anchor="w", padx=14, pady=10)
        self.off_banner.pack(fill="x", padx=8, pady=(8, 4))

        self.off_body = tk.Frame(parent, bg=BG_PANEL)
        self.off_body.pack(fill="both", expand=True, padx=8, pady=4)

        self.off_log = tk.Text(parent, bg="#0e1729", fg=TEXT_MAIN, height=7, relief="flat", font=(self.font_family, 9), padx=10, pady=8, state="disabled")
        self.off_log.pack(fill="x", padx=8, pady=(4, 8))

    def _build_scout_tab(self, parent: ttk.Frame) -> None:
        top = tk.Frame(parent, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=10, pady=8)
        top.pack(fill="x", padx=6, pady=6)
        tk.Label(top, text="スカウト重点方針:", bg=BG_CARD, fg=TEXT_MAIN).pack(side="left")
        self.scout_focus_var = tk.StringVar(value="バランス")
        cb = ttk.Combobox(top, textvariable=self.scout_focus_var, values=["バランス", "投手重視", "野手重視", "高校生発掘", "即戦力重視", "二刀流探索"], state="readonly", width=16)
        cb.pack(side="left", padx=6)
        ttk.Button(top, text="方針を更新", style="Primary.TButton", command=self._apply_scout_focus).pack(side="left", padx=4)
        self.lbl_scout_info = tk.Label(top, text="", bg=BG_CARD, fg=TEXT_MUTED, font=(self.font_family, 8))
        self.lbl_scout_info.pack(side="right")

        self.tv_draft_pool = SortableTreeview(
            parent,
            [
                ("name", "候補名", 136, "w"),
                ("origin", "所属", 64, "center"),
                ("pos", "位置", 78, "center"),
                ("age", "齢", 38, "center"),
                ("tb", "投打", 48, "center"),
                ("ovr", "評価", 56, "center"),
                ("pot", "潜在", 80, "center"),
                ("scout", "調査度", 64, "center"),
                ("status", "状況", 90, "center"),
                ("comment", "スカウト寸評", 310, "w"),
            ],
            height=18,
            on_double_click=self.on_open_player,
        )
        self.tv_draft_pool.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def _build_trade_tab(self, parent: ttk.Frame) -> None:
        # Pending AI proposals banner
        self.pending_box = tk.Frame(parent, bg="#0e1729", highlightbackground=ACCENT_GOLD, highlightthickness=1, padx=10, pady=6)
        self.pending_box.pack(fill="x", padx=6, pady=(6, 4))

        ctrl = tk.Frame(parent, bg=BG_PANEL, pady=4)
        ctrl.pack(fill="x", padx=6)
        tk.Label(ctrl, text="交渉相手球団:", bg=BG_PANEL, fg=TEXT_MAIN).pack(side="left")
        self.trade_team_var = tk.StringVar()
        self.trade_team_cb = ttk.Combobox(ctrl, textvariable=self.trade_team_var, state="readonly", width=26)
        self.trade_team_cb.pack(side="left", padx=6)
        self.trade_team_cb.bind("<<ComboboxSelected>>", lambda *_: self._refresh_trade_lists())

        tk.Label(ctrl, text="追加金銭(万円):", bg=BG_PANEL, fg=TEXT_MAIN).pack(side="left", padx=(14, 2))
        self.trade_cash_var = tk.IntVar(value=0)
        tk.Spinbox(ctrl, from_=0, to=200000, increment=5000, textvariable=self.trade_cash_var, width=10, bg=BG_CARD, fg=TEXT_MAIN).pack(side="left", padx=4)

        ttk.Button(ctrl, text="🤝 トレードを実行", style="Success.TButton", command=self._submit_trade).pack(side="right", padx=4)

        split = tk.Frame(parent, bg=BG_PANEL)
        split.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        left = tk.Frame(split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=6, pady=6)
        left.pack(side="left", fill="both", expand=True, padx=(0, 4))
        tk.Label(left, text="放出候補（自球団・複数選択可）", bg=BG_CARD, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold"), anchor="w").pack(fill="x")
        self.tv_tr_give = SortableTreeview(
            left,
            [("name", "選手名", 130, "w"), ("pos", "位置", 70, "center"), ("age", "齢", 38, "center"), ("ovr", "総合", 50, "center"), ("val", "評価pt", 60, "e"), ("sal", "年俸", 84, "e")],
            height=14,
            selectmode="extended",
            on_double_click=self.on_open_player,
            stretch_columns=True,
        )
        self.tv_tr_give.pack(fill="both", expand=True)

        right = tk.Frame(split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=6, pady=6)
        right.pack(side="right", fill="both", expand=True, padx=(4, 0))
        tk.Label(right, text="獲得希望（相手球団・複数選択可）", bg=BG_CARD, fg=ACCENT_GOLD, font=(self.font_family, 9, "bold"), anchor="w").pack(fill="x")
        self.tv_tr_recv = SortableTreeview(
            right,
            [("name", "選手名", 130, "w"), ("pos", "位置", 70, "center"), ("age", "齢", 38, "center"), ("ovr", "総合", 50, "center"), ("val", "評価pt", 60, "e"), ("sal", "年俸", 84, "e")],
            height=14,
            selectmode="extended",
            on_double_click=self.on_open_player,
            stretch_columns=True,
        )
        self.tv_tr_recv.pack(fill="both", expand=True)

    def _build_market_tab(self, parent: ttk.Frame) -> None:
        split = tk.Frame(parent, bg=BG_PANEL)
        split.pack(fill="both", expand=True, padx=6, pady=6)

        f1 = tk.Frame(split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
        f1.pack(side="left", fill="both", expand=True, padx=(0, 4))
        h1 = tk.Frame(f1, bg=BG_CARD)
        h1.pack(fill="x", pady=(0, 4))
        tk.Label(h1, text="🌍 海外スカウト 助っ人外国人候補", bg=BG_CARD, fg=ACCENT_GOLD, font=(self.font_family, 9, "bold")).pack(side="left")
        ttk.Button(h1, text="獲得契約", style="Success.TButton", command=lambda: self._sign("foreign")).pack(side="right")
        self.tv_foreign = SortableTreeview(
            f1,
            [("name", "選手名", 140, "w"), ("pos", "位置", 60, "center"), ("age", "齢", 38, "center"), ("ovr", "総合", 54, "center"), ("sal", "必要費用", 90, "e")],
            height=15,
            on_double_click=self.on_open_player,
            stretch_columns=True,
        )
        self.tv_foreign.pack(fill="both", expand=True)

        f2 = tk.Frame(split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
        f2.pack(side="right", fill="both", expand=True, padx=(4, 0))
        h2 = tk.Frame(f2, bg=BG_CARD)
        h2.pack(fill="x", pady=(0, 4))
        tk.Label(h2, text="📝 自由契約・トライアウト選手", bg=BG_CARD, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold")).pack(side="left")
        ttk.Button(h2, text="獲得契約", style="Primary.TButton", command=lambda: self._sign("fa")).pack(side="right")
        self.tv_fa_pool = SortableTreeview(
            f2,
            [("name", "選手名", 130, "w"), ("pos", "位置", 60, "center"), ("age", "齢", 38, "center"), ("ovr", "総合", 54, "center"), ("sal", "必要費用", 90, "e")],
            height=15,
            on_double_click=self.on_open_player,
            stretch_columns=True,
        )
        self.tv_fa_pool.pack(fill="both", expand=True)

    def select_offseason_tab(self) -> None:
        self.nb.select(0)

    def select_trade_tab(self) -> None:
        self.nb.select(2)

    def _append_off_log(self, lines: list[str]) -> None:
        if not lines:
            return
        self.off_log.configure(state="normal")
        for ln in lines:
            self.off_log.insert("end", ln + "\n")
        self.off_log.see("end")
        self.off_log.configure(state="disabled")

    def refresh(self, state: LeagueState) -> None:
        self._state = state
        pt = state.player_team
        if state.phase == "offseason":
            self.lbl_phase.configure(text=f"★オフシーズン中 ({state.offseason_step})", fg=ACCENT_GOLD)
        elif state.trade_deadline_passed:
            self.lbl_phase.configure(text="トレード・補強期限終了", fg=ACCENT_RED)
        else:
            self.lbl_phase.configure(text=f"トレード期限まで残り {max(0, 32 - state.current_card_idx)} カード", fg=ACCENT_GREEN)

        # Scout & draft pool
        self.scout_focus_var.set(pt.scout_focus)
        self.lbl_scout_info.configure(text=f"スカウト網 Lv.{pt.scout_level} | 候補 {len(state.draft_pool)}名")
        d_rows = []
        for pr in state.draft_pool:
            p = pr.player
            status = f"{state.teams[pr.drafted_by].short_name} {pr.draft_round}位" if pr.drafted_by else "指名待ち"
            tg = ("muted",) if pr.drafted_by else (("two_way",) if p.is_two_way else ())
            d_rows.append((
                p.id,
                (p.name, pr.origin, p.pos_label, p.age, f"{p.throws}{p.bats}", pr.displayed_overall_rank(), pr.displayed_potential_rank(), "★" * pr.scouted_level, status, pr.comment),
                tg,
            ))
        self.tv_draft_pool.set_rows(d_rows)

        # Trade opponent combo
        others = [t for tid, t in state.teams.items() if tid != pt.id]
        labels = [f"{t.id}: {t.name}" for t in others]
        self.trade_team_cb["values"] = labels
        if self.trade_team_var.get() not in labels and labels:
            self.trade_team_var.set(labels[0])
        self._refresh_pending_trades()
        self._refresh_trade_lists()

        # Markets
        f_rows = [(p.id, (p.name, p.pos_label, p.age, f"{rating_to_rank(p.overall_rating)} {p.overall_rating}", format_money(p.salary)), ()) for p in state.foreign_market]
        self.tv_foreign.set_rows(f_rows)
        fa_rows = [(p.id, (p.name, p.pos_label, p.age, f"{rating_to_rank(p.overall_rating)} {p.overall_rating}", format_money(p.salary)), ()) for p in state.free_agents]
        self.tv_fa_pool.set_rows(fa_rows)

        # Offseason wizard body
        self._refresh_offseason_body()

    def _refresh_pending_trades(self) -> None:
        for w in self.pending_box.winfo_children():
            w.destroy()
        if not self._state:
            return
        pending = [tr for tr in self._state.pending_trades if not tr.resolved]
        if not pending:
            tk.Label(self.pending_box, text="現在、他球団から届いているトレード打診はありません。", bg="#0e1729", fg=TEXT_DIM, font=(self.font_family, 8)).pack(anchor="w")
            return
        for tr in pending[:2]:
            row = tk.Frame(self.pending_box, bg="#0e1729")
            row.pack(fill="x", pady=2)
            tk.Label(row, text=tr.message.replace("\n", " / "), bg="#0e1729", fg=ACCENT_GOLD, font=(self.font_family, 8, "bold"), wraplength=780, justify="left").pack(side="left", fill="x", expand=True)
            ttk.Button(row, text="承諾する", style="Success.TButton", command=lambda t=tr: self._resolve_offer(t, True)).pack(side="right", padx=3)
            ttk.Button(row, text="断る", command=lambda t=tr: self._resolve_offer(t, False)).pack(side="right", padx=3)

    def _resolve_offer(self, prop, accept: bool) -> None:
        if not self._state:
            return
        prop.resolved = True
        if accept:
            ok, msg = execute_trade(self._state, prop.from_team_id, prop.to_team_id, prop.give_player_ids, prop.receive_player_ids, prop.cash_man, force_accept=True)
            messagebox.showinfo("トレード成立" if ok else "エラー", msg)
        self.on_state_changed()

    def _refresh_trade_lists(self) -> None:
        if not self._state:
            return
        pt = self._state.player_team
        g_rows = []
        for p in sorted(pt.players, key=lambda x: -x.overall_rating):
            g_rows.append((p.id, (p.name, p.pos_label, p.age, p.overall_rating, f"{evaluate_player_trade_value(p):.0f}", format_money(p.salary)), ("two_way",) if p.is_two_way else ()))
        self.tv_tr_give.set_rows(g_rows)

        sel = self.trade_team_var.get()
        tid = sel.split(":", 1)[0] if ":" in sel else ""
        if tid in self._state.teams:
            other = self._state.teams[tid]
            r_rows = []
            for p in sorted(other.players, key=lambda x: -x.overall_rating):
                r_rows.append((p.id, (p.name, p.pos_label, p.age, p.overall_rating, f"{evaluate_player_trade_value(p):.0f}", format_money(p.salary)), ("two_way",) if p.is_two_way else ()))
            self.tv_tr_recv.set_rows(r_rows)

    def _submit_trade(self) -> None:
        if not self._state:
            return
        sel = self.trade_team_var.get()
        tid = sel.split(":", 1)[0] if ":" in sel else ""
        give_ids = self.tv_tr_give.selected_ids()
        recv_ids = self.tv_tr_recv.selected_ids()
        try:
            cash = int(self.trade_cash_var.get())
        except Exception:
            cash = 0
        ok, msg = execute_trade(self._state, self._state.player_team_id, tid, give_ids, recv_ids, cash_man=cash)
        if ok:
            messagebox.showinfo("トレード成立", msg)
            self.on_state_changed()
        else:
            messagebox.showwarning("交渉不成立", msg)

    def _apply_scout_focus(self) -> None:
        if not self._state:
            return
        self._state.player_team.scout_focus = self.scout_focus_var.get()
        self.on_state_changed()

    def _sign(self, source: str) -> None:
        if not self._state:
            return
        pid = self.tv_foreign.selected_id() if source == "foreign" else self.tv_fa_pool.selected_id()
        if not pid:
            return
        ok, msg = sign_market_player(self._state, pid, source)
        if ok:
            messagebox.showinfo("契約成立", msg)
            self.on_state_changed()
        else:
            messagebox.showwarning("契約不可", msg)

    def _refresh_offseason_body(self) -> None:
        for w in self.off_body.winfo_children():
            w.destroy()
        if not self._state:
            return
        state = self._state
        if state.phase != "offseason":
            self.off_banner.configure(text="シーズン進行中です（日本シリーズ終了後、ここでオフシーズン6工程を進行できます）")
            tk.Label(self.off_body, text="オフシーズン工程:\n1. 年間表彰・球団史保存・決算\n2. 引退選手発表・戦力外通告\n3. ドラフト会議（1位入札抽選＋2〜5位ウェーバー指名）\n4. 契約更改（年俸見直し）\n5. FA争奪戦・補強市場\n6. スポンサー契約更新・翌年開幕", bg=BG_PANEL, fg=TEXT_MUTED, justify="left", font=(self.font_family, 10)).pack(anchor="w", padx=14, pady=18)
            return

        step = state.offseason_step
        step_titles = {
            "awards": "Step 1/6: 年間表彰・球団決算確認",
            "retire_cut": "Step 2/6: 引退選手・殿堂入り発表",
            "draft": "Step 3/6: ドラフト会議（1位入札抽選＋ウェーバー）",
            "contract": "Step 4/6: 契約更改・年俸査定",
            "stove": "Step 5/6: FA宣言選手争奪戦・ストーブリーグ",
            "preseason": "Step 6/6: 次年度スポンサー契約・開幕準備",
        }
        self.off_banner.configure(text=f"📋 {state.year}年オフ  {step_titles.get(step, step)}")

        if step == "awards":
            ttk.Button(self.off_body, text="次へ：引退選手・殿堂入り判定を実行 ▶", style="Primary.TButton", command=self._do_retire).pack(side="bottom", anchor="e", pady=(6, 0))
            last_hist = state.league_history[-1] if state.league_history else {}
            txt = f"日本一: {last_hist.get('japan_champion', '-')}\n沢村賞: {last_hist.get('sawamura', '-')}\n\n"
            for lg, d in last_hist.get("leagues", {}).items():
                txt += f"【{lg}】優勝: {d['champion']}\n"
                for k, v in d["awards"].items():
                    txt += f"  {k}: {v}\n"
                txt += "\n"
            aw_box = tk.Frame(self.off_body, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1)
            aw_box.pack(fill="both", expand=True)
            aw_txt = tk.Text(aw_box, bg=BG_CARD, fg=TEXT_MAIN, relief="flat", wrap="word", font=(self.font_family, 9), padx=12, pady=10)
            aw_vsb = ttk.Scrollbar(aw_box, orient="vertical", command=aw_txt.yview)
            aw_txt.configure(yscrollcommand=aw_vsb.set)
            aw_txt.insert("1.0", txt)
            aw_txt.configure(state="disabled")
            aw_txt.pack(side="left", fill="both", expand=True)
            aw_vsb.pack(side="right", fill="y")

        elif step == "draft":
            ds = state.draft_state
            rnd = ds.get("round", 1)
            msg = "1巡目：全12球団同時入札（競合時は抽選！）" if rnd == 1 else f"{rnd}巡目：自球団の指名選手を選択してください"
            top = tk.Frame(self.off_body, bg=BG_PANEL)
            top.pack(fill="x", pady=(0, 4))
            tk.Label(top, text=msg, bg=BG_PANEL, fg=ACCENT_GOLD, font=(self.font_family, 10, "bold")).pack(side="left")
            ttk.Button(top, text="残りはスカウトおまかせ指名", style="Warn.TButton", command=self._do_auto_draft).pack(side="right", padx=4)
            ttk.Button(top, text="選択選手を指名 / 入札する", style="Success.TButton", command=self._do_draft_pick).pack(side="right", padx=4)

            self.tv_off_draft = SortableTreeview(
                self.off_body,
                [("name", "候補名", 140, "w"), ("origin", "所属", 64, "center"), ("pos", "位置", 78, "center"), ("age", "齢", 38, "center"), ("ovr", "評価", 56, "center"), ("pot", "潜在", 80, "center"), ("comment", "寸評", 340, "w")],
                height=11,
                on_double_click=self.on_open_player,
            )
            self.tv_off_draft.pack(fill="both", expand=True)
            rows = []
            for pr in state.draft_pool:
                if pr.drafted_by is not None:
                    continue
                p = pr.player
                rows.append((p.id, (p.name, pr.origin, p.pos_label, p.age, pr.displayed_overall_rank(), pr.displayed_potential_rank(), pr.comment), ("two_way",) if p.is_two_way else ()))
            self.tv_off_draft.set_rows(rows)
            if ds.get("finished"):
                ttk.Button(self.off_body, text="ドラフト終了 → 契約更改へ ▶", style="Primary.TButton", command=self._go_contract).pack(anchor="e", pady=(6, 0))

        elif step == "contract":
            pt = state.player_team
            tk.Label(self.off_body, text=f"全選手の今季WAR・能力に基づき年俸を査定します。\n現在の総年俸: {format_money(pt.total_payroll)} / 資金残高: {format_money(pt.funds)}", bg=BG_CARD, fg=TEXT_MAIN, padx=14, pady=14, font=(self.font_family, 10)).pack(fill="x", pady=(0, 8))
            ttk.Button(self.off_body, text="一括契約更改を実行 → FA市場へ ▶", style="Success.TButton", command=self._do_contracts).pack(anchor="e")

        elif step == "stove":
            top = tk.Frame(self.off_body, bg=BG_PANEL)
            top.pack(fill="x", pady=(0, 4))
            tk.Label(top, text="FA宣言選手一覧（獲得したい選手を選択して入札）", bg=BG_PANEL, fg=ACCENT_GOLD, font=(self.font_family, 10, "bold")).pack(side="left")
            ttk.Button(top, text="次へ：スポンサー選択・開幕準備 ▶", style="Primary.TButton", command=self._go_preseason).pack(side="right", padx=4)
            ttk.Button(top, text="選択FAに入札（3年契約・予想+20%）", style="Success.TButton", command=self._do_bid_fa).pack(side="right", padx=4)

            self.tv_fa_dec = SortableTreeview(
                self.off_body,
                [("name", "FA選手名", 140, "w"), ("from", "前所属", 70, "center"), ("pos", "位置", 72, "center"), ("age", "齢", 38, "center"), ("ovr", "総合", 54, "center"), ("war", "今季WAR", 70, "e"), ("sal", "希望年俸", 98, "e"), ("status", "結果", 110, "center")],
                height=11,
            )
            self.tv_fa_dec.pack(fill="both", expand=True)
            rows = []
            for f in state.fa_declarations:
                st_txt = f"確定: {f['winner']}" if f["resolved"] else "交渉可能"
                rows.append((f["player_id"], (f["name"], state.teams[f["from_team_id"]].short_name, f["pos"], f["age"], f["ovr"], f"{f['war']:+.1f}", format_money(f["expected_salary"]), st_txt), ("muted",) if f["resolved"] else ()))
            self.tv_fa_dec.set_rows(rows)

        elif step == "preseason":
            pt = state.player_team
            ttk.Button(self.off_body, text=f"⚾ {state.year + 1}年シーズンを開幕する！", style="Success.TButton", command=self._do_next_season).pack(side="bottom", anchor="e", pady=(8, 0))
            tk.Label(self.off_body, text="次シーズンのメインスポンサーを選択して、新シーズンを開幕しましょう！", bg=BG_PANEL, fg=ACCENT_GOLD, font=(self.font_family, 10, "bold"), anchor="w").pack(fill="x", pady=(0, 6))
            sp_scroll = ScrollableFrame(self.off_body, bg=BG_PANEL)
            sp_scroll.pack(fill="both", expand=True)
            avail = available_sponsors_for_team(pt)
            self.sp_var = tk.StringVar(value=avail[0]["id"])
            sp_rbs = []
            for sp in avail:
                txt = f"{sp['name']} [{sp['style']}] — 基本 {format_money(sp['base_pay'])} ＋ 出来高 {format_money(sp['bonus_pay'])}\n{sp['description']}"
                rb = tk.Radiobutton(
                    sp_scroll.inner,
                    text=txt,
                    value=sp["id"],
                    variable=self.sp_var,
                    bg=BG_CARD,
                    fg=TEXT_MAIN,
                    selectcolor="#0f172a",
                    activebackground=BG_CARD,
                    activeforeground="#ffffff",
                    anchor="w",
                    justify="left",
                    padx=10,
                    pady=8,
                    wraplength=760,
                )
                rb.pack(fill="x", padx=4, pady=3)
                sp_rbs.append(rb)
            last_sp_w = [-1]

            def _sync_sp_wrap(e: tk.Event) -> None:
                if e.width <= 1 or abs(e.width - last_sp_w[0]) < 16:
                    return
                last_sp_w[0] = e.width
                wl = max(300, e.width - 54)
                for rb in sp_rbs:
                    if rb.winfo_exists():
                        rb.configure(wraplength=wl)

            sp_scroll.canvas.bind("<Configure>", _sync_sp_wrap, add="+")

    def _do_retire(self) -> None:
        if not self._state:
            return
        logs = run_retire_and_cut(self._state, random.Random())
        self._append_off_log(logs or ["今季の引退・退団報告はありません。ドラフト会議へ進みます。"])
        self.on_state_changed()

    def _do_draft_pick(self) -> None:
        if not self._state:
            return
        pid = self.tv_off_draft.selected_id()
        if not pid:
            messagebox.showinfo("指名選択", "候補選手を1名選択してください。")
            return
        if self._state.draft_state.get("round", 1) == 1:
            ok, logs = draft_first_round_bid(self._state, pid, random.Random())
            self._append_off_log(logs)
        else:
            ok, msg = draft_player_pick(self._state, pid)
            self._append_off_log([msg])
        if self._state.draft_state.get("finished"):
            self._state.offseason_step = "contract"
        self.on_state_changed()

    def _do_auto_draft(self) -> None:
        if not self._state:
            return
        logs = auto_finish_draft(self._state, random.Random())
        self._append_off_log(logs)
        self.on_state_changed()

    def _go_contract(self) -> None:
        if not self._state:
            return
        self._state.offseason_step = "contract"
        self.on_state_changed()

    def _do_contracts(self) -> None:
        if not self._state:
            return
        logs = bulk_renew_contracts(self._state)
        self._append_off_log(logs)
        self.on_state_changed()

    def _do_bid_fa(self) -> None:
        if not self._state:
            return
        pid = self.tv_fa_dec.selected_id()
        if not pid:
            return
        entry = next((x for x in self._state.fa_declarations if x["player_id"] == pid), None)
        if not entry:
            return
        offer = int(round(entry["expected_salary"] * 1.2 / 100.0) * 100)
        ok, msg = bid_on_fa(self._state, pid, offer, 3)
        self._append_off_log([msg])
        messagebox.showinfo("FA交渉結果", msg)
        self.on_state_changed()

    def _go_preseason(self) -> None:
        if not self._state:
            return
        self._state.offseason_step = "preseason"
        self.on_state_changed()

    def _do_next_season(self) -> None:
        if not self._state:
            return
        sp_id = self.sp_var.get() if hasattr(self, "sp_var") else None
        ev = start_next_season(self._state, selected_sponsor_id=sp_id)
        self._append_off_log([ev.title])
        messagebox.showinfo("新シーズン開幕！", ev.message)
        self.on_state_changed()
