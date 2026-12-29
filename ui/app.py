from __future__ import annotations

import random
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Dict, List, Optional

from generator import CLUB_PRESETS, create_new_league
from models import GameEvent, LeagueState, format_money
from npb_data import (
    NPB_TEAM_PRESETS,
    create_npb_league,
    get_available_npb_years,
    has_local_npb_data,
)
from sim_engine import advance_one_card, advance_one_day, auto_organize_team
import storage
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    ACCENT_RED,
    BG_CARD,
    BG_PANEL,
    BG_ROOT,
    BORDER,
    ScrollableFrame,
    TEXT_DIM,
    TEXT_MAIN,
    TEXT_MUTED,
    enable_high_dpi,
    setup_theme,
)
from ui.views_dashboard import DashboardView
from ui.views_management import ManagementView
from ui.views_player_modal import PlayerDetailModal
from ui.views_roster import RosterView
from ui.views_stats import StatsView
from ui.views_transactions import TransactionsView


SPEED_MS = {
    "超高速 (80ms)": 80,
    "高速 (160ms)": 160,
    "標準 (380ms)": 380,
    "じっくり (750ms)": 750,
}


class NewGameDialog(tk.Toplevel):
    """Club selection dialog supporting both real NPB stats data and fictional clubs."""

    def __init__(self, parent: tk.Tk, font_family: str, startup: bool = False) -> None:
        super().__init__(parent)
        self.font_family = font_family
        self.selected_team_id: Optional[str] = None
        self.selected_mode: str = "npb" if has_local_npb_data() else "fictional"
        self.npb_years = get_available_npb_years()
        self.selected_year: int = self.npb_years[0] if self.npb_years else 2026
        self._last_wrap_w = -1

        self.title("新規球団GMキャリア開始 - 球団・データ選択")
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        w = min(sw - 80, 1180)
        h = min(sh - 100, 780)
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(860, 560)
        self.configure(bg=BG_ROOT)
        if not startup:
            self.transient(parent)
            self.grab_set()
        else:
            self.lift()
            self.focus_force()

        # Pack bottom footer FIRST so the confirm button is never clipped
        foot = tk.Frame(self, bg=BG_ROOT)
        foot.pack(side="bottom", fill="x", padx=16, pady=12)
        ttk.Button(foot, text="この球団でGMに就任する ▶", style="Success.TButton", command=self._confirm).pack(side="right")

        tk.Label(
            self,
            text="⚾ ボールパーク・チャンピオンズ GMエディション",
            bg=BG_ROOT,
            fg=ACCENT_GOLD,
            font=(font_family, 15, "bold"),
        ).pack(pady=(12, 4))

        # Mode & year selector bar
        mode_bar = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=14, pady=8)
        mode_bar.pack(fill="x", padx=16, pady=(2, 8))

        self.var_mode = tk.StringVar(value=self.selected_mode)
        tk.Label(mode_bar, text="データ:", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 9, "bold")).pack(side="left", padx=(0, 6))
        ttk.Radiobutton(
            mode_bar,
            text="実在NPB選手データ (npb-stats-pawa)",
            value="npb",
            variable=self.var_mode,
            command=self._rebuild_team_list,
        ).pack(side="left", padx=6)
        ttk.Radiobutton(
            mode_bar,
            text="架空12球団（オリジナル）",
            value="fictional",
            variable=self.var_mode,
            command=self._rebuild_team_list,
        ).pack(side="left", padx=6)

        tk.Label(mode_bar, text="開始年度:", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 9, "bold")).pack(side="left", padx=(20, 6))
        self.var_year = tk.StringVar(value=str(self.selected_year))
        year_vals = [str(y) for y in self.npb_years] if self.npb_years else ["2026"]
        self.cb_year = ttk.Combobox(mode_bar, textvariable=self.var_year, values=year_vals, state="readonly", width=8)
        self.cb_year.pack(side="left", padx=4)

        self.var_tid = tk.StringVar(value="NPB_T" if self.selected_mode == "npb" else "C6")

        self.scroll = ScrollableFrame(self, bg=BG_ROOT)
        self.scroll.pack(fill="both", expand=True, padx=14, pady=4)
        self._desc_labels: List[tk.Label] = []
        self._rb_widgets: List[tk.Radiobutton] = []
        self.scroll.canvas.bind("<Configure>", self._sync_wraps, add="+")

        self._rebuild_team_list()

    def _sync_wraps(self, event: tk.Event) -> None:
        if event.width <= 1 or abs(event.width - self._last_wrap_w) < 16:
            return
        self._last_wrap_w = event.width
        wl = max(240, int(event.width / 2) - 74)
        for lbl in self._desc_labels:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wl)
        for rb in self._rb_widgets:
            if rb.winfo_exists():
                rb.configure(wraplength=wl + 20)

    def _rebuild_team_list(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        self._desc_labels.clear()
        self._rb_widgets.clear()
        self._last_wrap_w = -1

        mode = self.var_mode.get()
        is_npb = (mode == "npb")
        self.cb_year.configure(state="readonly" if is_npb else "disabled")
        presets = NPB_TEAM_PRESETS if is_npb else CLUB_PRESETS
        valid_ids = {p["id"] for p in presets}
        if self.var_tid.get() not in valid_ids:
            self.var_tid.set("NPB_T" if is_npb else "C6")

        body = self.scroll.inner
        left_col = tk.LabelFrame(body, text=" セントラル・リーグ（DHなし） ", bg=BG_ROOT, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold"), padx=8, pady=6)
        left_col.pack(side="left", fill="both", expand=True, padx=(0, 6), anchor="n")
        right_col = tk.LabelFrame(body, text=" パシフィック・リーグ（DHあり） ", bg=BG_ROOT, fg=ACCENT_BLUE, font=(self.font_family, 9, "bold"), padx=8, pady=6)
        right_col.pack(side="right", fill="both", expand=True, padx=(6, 0), anchor="n")

        for preset in presets:
            parent_col = left_col if preset["league"] == "セントラル" else right_col
            card = tk.Frame(parent_col, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=6)
            card.pack(fill="x", pady=3)
            tier_col = ACCENT_GREEN if preset["tier"] == "弱小" else (ACCENT_GOLD if preset["tier"] == "名門" else ACCENT_BLUE)
            rb = tk.Radiobutton(
                card,
                text=f"{preset['name']} [{preset['tier']}] 資金 {format_money(preset['funds'])}",
                value=preset["id"],
                variable=self.var_tid,
                bg=BG_CARD,
                fg=tier_col,
                selectcolor="#0f172a",
                activebackground=BG_CARD,
                activeforeground="#ffffff",
                font=(self.font_family, 9, "bold"),
                anchor="w",
                wraplength=460,
                justify="left",
            )
            rb.pack(fill="x")
            self._rb_widgets.append(rb)
            dlbl = tk.Label(card, text=preset["description"], bg=BG_CARD, fg=TEXT_MUTED, font=(self.font_family, 8), wraplength=440, justify="left", anchor="w")
            dlbl.pack(fill="x", padx=(20, 0), pady=(2, 0))
            self._desc_labels.append(dlbl)
        self.scroll.canvas.yview_moveto(0.0)

    def _confirm(self) -> None:
        self.selected_mode = self.var_mode.get()
        try:
            self.selected_year = int(self.var_year.get())
        except ValueError:
            self.selected_year = 2026
        self.selected_team_id = self.var_tid.get()
        self.destroy()


class EventPauseDialog(tk.Toplevel):
    """Scrollable alert dialog triggered when auto-advance hits a major event."""

    def __init__(self, parent: tk.Tk, event: GameEvent, font_family: str, on_action) -> None:
        super().__init__(parent)
        self.title(event.title)
        self.geometry("640x420")
        self.minsize(480, 300)
        self.configure(bg=BG_ROOT)
        self.transient(parent)
        self.grab_set()

        # Pack bottom footer FIRST so buttons are never clipped
        foot = tk.Frame(self, bg=BG_ROOT)
        foot.pack(side="bottom", fill="x", padx=18, pady=(0, 14))
        if event.category == "injury":
            ttk.Button(foot, text="監督に代役を任せて閉じる", style="Success.TButton", command=lambda: (on_action("auto_org"), self.destroy())).pack(side="left", padx=3)
            ttk.Button(foot, text="編成画面を開く", style="Primary.TButton", command=lambda: (on_action("roster"), self.destroy())).pack(side="left", padx=3)
        elif event.category == "trade_offer":
            ttk.Button(foot, text="トレード画面で確認", style="Primary.TButton", command=lambda: (on_action("trade"), self.destroy())).pack(side="left", padx=3)
        elif event.category == "finance":
            ttk.Button(foot, text="球場経営画面を開く", style="Primary.TButton", command=lambda: (on_action("management"), self.destroy())).pack(side="left", padx=3)
        elif event.player_id and event.category in ("awakening", "two_way", "milestone"):
            ttk.Button(foot, text="選手詳細を見る", style="Primary.TButton", command=lambda: (on_action("player"), self.destroy())).pack(side="left", padx=3)

        ttk.Button(foot, text="確認して閉じる", command=self.destroy).pack(side="right")

        hdr_col = ACCENT_RED if event.severity == "critical" and event.category in ("injury", "finance") else ACCENT_GOLD
        tk.Label(self, text=event.title, bg=BG_ROOT, fg=hdr_col, font=(font_family, 12, "bold"), wraplength=590, justify="left").pack(anchor="w", padx=18, pady=(14, 3))
        tk.Label(self, text=f"{event.year}年 {event.date_str}", bg=BG_ROOT, fg=TEXT_DIM, font=(font_family, 8)).pack(anchor="w", padx=18)

        msg_box = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
        msg_box.pack(fill="both", expand=True, padx=18, pady=10)
        txt = tk.Text(msg_box, bg=BG_CARD, fg=TEXT_MAIN, font=(font_family, 9), relief="flat", wrap="word", padx=6, pady=4)
        vsb = ttk.Scrollbar(msg_box, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=vsb.set)
        txt.insert("1.0", event.message)
        txt.configure(state="disabled")
        txt.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")


class BallparkGMApp:
    """Main Desktop Application Window."""

    def __init__(self, root: tk.Tk, state: Optional[LeagueState] = None, skip_dialog: bool = False) -> None:
        self.root = root
        self.font_family = setup_theme(root)
        self.root.title("ボールパーク・チャンピオンズ GMエディション（試合観戦オミット版）")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{min(sw - 60, 1600)}x{min(sh - 90, 960)}")
        self.root.minsize(1100, 680)

        self.rng = random.Random()
        self.auto_running = False
        self._after_id: Optional[str] = None
        self.current_view_key = "dashboard"
        self.aborted = False

        if state is not None:
            self.state = state
        elif skip_dialog:
            self.state = create_new_league(player_team_id="C6", start_year=2027)
        else:
            # Hide empty root window until club selection finishes to prevent flashing
            self.root.withdraw()
            picked = self._startup_pick_state()
            if picked is None:
                self.aborted = True
                self.root.destroy()
                return
            self.state = picked

        self._build_layout()
        self.refresh_all()

        if not skip_dialog:
            self.root.deiconify()
            try:
                self.root.state("zoomed")
            except Exception:
                pass

        # Keyboard shortcuts: Space = toggle auto / step card
        self.root.bind("<space>", self._on_space_key)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _startup_pick_state(self) -> Optional[LeagueState]:
        dlg = NewGameDialog(self.root, self.font_family, startup=True)
        self.root.wait_window(dlg)
        if not dlg.selected_team_id:
            return None
        if dlg.selected_mode == "npb":
            return create_npb_league(player_team_id=dlg.selected_team_id, year=dlg.selected_year)
        return create_new_league(player_team_id=dlg.selected_team_id, start_year=2027)

    def _build_layout(self) -> None:
        # Two-row responsive top control header to prevent horizontal clipping
        hdr = tk.Frame(self.root, bg="#0e1729", highlightbackground=BORDER, highlightthickness=1, padx=12, pady=6)
        hdr.pack(fill="x")

        # Row 1: Team summary (left) + Save/Load/New (right)
        row1 = tk.Frame(hdr, bg="#0e1729")
        row1.pack(fill="x", pady=(0, 4))
        self.lbl_team_hdr = tk.Label(row1, text="", bg="#0e1729", fg=TEXT_MAIN, font=(self.font_family, 12, "bold"), anchor="w")
        self.lbl_team_hdr.pack(side="left", fill="x", expand=True)

        file_btns = tk.Frame(row1, bg="#0e1729")
        file_btns.pack(side="right")
        ttk.Button(file_btns, text="💾 セーブ", command=self._save_dialog).pack(side="left", padx=2)
        ttk.Button(file_btns, text="📂 ロード", command=self._load_dialog).pack(side="left", padx=2)
        ttk.Button(file_btns, text="新規", command=self._new_game).pack(side="left", padx=2)

        # Row 2: Date/card progress (left) + Sim controls & pause filters (right)
        row2 = tk.Frame(hdr, bg="#0e1729")
        row2.pack(fill="x")
        self.lbl_date_hdr = tk.Label(row2, text="", bg="#0e1729", fg=ACCENT_BLUE, font=(self.font_family, 9, "bold"), anchor="w")
        self.lbl_date_hdr.pack(side="left")

        ctrl_right = tk.Frame(row2, bg="#0e1729")
        ctrl_right.pack(side="right")

        self.btn_auto = ttk.Button(ctrl_right, text="▶ 自動進行", style="Success.TButton", command=self.toggle_auto)
        self.btn_auto.pack(side="left", padx=2)
        ttk.Button(ctrl_right, text="1カード進行", style="Primary.TButton", command=self.step_card).pack(side="left", padx=2)
        ttk.Button(ctrl_right, text="1日進行", command=self.step_day).pack(side="left", padx=2)

        self.speed_var = tk.StringVar(value="高速 (160ms)")
        ttk.Combobox(ctrl_right, textvariable=self.speed_var, values=list(SPEED_MS.keys()), state="readonly", width=14).pack(side="left", padx=(4, 10))

        tk.Label(ctrl_right, text="停止:", bg="#0e1729", fg=TEXT_DIM, font=(self.font_family, 8)).pack(side="left", padx=(0, 3))
        self.pause_vars: Dict[str, tk.BooleanVar] = {}
        for key, label in [
            ("card", "カード毎"),
            ("injury", "怪我"),
            ("awakening", "覚醒/二刀流/記録"),
            ("finance", "経営/トレード"),
        ]:
            v = tk.BooleanVar(value=self.state.pause_settings.get(key, True))
            self.pause_vars[key] = v
            ttk.Checkbutton(ctrl_right, text=label, variable=v, command=self._sync_pause_settings).pack(side="left", padx=3)

        # Body: Sidebar + Main stacked views
        body = tk.Frame(self.root, bg=BG_ROOT)
        body.pack(fill="both", expand=True)

        sidebar = tk.Frame(body, bg="#0f172a", width=255, highlightbackground=BORDER, highlightthickness=1)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        tk.Label(sidebar, text="GM メニュー", bg="#0f172a", fg=TEXT_DIM, font=(self.font_family, 8, "bold"), anchor="w").pack(fill="x", padx=14, pady=(12, 6))

        self.nav_buttons: Dict[str, ttk.Button] = {}
        nav_items = [
            ("dashboard", "🏠  ホーム・日程進行"),
            ("roster", "⚾  編成・オーダー・育成"),
            ("stats", "📊  成績・指標・球団史"),
            ("management", "🏢  球場経営・スポンサー"),
            ("transactions", "🤝  スカウト・移籍・オフ"),
        ]
        for key, label in nav_items:
            btn = ttk.Button(sidebar, text=label, style="Nav.TButton", command=lambda k=key: self.show_view(k))
            btn.pack(fill="x", padx=6, pady=2)
            self.nav_buttons[key] = btn

        # Sidebar bottom quick status
        self.lbl_side_status = tk.Label(sidebar, text="", bg="#0f172a", fg=TEXT_MUTED, font=(self.font_family, 8), justify="left", anchor="sw", padx=12, pady=12, wraplength=228)
        self.lbl_side_status.pack(side="bottom", fill="x", pady=(6, 14))

        # Main view container
        self.container = tk.Frame(body, bg=BG_PANEL)
        self.container.pack(side="right", fill="both", expand=True)

        self.views = {
            "dashboard": DashboardView(self.container, self.font_family, self.open_player_modal, self.show_view),
            "roster": RosterView(self.container, self.font_family, self.open_player_modal, self.refresh_all),
            "stats": StatsView(self.container, self.font_family, self.open_player_modal),
            "management": ManagementView(self.container, self.font_family, self.refresh_all),
            "transactions": TransactionsView(self.container, self.font_family, self.open_player_modal, self.refresh_all),
        }
        self.show_view("dashboard")

    def show_view(self, key: str) -> None:
        self.current_view_key = key
        for k, v in self.views.items():
            if k == key:
                v.pack(fill="both", expand=True)
                self.nav_buttons[k].configure(style="NavActive.TButton")
            else:
                v.pack_forget()
                self.nav_buttons[k].configure(style="Nav.TButton")
        self.refresh_all()

    def _sync_pause_settings(self) -> None:
        for k, v in self.pause_vars.items():
            self.state.pause_settings[k] = v.get()

    def refresh_all(self) -> None:
        pt = self.state.player_team
        rk = self.state.team_rank(pt.id)
        self.lbl_team_hdr.configure(text=f"{pt.name}  ({pt.league} {rk}位: {pt.wins}勝{pt.losses}敗{pt.draws}分)  資金 {format_money(pt.funds)}")
        if self.state.phase == "regular":
            phase_txt = f"{self.state.year}年 {self.state.current_date}  [第{min(48, self.state.current_card_idx + 1)}/48カード]"
        elif self.state.phase == "postseason":
            phase_txt = f"{self.state.year}年 {self.state.current_date}  [🏆 ポストシーズン進行中]"
        else:
            phase_txt = f"{self.state.year}年 {self.state.current_date}  [📋 オフシーズン: {self.state.offseason_step}]"
        self.lbl_date_hdr.configure(text=phase_txt)

        # Sidebar badge for offseason or pending trade offers
        pending_tr = sum(1 for tr in self.state.pending_trades if not tr.resolved)
        tr_label = "🤝  スカウト・移籍・オフ"
        if self.state.phase == "offseason":
            tr_label += " ★"
        elif pending_tr > 0:
            tr_label += f" ({pending_tr})"
        self.nav_buttons["transactions"].configure(text=tr_label)

        mode_txt = "監督委任: ON" if pt.manager_delegated else "監督委任: OFF (手動)"
        inj_cnt = sum(1 for p in pt.players if p.injury_days > 0)
        self.lbl_side_status.configure(
            text=f"状態: {'自動進行中…' if self.auto_running else '一時停止中'}\n{mode_txt}\n負傷者: {inj_cnt}名\n[Space] 自動進行/停止"
        )

        # Refresh active view
        cur = self.views.get(self.current_view_key)
        if cur:
            cur.refresh(self.state)

    def open_player_modal(self, player_id: str) -> None:
        # Search all teams, draft pool, free agents & foreign market
        for t in self.state.teams.values():
            p = t.get_player(player_id)
            if p:
                PlayerDetailModal(
                    self.root,
                    p,
                    t.name,
                    self.font_family,
                    allow_edit=(t.id == self.state.player_team_id),
                    on_updated=self.refresh_all,
                )
                return
        for pr in self.state.draft_pool:
            if pr.player.id == player_id:
                PlayerDetailModal(self.root, pr.player, f"ドラフト候補 ({pr.origin})", self.font_family, allow_edit=False)
                return
        for p in self.state.foreign_market + self.state.free_agents:
            if p.id == player_id:
                PlayerDetailModal(self.root, p, "移籍市場", self.font_family, allow_edit=False)
                return

    def _event_should_pause(self, ev: GameEvent) -> bool:
        ps = self.state.pause_settings
        if ev.category == "postseason":
            return True
        if ev.category == "card_result":
            return bool(ps.get("card", True))
        if ev.category == "injury" and ev.severity == "critical":
            return bool(ps.get("injury", True))
        if ev.category in ("awakening", "two_way", "milestone"):
            return bool(ps.get("awakening", True))
        if ev.category in ("finance", "trade_offer"):
            return bool(ps.get("finance", True))
        return False

    def _handle_events(self, events: List[GameEvent], from_auto: bool) -> bool:
        """Returns True if auto-advance should stop."""
        stop_auto = False
        important_popup: Optional[GameEvent] = None
        for ev in events:
            if self._event_should_pause(ev):
                stop_auto = True
                if ev.category != "card_result" and ev.severity in ("critical", "important"):
                    important_popup = ev
                    break

        if self.state.phase == "offseason":
            stop_auto = True

        self.refresh_all()

        if important_popup is not None and (from_auto or important_popup.category != "postseason" or self.state.phase == "offseason"):
            def _on_act(act: str) -> None:
                if act == "auto_org":
                    auto_organize_team(self.state.player_team)
                    self.refresh_all()
                elif act == "roster":
                    self.show_view("roster")
                elif act == "trade":
                    self.show_view("transactions")
                    self.views["transactions"].select_trade_tab()
                elif act == "management":
                    self.show_view("management")
                elif act == "player":
                    self.open_player_modal(important_popup.player_id)

            EventPauseDialog(self.root, important_popup, self.font_family, _on_act)

        if self.state.phase == "offseason" and from_auto:
            self.show_view("transactions")
            self.views["transactions"].select_offseason_tab()
        return stop_auto

    def step_day(self) -> None:
        self.stop_auto()
        if self.state.phase == "offseason":
            self.show_view("transactions")
            self.views["transactions"].select_offseason_tab()
            return
        evs = advance_one_day(self.state, self.rng)
        self._handle_events(evs, from_auto=False)

    def step_card(self) -> None:
        self.stop_auto()
        if self.state.phase == "offseason":
            self.show_view("transactions")
            self.views["transactions"].select_offseason_tab()
            return
        evs = advance_one_card(self.state, self.rng)
        self._handle_events(evs, from_auto=False)

    def toggle_auto(self) -> None:
        if self.auto_running:
            self.stop_auto()
        else:
            if self.state.phase == "offseason":
                self.show_view("transactions")
                self.views["transactions"].select_offseason_tab()
                return
            self.auto_running = True
            self.btn_auto.configure(text="⏸ 停止", style="Danger.TButton")
            self.refresh_all()
            self._auto_tick()

    def stop_auto(self) -> None:
        self.auto_running = False
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None
        self.btn_auto.configure(text="▶ 自動進行", style="Success.TButton")

    def _auto_tick(self) -> None:
        if not self.auto_running:
            return
        if self.state.phase == "offseason":
            self.stop_auto()
            self.show_view("transactions")
            self.views["transactions"].select_offseason_tab()
            return
        evs = advance_one_card(self.state, self.rng)
        should_stop = self._handle_events(evs, from_auto=True)
        if should_stop:
            self.stop_auto()
            self.refresh_all()
            return
        delay = SPEED_MS.get(self.speed_var.get(), 160)
        self._after_id = self.root.after(delay, self._auto_tick)

    def _on_space_key(self, _event: tk.Event) -> None:
        # Avoid triggering while typing in an input widget
        if isinstance(self.root.focus_get(), (tk.Entry, tk.Text, tk.Spinbox)):
            return
        self.toggle_auto()

    def _save_dialog(self) -> None:
        self.stop_auto()
        slot = simpledialog.askstring("セーブ", "セーブスロット名を入力してください:", initialvalue="slot1", parent=self.root)
        if not slot:
            return
        path = storage.save_game(self.state, slot)
        messagebox.showinfo("セーブ完了", f"保存しました:\n{path}")

    def _load_dialog(self) -> None:
        self.stop_auto()
        saves = storage.list_saves()
        if not saves:
            messagebox.showinfo("ロード", "セーブデータがありません。")
            return
        win = tk.Toplevel(self.root)
        win.title("セーブデータ読込")
        win.geometry("520x300")
        win.configure(bg=BG_ROOT)
        win.transient(self.root)
        win.grab_set()

        lb = tk.Listbox(win, bg=BG_CARD, fg=TEXT_MAIN, font=(self.font_family, 9), selectbackground="#1d4ed8")
        lb.pack(fill="both", expand=True, padx=14, pady=12)
        for s in saves:
            lb.insert("end", f"{s['slot']} | {s['team_name']} {s['year']}年 {s['date']} ({s['record']})")

        def _do_load() -> None:
            sel = lb.curselection()
            if not sel:
                return
            slot = saves[sel[0]]["slot"]
            self.state = storage.load_game(slot)
            for k, v in self.pause_vars.items():
                v.set(self.state.pause_settings.get(k, True))
            win.destroy()
            self.refresh_all()
            messagebox.showinfo("ロード完了", f"スロット『{slot}』を読み込みました。")

        ttk.Button(win, text="読み込む", style="Primary.TButton", command=_do_load).pack(pady=(0, 12))

    def _new_game(self) -> None:
        self.stop_auto()
        dlg = NewGameDialog(self.root, self.font_family)
        self.root.wait_window(dlg)
        if dlg.selected_team_id:
            if dlg.selected_mode == "npb":
                self.state = create_npb_league(player_team_id=dlg.selected_team_id, year=dlg.selected_year)
            else:
                self.state = create_new_league(player_team_id=dlg.selected_team_id, start_year=2027)
            self.show_view("dashboard")

    def _on_close(self) -> None:
        self.stop_auto()
        self.root.destroy()


def run_app() -> None:
    enable_high_dpi()
    root = tk.Tk()
    app = BallparkGMApp(root)
    if not getattr(app, "aborted", False):
        root.mainloop()
