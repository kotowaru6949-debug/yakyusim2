from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from models import (
    FIELD_POSITIONS,
    LeagueState,
    Player,
    TRAINING_OPTIONS_BATTER,
    TRAINING_OPTIONS_PITCHER,
    format_money,
    rating_to_rank,
)
from sim_engine import auto_organize_team
from ui.theme import (
    ACCENT_BLUE,
    ACCENT_GOLD,
    ACCENT_GREEN,
    BG_CARD,
    BG_PANEL,
    BORDER,
    SortableTreeview,
    TEXT_MAIN,
    TEXT_MUTED,
)


class RosterView(tk.Frame):
    """1st/2nd squad management, batting lineup, pitching rotation/bullpen, training & two-way program."""

    def __init__(self, parent: tk.Widget, font_family: str, on_open_player: Callable[[str], None], on_state_changed: Callable[[], None]) -> None:
        super().__init__(parent, bg=BG_PANEL)
        self.font_family = font_family
        self.on_open_player = on_open_player
        self.on_state_changed = on_state_changed
        self._state: Optional[LeagueState] = None

        # Top control bar
        bar = tk.Frame(self, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=12, pady=8)
        bar.pack(fill="x", padx=12, pady=(10, 6))
        tk.Label(bar, text="編成・オーダー・育成・二刀流", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 11, "bold")).pack(side="left")

        self.delegated_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            bar,
            text="監督に常時委任",
            variable=self.delegated_var,
            style="Panel.TCheckbutton",
            command=self._toggle_delegated,
        ).pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="✨ 監督おまかせ編成", style="Primary.TButton", command=self._auto_org).pack(side="right", padx=4)

        self.lbl_counts = tk.Label(bar, text="", bg=BG_CARD, fg=TEXT_MUTED, font=(font_family, 9))
        self.lbl_counts.pack(side="right", padx=10)

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        # Tab 1: All Roster (1軍/2軍 & Training)
        f_all = ttk.Frame(nb)
        nb.add(f_all, text="  選手一覧・1軍/2軍・育成  ")

        ctrl_all = tk.Frame(f_all, bg=BG_PANEL, pady=6)
        ctrl_all.pack(fill="x", padx=6)
        row_flt = tk.Frame(ctrl_all, bg=BG_PANEL)
        row_flt.pack(side="left")
        self.filter_var = tk.StringVar(value="全員")
        for opt in ("全員", "1軍", "2軍", "投手", "野手", "二刀流"):
            ttk.Radiobutton(row_flt, text=opt, value=opt, variable=self.filter_var, command=self._refresh_roster_table).pack(side="left", padx=3)

        row_act = tk.Frame(ctrl_all, bg=BG_PANEL)
        row_act.pack(side="right")
        self.focus_cb = ttk.Combobox(
            row_act,
            values=sorted({o[0] for o in TRAINING_OPTIONS_BATTER + TRAINING_OPTIONS_PITCHER}),
            state="readonly",
            width=14,
        )
        self.focus_cb.set("二刀流挑戦")
        self.focus_cb.pack(side="left", padx=3)
        ttk.Button(row_act, text="育成設定", command=self._set_training).pack(side="left", padx=2)
        ttk.Button(row_act, text="1軍/2軍", style="Success.TButton", command=self._toggle_squad).pack(side="left", padx=3)
        ttk.Button(row_act, text="詳細", command=self._open_selected_roster).pack(side="left", padx=2)

        r_cols = [
            ("squad", "軍", 44, "center"),
            ("name", "選手名", 132, "w"),
            ("pos", "位置", 88, "center"),
            ("age", "齢", 38, "center"),
            ("tb", "投打", 46, "center"),
            ("ovr", "総合", 60, "center"),
            ("pot", "潜在", 56, "center"),
            ("key1", "ミート/球速", 80, "center"),
            ("key2", "パワー/制球", 80, "center"),
            ("key3", "走力/変化球", 80, "center"),
            ("cond", "調子/怪我", 82, "center"),
            ("fat", "疲労", 46, "e"),
            ("focus", "育成方針", 104, "center"),
            ("sal", "年俸", 88, "e"),
            ("war", "WAR", 52, "e"),
        ]
        self.tv_roster = SortableTreeview(f_all, r_cols, height=18, on_double_click=self.on_open_player)
        self.tv_roster.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        # Tab 2: Batting Lineup & Starting 9
        f_line = ttk.Frame(nb)
        nb.add(f_line, text="  打順・スタメン設定  ")
        l_split = tk.Frame(f_line, bg=BG_PANEL)
        l_split.pack(fill="both", expand=True, padx=6, pady=6)

        left_l = tk.Frame(l_split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
        left_l.pack(side="left", fill="both", expand=True, padx=(0, 6))
        tk.Label(left_l, text="現在のスタメン打順（セ・リーグ主催時は9番DHに先発投手が入ります）", bg=BG_CARD, fg=ACCENT_GOLD, font=(font_family, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.tv_lineup = SortableTreeview(
            left_l,
            [
                ("ord", "打順", 46, "center"),
                ("pos", "守備", 52, "center"),
                ("name", "選手名", 136, "w"),
                ("ovr", "総合", 54, "center"),
                ("avg", "打率", 58, "e"),
                ("hr", "HR", 44, "e"),
                ("ops", "OPS", 58, "e"),
                ("cond", "状態", 72, "center"),
            ],
            height=10,
            on_double_click=lambda iid: self.on_open_player(iid.split(":", 1)[1]) if ":" in iid else None,
            stretch_columns=True,
        )
        self.tv_lineup.pack(fill="both", expand=True)

        move_bar = tk.Frame(left_l, bg=BG_CARD, pady=6)
        move_bar.pack(fill="x")
        ttk.Button(move_bar, text="▲ 打順UP", command=lambda: self._move_lineup(-1)).pack(side="left", padx=2)
        ttk.Button(move_bar, text="▼ 打順DOWN", command=lambda: self._move_lineup(1)).pack(side="left", padx=2)
        self.pos_swap_cb = ttk.Combobox(move_bar, values=FIELD_POSITIONS + ["DH"], state="readonly", width=6)
        self.pos_swap_cb.set("DH")
        self.pos_swap_cb.pack(side="right", padx=2)
        ttk.Button(move_bar, text="守備変更", command=self._change_lineup_pos).pack(side="right", padx=2)

        right_l = tk.Frame(l_split, bg=BG_CARD, highlightbackground=BORDER, highlightthickness=1, padx=8, pady=8)
        right_l.pack(side="right", fill="both", expand=True, padx=(6, 0))
        tk.Label(right_l, text="スタメン候補（左の打順を選択して『入替』）", bg=BG_CARD, fg=ACCENT_BLUE, font=(font_family, 9, "bold"), anchor="w").pack(fill="x", pady=(0, 4))
        self.tv_bench = SortableTreeview(
            right_l,
            [
                ("name", "選手名", 130, "w"),
                ("pos", "位置", 72, "center"),
                ("ovr", "打力", 50, "center"),
                ("avg", "打率", 56, "e"),
                ("ops", "OPS", 56, "e"),
                ("cond", "状態", 72, "center"),
            ],
            height=10,
            on_double_click=self.on_open_player,
            stretch_columns=True,
        )
        self.tv_bench.pack(fill="both", expand=True)
        ttk.Button(right_l, text="⇄ 選択打順と入れ替える", style="Primary.TButton", command=self._swap_into_lineup).pack(fill="x", pady=(6, 0))

        # Tab 3: Pitching Staff
        f_pit = ttk.Frame(nb)
        nb.add(f_pit, text="  投手ローテ・継投役割  ")
        p_cols = [
            ("role", "役割", 90, "center"),
            ("name", "投手名", 140, "w"),
            ("age", "齢", 38, "center"),
            ("vel", "球速", 66, "center"),
            ("ctl", "制球", 52, "center"),
            ("brk", "変化球", 58, "center"),
            ("sta", "スタミナ", 62, "center"),
            ("g", "登板", 46, "e"),
            ("ip", "投球回", 62, "e"),
            ("era", "防御率", 62, "e"),
            ("whip", "WHIP", 58, "e"),
            ("fip", "FIP", 58, "e"),
            ("cond", "状態", 80, "center"),
            ("fat", "疲労", 48, "e"),
        ]
        p_bar = tk.Frame(f_pit, bg=BG_PANEL, pady=6)
        p_bar.pack(fill="x", padx=6)
        tk.Label(p_bar, text="ダブルクリックで投手詳細 / 選択して役割を変更:", bg=BG_PANEL, fg=TEXT_MUTED).pack(side="left")
        for label, role_key in [("先発ローテ", "SP"), ("抑え", "closer"), ("セットアッパー", "setup"), ("中継ぎ", "middle"), ("ロング", "long")]:
            ttk.Button(p_bar, text=label, command=lambda rk=role_key: self._assign_pitcher_role(rk)).pack(side="right", padx=3)

        self.tv_pitchers = SortableTreeview(f_pit, p_cols, height=18, on_double_click=self.on_open_player)
        self.tv_pitchers.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def refresh(self, state: LeagueState) -> None:
        self._state = state
        pt = state.player_team
        self.delegated_var.set(pt.manager_delegated)
        first = len(pt.first_squad_players())
        tot = len(pt.players)
        inj = sum(1 for p in pt.players if p.injury_days > 0)
        self.lbl_counts.configure(text=f"1軍: {first}名 / 支配下: {tot}/70名 | 怪我離脱: {inj}名")
        self._refresh_roster_table()
        self._refresh_lineup_table()
        self._refresh_pitchers_table()

    def _refresh_roster_table(self) -> None:
        if not self._state:
            return
        pt = self._state.player_team
        flt = self.filter_var.get()
        players = list(pt.players)
        if flt == "1軍":
            players = [p for p in players if p.squad == "1軍"]
        elif flt == "2軍":
            players = [p for p in players if p.squad != "1軍"]
        elif flt == "投手":
            players = [p for p in players if p.is_pitcher]
        elif flt == "野手":
            players = [p for p in players if not p.is_pitcher]
        elif flt == "二刀流":
            players = [p for p in players if p.is_two_way or p.training_focus == "二刀流挑戦"]

        players.sort(key=lambda p: (0 if p.squad == "1軍" else 1, -p.overall_rating))
        rows = []
        for p in players:
            ovr = p.overall_rating
            pot = p.pit_ratings.potential if p.is_pitcher else p.bat_ratings.potential
            if p.is_pitcher:
                k1 = f"{p.pit_ratings.velocity}km"
                k2 = f"{rating_to_rank(p.pit_ratings.control)} {p.pit_ratings.control}"
                k3 = f"{rating_to_rank(p.pit_ratings.breaking_rating)} {p.pit_ratings.breaking_rating}"
            else:
                k1 = f"{rating_to_rank(p.bat_ratings.contact)} {p.bat_ratings.contact}"
                k2 = f"{rating_to_rank(p.bat_ratings.power)} {p.bat_ratings.power}"
                k3 = f"{rating_to_rank(p.bat_ratings.speed)} {p.bat_ratings.speed}"
            focus_txt = f"二刀流({p.two_way_progress}%)" if (p.training_focus == "二刀流挑戦" and not p.is_two_way) else p.training_focus
            tag = ("injured",) if p.injury_days > 0 else (("two_way",) if p.is_two_way else ())
            rows.append((
                p.id,
                (
                    p.squad,
                    p.name,
                    p.pos_label,
                    p.age,
                    f"{p.throws}{p.bats}",
                    f"{rating_to_rank(ovr)} {ovr}",
                    f"{rating_to_rank(pot)} {pot}",
                    k1,
                    k2,
                    k3,
                    p.condition_label,
                    f"{p.fatigue}%",
                    focus_txt,
                    format_money(p.salary),
                    f"{p.total_war:+.1f}",
                ),
                tag,
            ))
        self.tv_roster.set_rows(rows)

    def _refresh_lineup_table(self) -> None:
        if not self._state:
            return
        pt = self._state.player_team
        l_rows = []
        used_ids = set()
        for slot in sorted(pt.lineup, key=lambda s: s.order):
            p = pt.get_player(slot.player_id)
            if not p:
                continue
            used_ids.add(p.id)
            bs = p.current_bat
            tg = ("injured",) if p.injury_days > 0 else (("two_way",) if p.is_two_way else ())
            l_rows.append((
                f"{slot.order}:{p.id}",
                (slot.order, slot.pos, p.name, p.bat_ratings.overall, f"{bs.avg:.3f}", bs.hr, f"{bs.ops:.3f}", p.condition_label),
                tg,
            ))
        self.tv_lineup.set_rows(l_rows)

        cands = [p for p in pt.players if p.can_bat_regularly and p.id not in used_ids]
        cands.sort(key=lambda p: (0 if p.squad == "1軍" else 1, -p.bat_ratings.overall))
        b_rows = []
        for p in cands:
            bs = p.current_bat
            tg = ("injured",) if p.injury_days > 0 else (("two_way",) if p.is_two_way else ())
            b_rows.append((p.id, (p.name, p.pos_label, p.bat_ratings.overall, f"{bs.avg:.3f}", f"{bs.ops:.3f}", p.condition_label), tg))
        self.tv_bench.set_rows(b_rows)

    def _refresh_pitchers_table(self) -> None:
        if not self._state:
            return
        pt = self._state.player_team
        role_map = {}
        for i, pid in enumerate(pt.rotation, start=1):
            role_map[pid] = f"先発 {i}番手"
        for pid in pt.bullpen.get("closer", []):
            role_map[pid] = "抑え (CL)"
        for pid in pt.bullpen.get("setup", []):
            role_map[pid] = "セットアッパー"
        for pid in pt.bullpen.get("middle", []):
            role_map[pid] = "中継ぎ"
        for pid in pt.bullpen.get("long", []):
            role_map[pid] = "ロング"

        pits = [p for p in pt.players if p.can_pitch_regularly]
        pits.sort(key=lambda p: (0 if p.id in role_map else 1, role_map.get(p.id, "9"), -p.pit_ratings.overall))
        rows = []
        for p in pits:
            ps = p.current_pit
            role = role_map.get(p.id, "2軍待機" if p.squad != "1軍" else "控え")
            tg = ("injured",) if p.injury_days > 0 else (("two_way",) if p.is_two_way else ())
            rows.append((
                p.id,
                (
                    role,
                    p.name,
                    p.age,
                    f"{p.pit_ratings.velocity}km",
                    p.pit_ratings.control,
                    p.pit_ratings.breaking_rating,
                    p.pit_ratings.stamina,
                    ps.g,
                    ps.ip_str,
                    f"{ps.era:.2f}" if ps.ip_outs > 0 else "-",
                    f"{ps.whip:.2f}" if ps.ip_outs > 0 else "-",
                    f"{ps.fip:.2f}" if ps.ip_outs > 0 else "-",
                    p.condition_label,
                    f"{p.fatigue}%",
                ),
                tg,
            ))
        self.tv_pitchers.set_rows(rows)

    def _toggle_delegated(self) -> None:
        if not self._state:
            return
        self._state.player_team.manager_delegated = self.delegated_var.get()
        if self.delegated_var.get():
            auto_organize_team(self._state.player_team)
            self.on_state_changed()

    def _auto_org(self) -> None:
        if not self._state:
            return
        auto_organize_team(self._state.player_team)
        self.on_state_changed()
        messagebox.showinfo("監督おまかせ編成", "最適な1軍28名・打順・先発ローテ6枚・継投陣を編成しました。")

    def _toggle_squad(self) -> None:
        if not self._state:
            return
        pid = self.tv_roster.selected_id()
        if not pid:
            return
        pt = self._state.player_team
        p = pt.get_player(pid)
        if not p:
            return
        if p.squad == "1軍":
            p.squad = "2軍"
        else:
            if p.injury_days > 0:
                messagebox.showwarning("昇格不可", f"{p.name}は怪我離脱中（あと{p.injury_days}日）です。")
                return
            if len(pt.first_squad_players()) >= 28:
                messagebox.showwarning("1軍枠上限", "1軍登録は28名までです。先に別選手を2軍へ降格させてください。")
                return
            p.squad = "1軍"
        self.on_state_changed()

    def _set_training(self) -> None:
        if not self._state:
            return
        pid = self.tv_roster.selected_id()
        if not pid:
            return
        p = self._state.player_team.get_player(pid)
        if not p:
            return
        focus = self.focus_cb.get()
        valid_opts = {o[0] for o in (TRAINING_OPTIONS_PITCHER if p.is_pitcher else TRAINING_OPTIONS_BATTER)}
        if focus not in valid_opts:
            messagebox.showinfo("メニュー対象外", f"{p.name}（{p.pos_label}）には『{focus}』を設定できません。")
            return
        p.training_focus = focus
        self.on_state_changed()

    def _open_selected_roster(self) -> None:
        pid = self.tv_roster.selected_id()
        if pid:
            self.on_open_player(pid)

    def _move_lineup(self, delta: int) -> None:
        if not self._state:
            return
        sel = self.tv_lineup.selected_id()
        if not sel or ":" not in sel:
            return
        order = int(sel.split(":", 1)[0])
        pt = self._state.player_team
        slots = sorted(pt.lineup, key=lambda s: s.order)
        idx = next((i for i, s in enumerate(slots) if s.order == order), -1)
        new_idx = idx + delta
        if idx < 0 or new_idx < 0 or new_idx >= len(slots):
            return
        slots[idx].player_id, slots[new_idx].player_id = slots[new_idx].player_id, slots[idx].player_id
        slots[idx].pos, slots[new_idx].pos = slots[new_idx].pos, slots[idx].pos
        pt.lineup = slots
        pt.manager_delegated = False
        self.on_state_changed()

    def _change_lineup_pos(self) -> None:
        if not self._state:
            return
        sel = self.tv_lineup.selected_id()
        if not sel or ":" not in sel:
            return
        order = int(sel.split(":", 1)[0])
        pt = self._state.player_team
        slot = next((s for s in pt.lineup if s.order == order), None)
        if slot:
            slot.pos = self.pos_swap_cb.get()
            pt.manager_delegated = False
            self.on_state_changed()

    def _swap_into_lineup(self) -> None:
        if not self._state:
            return
        sel_l = self.tv_lineup.selected_id()
        sel_b = self.tv_bench.selected_id()
        if not sel_l or not sel_b:
            messagebox.showinfo("入替", "左の打順と右の候補選手を両方選択してください。")
            return
        order = int(sel_l.split(":", 1)[0])
        pt = self._state.player_team
        slot = next((s for s in pt.lineup if s.order == order), None)
        cand = pt.get_player(sel_b)
        if slot and cand:
            cand.squad = "1軍"
            slot.player_id = cand.id
            pt.manager_delegated = False
            self.on_state_changed()

    def _assign_pitcher_role(self, role_key: str) -> None:
        if not self._state:
            return
        pid = self.tv_pitchers.selected_id()
        if not pid:
            return
        pt = self._state.player_team
        p = pt.get_player(pid)
        if not p:
            return
        p.squad = "1軍"
        if pid in pt.rotation:
            pt.rotation.remove(pid)
        for rk in ("closer", "setup", "middle", "long"):
            if pid in pt.bullpen.get(rk, []):
                pt.bullpen[rk].remove(pid)
        if role_key == "SP":
            pt.rotation.append(pid)
        else:
            pt.bullpen.setdefault(role_key, []).append(pid)
        pt.manager_delegated = False
        self.on_state_changed()
