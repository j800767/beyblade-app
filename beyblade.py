from functools import cmp_to_key
import os
import random
from typing import Dict, List, Optional, Set, Tuple

import pandas as pd
import streamlit as st

# ==========================================
# 1. 基礎設定與檔案路徑
# ==========================================
st.set_page_config(
    page_title="第五屆 三重盃 戰鬥陀螺大賽", page_icon="💥", layout="wide"
)

REG_FILE = "players_registration.csv"  # 選手報名名單 (上限 18 人)
SWISS_MATCH_FILE = "swiss_matches.csv"  # 瑞士輪賽程檔案
PLAYIN_FILE = "playin_matches.csv"  # 18 人外卡附加賽檔案
FINALS_FILE = "finals_matches.csv"  # 八強單淘汰決賽檔案
SE18_FILE = "se18_matches.csv"  # 加賽：18人單敗淘汰賽檔案

ADMIN_PASSWORD = "admin"  # 管理員密碼


# ==========================================
# 2. 資料存取與快取機制 (強制 dtype=str 防呆)
# ==========================================
@st.cache_data
def load_registrations() -> pd.DataFrame:
    if os.path.exists(REG_FILE):
        df = pd.read_csv(REG_FILE, dtype=str).fillna("")
        if "編號" not in df.columns:
            df["編號"] = 0
        else:
            df["編號"] = (
                pd.to_numeric(df["編號"], errors="coerce")
                .fillna(0)
                .astype(int)
            )
        if "選手名稱" not in df.columns:
            df["選手名稱"] = ""
        else:
            df["選手名稱"] = df["選手名稱"].astype(str)
        return df
    return pd.DataFrame(columns=["編號", "選手名稱"])


def save_registrations(df: pd.DataFrame) -> None:
    df.to_csv(REG_FILE, index=False, encoding="utf-8-sig")
    st.cache_data.clear()


@st.cache_data
def load_swiss_matches() -> Optional[pd.DataFrame]:
    if os.path.exists(SWISS_MATCH_FILE):
        df = pd.read_csv(SWISS_MATCH_FILE, dtype=str).fillna("")
        int_cols = [
            "輪次",
            "選手A_編號",
            "選手B_編號",
            "勝者_編號",
            "選手A_得分",
            "選手B_得分",
        ]
        for col in int_cols:
            if col in df.columns:
                df[col] = (
                    pd.to_numeric(df[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
            else:
                df[col] = 0
        if "組別標籤" in df.columns:
            df["組別標籤"] = df["組別標籤"].astype(str)
        else:
            df["組別標籤"] = ""
        return df
    return None


def save_swiss_matches(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(SWISS_MATCH_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(SWISS_MATCH_FILE):
        os.remove(SWISS_MATCH_FILE)
    st.cache_data.clear()


@st.cache_data
def load_playin() -> Optional[pd.DataFrame]:
    if os.path.exists(PLAYIN_FILE):
        df = pd.read_csv(PLAYIN_FILE, dtype=str).fillna("")
        for col in ["選手A", "選手B", "勝者"]:
            if col in df.columns:
                df[col] = (
                    pd.to_numeric(df[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
        if "場次" in df.columns:
            df["場次"] = df["場次"].astype(str)
        return df
    return None


def save_playin(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(PLAYIN_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(PLAYIN_FILE):
        os.remove(PLAYIN_FILE)
    st.cache_data.clear()


@st.cache_data
def load_finals() -> Optional[pd.DataFrame]:
    if os.path.exists(FINALS_FILE):
        df = pd.read_csv(FINALS_FILE, dtype=str).fillna("")
        for col in ["階段", "選手1", "選手2", "勝者", "敗者"]:
            if col in df.columns:
                df[col] = df[col].astype(str)
        return df
    return None


def save_finals(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(FINALS_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(FINALS_FILE):
        os.remove(FINALS_FILE)
    st.cache_data.clear()


@st.cache_data
def load_se18() -> Optional[pd.DataFrame]:
    if os.path.exists(SE18_FILE):
        df = pd.read_csv(SE18_FILE, dtype=str).fillna("")
        for col in ["選手A", "選手B", "勝者", "敗者"]:
            if col in df.columns:
                df[col] = (
                    pd.to_numeric(df[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
            else:
                df[col] = 0
        for col in ["match_id", "round_name", "p1_label", "p2_label"]:
            if col in df.columns:
                df[col] = df[col].astype(str)
            else:
                df[col] = ""
        return df
    return None


def save_se18(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(SE18_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(SE18_FILE):
        os.remove(SE18_FILE)
    st.cache_data.clear()


df_reg = load_registrations()
df_swiss = load_swiss_matches()
df_playin = load_playin()
df_finals = load_finals()
df_se18 = load_se18()

player_map = (
    dict(zip(df_reg["編號"], df_reg["選手名稱"])) if not df_reg.empty else {}
)


# ==========================================
# 3. 計算邏輯 (瑞士輪 + 抗快分 + 得失分 + 對戰勝負關係 + 輪空保底)
# ==========================================
def calculate_swiss_cutoff_standings() -> Tuple[
    Dict[int, int],  # wins
    Dict[int, int],  # losses
    Dict[int, int],  # buchholz
    Dict[int, int],  # point_diff
    Dict[int, int],  # scores_for
    Dict[int, int],  # scores_against
    List[int],  # qualified
    List[int],  # eliminated
    List[int],  # active
    Set[Tuple[int, int]],  # played_pairs
    Dict[int, int],  # bye_counts
    Dict[Tuple[int, int], int],  # h2h_winners
    Set[int],  # unresolved_ties
]:
    total_p = len(df_reg) if not df_reg.empty else 18
    player_ids = (
        [int(p) for p in df_reg["編號"] if p != 0]
        if not df_reg.empty and (df_reg["編號"] != 0).any()
        else list(range(1, total_p + 1))
    )

    wins = {p_id: 0 for p_id in player_ids}
    losses = {p_id: 0 for p_id in player_ids}
    opponents = {p_id: set() for p_id in player_ids}
    scores_for = {p_id: 0 for p_id in player_ids}
    scores_against = {p_id: 0 for p_id in player_ids}
    bye_counts = {p_id: 0 for p_id in player_ids}
    played_pairs = set()
    h2h_winners: Dict[Tuple[int, int], int] = {}

    if df_swiss is not None and not df_swiss.empty:
        for _, r in df_swiss.iterrows():
            w = int(r["勝者_編號"]) if r["勝者_編號"] not in ["", 0] else 0
            p1 = int(r["選手A_編號"]) if r["選手A_編號"] not in ["", 0] else 0
            p2 = int(r["選手B_編號"]) if r["選手B_編號"] not in ["", 0] else 0
            s1 = (
                int(r["選手A_得分"])
                if "選手A_得分" in r and r["選手A_得分"] != ""
                else 0
            )
            s2 = (
                int(r["選手B_得分"])
                if "選手B_得分" in r and r["選手B_得分"] != ""
                else 0
            )

            # 正常對戰
            if p1 != 0 and p2 != 0:
                pair = tuple(sorted([p1, p2]))
                played_pairs.add(pair)
                if p1 in opponents:
                    opponents[p1].add(p2)
                if p2 in opponents:
                    opponents[p2].add(p1)

                if p1 in scores_for:
                    scores_for[p1] += s1
                    scores_against[p1] += s2
                if p2 in scores_for:
                    scores_for[p2] += s2
                    scores_against[p2] += s1

                if w != 0:
                    h2h_winners[pair] = w
                    l = p2 if w == p1 else p1
                    if w in wins:
                        wins[w] += 1
                    if l in losses:
                        losses[l] += 1

            # 奇數存活時的輪空保底 (p2 == 0)
            elif p1 != 0 and p2 == 0:
                if p1 in bye_counts:
                    bye_counts[p1] += 1
                if p1 in scores_for:
                    scores_for[p1] += s1
                    scores_against[p1] += s2
                if w == p1 and p1 in wins:
                    wins[p1] += 1

    # 抗快分 (Buchholz): 所有對手總勝數加總 (若有輪空則補平均 2 分)
    buchholz = {}
    point_diff = {}
    for p_id in player_ids:
        buchholz[p_id] = (
            sum(wins.get(opp, 0) for opp in opponents[p_id])
            + bye_counts[p_id] * 2
        )
        point_diff[p_id] = scores_for[p_id] - scores_against[p_id]

    def stats_tuple(x: int) -> Tuple[int, int, int, int, int]:
        return (
            wins[x],
            -losses[x],
            buchholz[x],
            point_diff[x],
            scores_for[x],
        )

    def cmp_players_desc(a: int, b: int) -> int:
        ta, tb = stats_tuple(a), stats_tuple(b)
        if ta != tb:
            return -1 if ta > tb else 1
        # 前五項完全平手時，比較雙方對戰勝負關係 (Head-to-Head)
        pair = tuple(sorted([a, b]))
        if pair in h2h_winners:
            if h2h_winners[pair] == a:
                return -1
            elif h2h_winners[pair] == b:
                return 1
        return 0

    # 找出「五項積分完全相同且預賽未交手」的完全平手選手
    unresolved_ties: Set[int] = set()
    for i in range(len(player_ids)):
        for j in range(i + 1, len(player_ids)):
            pa, pb = player_ids[i], player_ids[j]
            if stats_tuple(pa) == stats_tuple(pb):
                pair = tuple(sorted([pa, pb]))
                if pair not in h2h_winners:
                    unresolved_ties.add(pa)
                    unresolved_ties.add(pb)

    qualified = []
    eliminated = []
    active = []

    for p_id in player_ids:
        if wins[p_id] >= 3:
            qualified.append(p_id)
        elif losses[p_id] >= 3:
            eliminated.append(p_id)
        else:
            active.append(p_id)

    qualified.sort(key=cmp_to_key(cmp_players_desc))
    active.sort(key=cmp_to_key(cmp_players_desc))
    eliminated.sort(key=cmp_to_key(cmp_players_desc))

    return (
        wins,
        losses,
        buchholz,
        point_diff,
        scores_for,
        scores_against,
        qualified,
        eliminated,
        active,
        played_pairs,
        bye_counts,
        h2h_winners,
        unresolved_ties,
    )


def generate_cutoff_next_round_pairs(current_round: int) -> List[Dict]:
    (
        wins,
        losses,
        buchholz,
        point_diff,
        scores_for,
        scores_against,
        qualified,
        eliminated,
        active,
        played_pairs,
        bye_counts,
        _,
        _,
    ) = calculate_swiss_cutoff_standings()

    match_data = []
    candidates = active.copy()
    bye_player = None

    if len(candidates) % 2 == 1:
        no_bye_candidates = [p for p in candidates if bye_counts[p] == 0]
        if no_bye_candidates:
            bye_player = no_bye_candidates[-1]
        else:
            bye_player = candidates[-1]
        candidates.remove(bye_player)

    def backtrack(
        rem_candidates: List[int],
    ) -> Optional[List[Tuple[int, int]]]:
        if not rem_candidates:
            return []

        p1 = rem_candidates[0]
        for idx in range(1, len(rem_candidates)):
            p2 = rem_candidates[idx]
            pair = tuple(sorted([p1, p2]))
            if pair not in played_pairs:
                remaining = rem_candidates[1:idx] + rem_candidates[idx + 1 :]
                res = backtrack(remaining)
                if res is not None:
                    return [(p1, p2)] + res

        return None

    new_pairs = backtrack(candidates)

    if new_pairs is None:
        new_pairs = []
        temp_candidates = candidates.copy()
        while len(temp_candidates) >= 2:
            p1 = temp_candidates.pop(0)
            match_found = False
            for i, p2 in enumerate(temp_candidates):
                pair = tuple(sorted([p1, p2]))
                if pair not in played_pairs:
                    new_pairs.append((p1, temp_candidates.pop(i)))
                    match_found = True
                    break
            if not match_found:
                new_pairs.append((p1, temp_candidates.pop(0)))

    for p1, p2 in new_pairs:
        p1_record = f"{wins[p1]}-{losses[p1]}"
        p2_record = f"{wins[p2]}-{losses[p2]}"
        group_label = (
            f"戰績 {p1_record} 區"
            if p1_record == p2_record
            else f"跨組區 ({p1_record} vs {p2_record})"
        )
        match_data.append({
            "輪次": current_round,
            "組別標籤": group_label,
            "選手A_編號": p1,
            "選手B_編號": p2,
            "勝者_編號": 0,
            "選手A_得分": 0,
            "選手B_得分": 0,
        })

    if bye_player is not None:
        p_rec = f"{wins[bye_player]}-{losses[bye_player]}"
        match_data.append({
            "輪次": current_round,
            "組別標籤": f"輪空晉級區 (原 {p_rec})",
            "選手A_編號": bye_player,
            "選手B_編號": 0,
            "勝者_編號": bye_player,
            "選手A_得分": 4,
            "選手B_得分": 2,
        })

    return match_data


# ==========================================
# 4. 18人單敗淘汰賽 (加賽) 賽程引擎
# ==========================================
def build_se18_bracket(seeded_ids: List[int]) -> pd.DataFrame:
    """建立 18 人單敗淘汰賽賽程表 (資格戰2場 + 16強8場 + 八強4場 + 四強2場 + 季軍賽1場 + 冠軍賽1場 = 18場)"""
    s = {i + 1: int(seeded_ids[i]) for i in range(18)}

    rows = [
        # --- 首輪資格戰 (2 場：第 15~18 順位搶進 16 強) ---
        {
            "match_id": "R1_1",
            "round_name": "首輪資格戰",
            "p1_label": "順位16",
            "p2_label": "順位17",
            "選手A": s[16],
            "選手B": s[17],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R1_2",
            "round_name": "首輪資格戰",
            "p1_label": "順位15",
            "p2_label": "順位18",
            "選手A": s[15],
            "選手B": s[18],
            "勝者": 0,
            "敗者": 0,
        },
        # --- 16強賽 (8 場) ---
        {
            "match_id": "R16_1",
            "round_name": "16強賽",
            "p1_label": "順位1 (首輪輪空)",
            "p2_label": "資格戰#1 勝者",
            "選手A": s[1],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_2",
            "round_name": "16強賽",
            "p1_label": "順位8 (首輪輪空)",
            "p2_label": "順位9 (首輪輪空)",
            "選手A": s[8],
            "選手B": s[9],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_3",
            "round_name": "16強賽",
            "p1_label": "順位4 (首輪輪空)",
            "p2_label": "順位13 (首輪輪空)",
            "選手A": s[4],
            "選手B": s[13],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_4",
            "round_name": "16強賽",
            "p1_label": "順位5 (首輪輪空)",
            "p2_label": "順位12 (首輪輪空)",
            "選手A": s[5],
            "選手B": s[12],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_5",
            "round_name": "16強賽",
            "p1_label": "順位2 (首輪輪空)",
            "p2_label": "資格戰#2 勝者",
            "選手A": s[2],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_6",
            "round_name": "16強賽",
            "p1_label": "順位7 (首輪輪空)",
            "p2_label": "順位10 (首輪輪空)",
            "選手A": s[7],
            "選手B": s[10],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_7",
            "round_name": "16強賽",
            "p1_label": "順位3 (首輪輪空)",
            "p2_label": "順位14 (首輪輪空)",
            "選手A": s[3],
            "選手B": s[14],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "R16_8",
            "round_name": "16強賽",
            "p1_label": "順位6 (首輪輪空)",
            "p2_label": "順位11 (首輪輪空)",
            "選手A": s[6],
            "選手B": s[11],
            "勝者": 0,
            "敗者": 0,
        },
        # --- 八強半準決賽 (4 場) ---
        {
            "match_id": "QF_1",
            "round_name": "八強半準決賽",
            "p1_label": "16強#1 勝者",
            "p2_label": "16強#2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "QF_2",
            "round_name": "八強半準決賽",
            "p1_label": "16強#3 勝者",
            "p2_label": "16強#4 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "QF_3",
            "round_name": "八強半準決賽",
            "p1_label": "16強#5 勝者",
            "p2_label": "16強#6 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "QF_4",
            "round_name": "八強半準決賽",
            "p1_label": "16強#7 勝者",
            "p2_label": "16強#8 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 四強準決賽 (2 場) ---
        {
            "match_id": "SF_1",
            "round_name": "四強準決賽",
            "p1_label": "八強#1 勝者",
            "p2_label": "八強#2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "SF_2",
            "round_name": "四強準決賽",
            "p1_label": "八強#3 勝者",
            "p2_label": "八強#4 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 季軍賽 & 冠軍賽 (2 場) ---
        {
            "match_id": "THIRD",
            "round_name": "季軍賽",
            "p1_label": "四強#1 敗者",
            "p2_label": "四強#2 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "FINAL",
            "round_name": "冠軍賽",
            "p1_label": "四強#1 勝者",
            "p2_label": "四強#2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
    ]
    return pd.DataFrame(rows)


def sync_se18_progression(df: pd.DataFrame) -> pd.DataFrame:
    """依單敗淘汰賽程自動推進勝者與季軍賽對戰，修改上游時清除失效下游"""
    idx_map = {str(df.at[i, "match_id"]): i for i in df.index}

    def wl(mid: str) -> Tuple[int, int]:
        i = idx_map[mid]
        return int(df.at[i, "勝者"]), int(df.at[i, "敗者"])

    def assign(mid: str, pa: int, pb: int) -> None:
        i = idx_map[mid]
        df.at[i, "選手A"] = int(pa)
        df.at[i, "選手B"] = int(pb)
        cw = int(df.at[i, "勝者"])
        if cw != 0 and (pa == 0 or pb == 0 or cw not in [pa, pb]):
            df.at[i, "勝者"] = 0
            df.at[i, "敗者"] = 0

    # 首輪資格戰 -> 16強
    w_r1_1, _ = wl("R1_1")
    w_r1_2, _ = wl("R1_2")
    assign("R16_1", int(df.at[idx_map["R16_1"], "選手A"]), w_r1_1)
    assign("R16_5", int(df.at[idx_map["R16_5"], "選手A"]), w_r1_2)

    # 16強 -> 八強
    w_r16_1, _ = wl("R16_1")
    w_r16_2, _ = wl("R16_2")
    w_r16_3, _ = wl("R16_3")
    w_r16_4, _ = wl("R16_4")
    w_r16_5, _ = wl("R16_5")
    w_r16_6, _ = wl("R16_6")
    w_r16_7, _ = wl("R16_7")
    w_r16_8, _ = wl("R16_8")

    assign("QF_1", w_r16_1, w_r16_2)
    assign("QF_2", w_r16_3, w_r16_4)
    assign("QF_3", w_r16_5, w_r16_6)
    assign("QF_4", w_r16_7, w_r16_8)

    # 八強 -> 四強
    w_qf1, _ = wl("QF_1")
    w_qf2, _ = wl("QF_2")
    w_qf3, _ = wl("QF_3")
    w_qf4, _ = wl("QF_4")

    assign("SF_1", w_qf1, w_qf2)
    assign("SF_2", w_qf3, w_qf4)

    # 四強 -> 冠軍賽 & 季軍賽
    w_sf1, l_sf1 = wl("SF_1")
    w_sf2, l_sf2 = wl("SF_2")

    assign("FINAL", w_sf1, w_sf2)
    assign("THIRD", l_sf1, l_sf2)

    return df


def render_se18_card(
    df: pd.DataFrame,
    row_idx: int,
    title: str,
    is_admin: bool,
    player_name_lookup: Dict[int, str],
) -> bool:
    """渲染單敗淘汰單場對戰卡片，若有修改回傳 True"""
    mid = str(df.at[row_idx, "match_id"])
    pa = int(df.at[row_idx, "選手A"])
    pb = int(df.at[row_idx, "選手B"])
    w = int(df.at[row_idx, "勝者"])
    p1_lbl = str(df.at[row_idx, "p1_label"])
    p2_lbl = str(df.at[row_idx, "p2_label"])

    def disp_name(pid: int, fallback: str) -> str:
        if pid == 0:
            return f"⚪ *{fallback}*"
        return f"{pid}號 {player_name_lookup.get(pid, '')}"

    with st.container(border=True):
        st.caption(f"📌 **{title}**")
        if w != 0 and w in [pa, pb]:
            if w == pa:
                st.markdown(f"🟢 **{disp_name(pa, p1_lbl)}** 👑")
                st.markdown(f"🔴 ~~{disp_name(pb, p2_lbl)}~~")
            else:
                st.markdown(f"🔴 ~~{disp_name(pa, p1_lbl)}~~")
                st.markdown(f"🟢 **{disp_name(pb, p2_lbl)}** 👑")
        else:
            st.markdown(f"🔴 {disp_name(pa, p1_lbl)}")
            st.markdown(f"🔵 {disp_name(pb, p2_lbl)}")

        if is_admin and pa != 0 and pb != 0:
            opts = [0, pa, pb]
            curr_idx = opts.index(w) if w in opts else 0
            sel = st.selectbox(
                "勝者",
                opts,
                format_func=lambda x: "選擇勝者..."
                if x == 0
                else f"{x}號 {player_name_lookup.get(x, '')}",
                index=curr_idx,
                key=f"se18_sel_{mid}",
                label_visibility="collapsed",
            )
            if sel != w:
                if sel == 0:
                    df.at[row_idx, "勝者"] = 0
                    df.at[row_idx, "敗者"] = 0
                else:
                    loser = pb if sel == pa else pa
                    df.at[row_idx, "勝者"] = int(sel)
                    df.at[row_idx, "敗者"] = int(loser)
                return True
    return False


# ==========================================
# 5. 側邊欄與權限控制
# ==========================================
st.sidebar.header("🔑 管理者驗證專區")
is_admin_check = st.sidebar.checkbox("開啟管理員控制權限", value=False)
is_admin = False

if is_admin_check:
    admin_input = st.sidebar.text_input(
        "輸入管理密碼", type="password", key="pwd_input"
    )
    if admin_input == ADMIN_PASSWORD:
        is_admin = True
        st.sidebar.success("🔓 管理員已授權")
    elif admin_input != "":
        st.sidebar.error("❌ 密碼錯誤")
    else:
        st.sidebar.caption("請輸入密碼以解鎖後台操作")


# ==========================================
# 6. 主頁面：第五屆 三重盃 戰鬥陀螺大賽
# ==========================================
st.title("💥 第五屆 三重盃 戰鬥陀螺大賽")
st.caption(
    "限定 18 人 瑞士輪淘汰賽（率先滿 3 勝者進入晉級區／外卡戰，先滿 3 敗者淘汰）"
)

tab1, tab2, tab_tree, tab3, tab4, tab5, tab_se18 = st.tabs([
    "📝 選手報名與抽籤",
    "⚔️ 預賽：瑞士輪控制台 (比分登記)",
    "🗺️ 瑞士輪對戰樹 (Swiss Flowchart)",
    "🗓️ 預賽對戰紀錄",
    "🏆 決賽 & 18人外卡附加賽",
    "📊 即時戰績榜 (含得失分與抗快分)",
    "🔥 加賽：18人單敗淘汰賽",
])

# --- Tab 1: 報名與抽籤 ---
with tab1:
    st.header("📝 選手報名 (限定 18 人)")
    if is_admin:
        with st.form("reg_form_18", clear_on_submit=True):
            col_name, col_btn = st.columns([3, 1])
            with col_name:
                name = st.text_input("輸入選手名稱*")
            with col_btn:
                st.markdown("<br>", unsafe_allow_html=True)
                submit_reg = st.form_submit_button(
                    "📥 新增選手", use_container_width=True
                )

            if submit_reg:
                if not name.strip():
                    st.error("❌ 名稱不能為空！")
                elif name.strip() in df_reg["選手名稱"].values:
                    st.error(f"❌ 選手【{name}】已在名單中！")
                elif len(df_reg) >= 18:
                    st.error("❌ 限定 18 人，已滿額！")
                else:
                    new_p = {"編號": 0, "選手名稱": name.strip()}
                    df_reg = pd.concat(
                        [df_reg, pd.DataFrame([new_p])], ignore_index=True
                    )
                    save_registrations(df_reg)
                    st.success(f"🎉 選手【{name}】報名成功！")
                    st.rerun()

    st.subheader(f"👥 已報名選手名單 (共 {len(df_reg)} / 18 人)")
    if not df_reg.empty:
        if is_admin:
            st.write("---")
            col_m1, col_m2, col_m3 = st.columns(3)

            with col_m1:
                st.markdown("#### 🗑️ 刪除指定選手")
                player_to_del = st.selectbox(
                    "選擇要刪除的選手：",
                    df_reg["選手名稱"].tolist(),
                    key="sel_del_player",
                )
                if st.button(
                    "確認刪除該選手", type="secondary", use_container_width=True
                ):
                    df_reg = df_reg[
                        df_reg["選手名稱"] != player_to_del
                    ].reset_index(drop=True)
                    save_registrations(df_reg)
                    st.toast(f"已刪除選手：{player_to_del}")
                    st.rerun()

            with col_m2:
                st.markdown("#### 🔀 調整 / 交換順序")
                p_list = df_reg["選手名稱"].tolist()
                if len(p_list) >= 2:
                    p_swap1 = st.selectbox(
                        "選手 A：", p_list, index=0, key="swap_p1"
                    )
                    p_swap2 = st.selectbox(
                        "選手 B：",
                        p_list,
                        index=min(1, len(p_list) - 1),
                        key="swap_p2",
                    )

                    btn_col1, btn_col2 = st.columns(2)
                    with btn_col1:
                        if st.button(
                            "🔄 對調位置",
                            type="secondary",
                            use_container_width=True,
                        ):
                            if p_swap1 == p_swap2:
                                st.warning("請選擇不同選手！")
                            else:
                                idx1 = df_reg[
                                    df_reg["選手名稱"] == p_swap1
                                ].index[0]
                                idx2 = df_reg[
                                    df_reg["選手名稱"] == p_swap2
                                ].index[0]
                                (
                                    df_reg.loc[idx1, "選手名稱"],
                                    df_reg.loc[idx2, "選手名稱"],
                                ) = (
                                    df_reg.loc[idx2, "選手名稱"],
                                    df_reg.loc[idx1, "選手名稱"],
                                )
                                save_registrations(df_reg)
                                st.toast(
                                    f"已對調【{p_swap1}】與【{p_swap2}】！"
                                )
                                st.rerun()
                    with btn_col2:
                        if st.button(
                            "🎲 隨機洗牌",
                            type="secondary",
                            use_container_width=True,
                        ):
                            df_reg["選手名稱"] = (
                                df_reg["選手名稱"].sample(frac=1).values
                            )
                            save_registrations(df_reg)
                            st.toast("名單順序已重新隨機打散！")
                            st.rerun()
                else:
                    st.caption("至少需 2 位選手才能調整順序")

            with col_m3:
                st.markdown("#### ⚠️ 重置清空名單")
                confirm_clear = st.checkbox("勾選以確認清空所有名單與賽程")
                if st.button(
                    "⚠️ 清空所有選手名單",
                    type="primary",
                    use_container_width=True,
                    disabled=not confirm_clear,
                ):
                    empty_df = pd.DataFrame(columns=["編號", "選手名稱"])
                    save_registrations(empty_df)
                    save_swiss_matches(None)
                    save_playin(None)
                    save_finals(None)
                    save_se18(None)
                    st.toast("已清空所有名單與賽程資料！")
                    st.rerun()

            st.write("---")
            st.markdown("#### 📋 目前完整名單")
            st.dataframe(
                df_reg[["編號", "選手名稱"]],
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.dataframe(
                df_reg[["編號", "選手名稱"]],
                use_container_width=True,
                hide_index=True,
            )
    else:
        st.info("目前尚未有選手報名。")

    if is_admin and len(df_reg) == 18 and (df_reg["編號"] == 0).all():
        st.write("---")
        if st.button(
            "🎲 確定隨機產生 1~18 號編號與第 1 輪對戰",
            type="primary",
            use_container_width=True,
        ):
            shuffled_df = df_reg.sample(frac=1).reset_index(drop=True)
            shuffled_df["編號"] = list(range(1, 19))
            df_reg = shuffled_df
            save_registrations(df_reg)

            p_ids = list(range(1, 19))
            random.shuffle(p_ids)

            round1_matches = []
            for i in range(0, 18, 2):
                round1_matches.append({
                    "輪次": 1,
                    "組別標籤": "戰績 0-0 區",
                    "選手A_編號": p_ids[i],
                    "選手B_編號": p_ids[i + 1],
                    "勝者_編號": 0,
                    "選手A_得分": 0,
                    "選手B_得分": 0,
                })

            save_swiss_matches(pd.DataFrame(round1_matches))
            st.success("🎉 18 人隨機抽籤完成！第 1 輪對戰已自動產生！")
            st.rerun()

# --- Tab 2: 控制台 ---
with tab2:
    st.header("⚔️ 預賽：瑞士輪控制台 (比分登記與比序)")
    if df_swiss is None or (df_reg["編號"] == 0).all():
        st.warning("⏳ 請先完成選手報名與盲抽！")
    else:
        (
            wins,
            losses,
            buchholz,
            point_diff,
            scores_for,
            scores_against,
            qualified,
            eliminated,
            active,
            _,
            _,
            _,
            _,
        ) = calculate_swiss_cutoff_standings()

        current_max_round = int(df_swiss["輪次"].max())
        r_matches = df_swiss[df_swiss["輪次"] == current_max_round]
        completed_r_count = sum(
            1 for w in r_matches["勝者_編號"] if w not in [0, "0", ""]
        )
        total_r_matches = len(r_matches)

        if qualified:
            q_list = [
                f"{p}號"
                f" {player_map.get(p, '')}(抗快:{buchholz[p]}|差:{point_diff[p]:+d})"
                for p in qualified
            ]
            qualified_str = ", ".join(q_list)
        else:
            qualified_str = "無"

        if eliminated:
            e_list = [f"{p}號 {player_map.get(p, '')}" for p in eliminated]
            eliminated_str = ", ".join(e_list)
        else:
            eliminated_str = "無"

        st.info(
            f"### 📍 當前進行：第 {current_max_round} 輪 (該輪進度：{completed_r_count} / {total_r_matches} 場)\n"
            f"* 🏆 **已獲 3 勝名單 ({len(qualified)} 人)**：{qualified_str}\n"
            f"* ❌ **已淘汰名單 ({len(eliminated)} 人)**：{eliminated_str}"
        )

        for m_idx, row in r_matches.iterrows():
            p1_id, p2_id, w_id = (
                int(row["選手A_編號"]),
                int(row["選手B_編號"]),
                int(row["勝者_編號"]),
            )
            s1_curr = int(row.get("選手A_得分", 0))
            s2_curr = int(row.get("選手B_得分", 0))
            p1_str = f"{p1_id}號 {player_map.get(p1_id, '')}"

            if p2_id == 0:
                st.write(
                    f"#### 🎉 【{row['組別標籤']}】 **🟢 {p1_str}** 本輪輪空（自動獲得 1 勝，比分記 `4 : 2`）"
                )
                st.write("---")
                continue

            p2_str = f"{p2_id}號 {player_map.get(p2_id, '')}"

            st.write(
                f"#### 🥊 【{row['組別標籤']}】 **🔴 {p1_str}** 🆚 **🔵"
                f" {p2_str}**"
            )

            if is_admin:
                c1, c2, c3 = st.columns([2, 2, 3])
                with c1:
                    s1_val = st.number_input(
                        f"🔴 {p1_str} 得分",
                        min_value=0,
                        max_value=20,
                        value=s1_curr,
                        key=f"score_a_{current_max_round}_{m_idx}",
                    )
                with c2:
                    s2_val = st.number_input(
                        f"🔵 {p2_str} 得分",
                        min_value=0,
                        max_value=20,
                        value=s2_curr,
                        key=f"score_b_{current_max_round}_{m_idx}",
                    )
                with c3:
                    st.markdown("<br>", unsafe_allow_html=True)
                    if st.button(
                        "💾 儲存比分與結果",
                        key=f"save_match_{current_max_round}_{m_idx}",
                        type="primary" if w_id != 0 else "secondary",
                        use_container_width=True,
                    ):
                        if s1_val == s2_val:
                            st.error("❌ 比分不能平手！請輸入勝負分數")
                        else:
                            winner_id = p1_id if s1_val > s2_val else p2_id
                            df_swiss.at[m_idx, "選手A_得分"] = s1_val
                            df_swiss.at[m_idx, "選手B_得分"] = s2_val
                            df_swiss.at[m_idx, "勝者_編號"] = winner_id
                            save_swiss_matches(df_swiss)
                            st.toast(
                                f"比分儲存成功！勝者：{player_map.get(winner_id,'')}"
                            )
                            st.rerun()

                if w_id != 0:
                    st.caption(
                        f"目前紀錄：`{s1_curr} : {s2_curr}` ｜ 勝者："
                        f" `{player_map.get(w_id, '')}`"
                    )
                    if max(s1_curr, s2_curr) < 4:
                        st.warning(
                            "⚠️ 注意：目前登記分數雙方皆未達 4 分，請確認是否為正常完賽比分。"
                        )
            else:
                if w_id != 0:
                    st.write(
                        f"比賽結果：`{s1_curr} : {s2_curr}` ｜"
                        f" 勝者：`{player_map.get(w_id, '')}`"
                    )
                else:
                    st.write("比賽結果：`比賽中 / 尚未開打`")
            st.write("---")

        if is_admin:
            st.write("---")
            col_next, col_back = st.columns(2)

            with col_next:
                if completed_r_count == total_r_matches:
                    if len(active) >= 2:
                        if st.button(
                            f"🚀 生成第 {current_max_round + 1} 輪對戰"
                            f" (剩餘 {len(active)} 人比賽中)",
                            type="primary",
                            use_container_width=True,
                        ):
                            next_m = generate_cutoff_next_round_pairs(
                                current_max_round + 1
                            )
                            df_swiss = pd.concat(
                                [df_swiss, pd.DataFrame(next_m)],
                                ignore_index=True,
                            )
                            save_swiss_matches(df_swiss)
                            st.rerun()
                    else:
                        st.success(
                            "🎉 預賽瑞士輪階段已結束！請至【決賽 & 18人外卡附加賽】查看晉級與外卡戰！"
                        )
                else:
                    st.caption(
                        f"⏳ 該輪尚有 {total_r_matches - completed_r_count} 場比賽未完賽，完成後方可生成下一輪。"
                    )

            with col_back:
                if current_max_round > 1:
                    if st.button(
                        f"↩️ 刪除第 {current_max_round} 輪（返回第 {current_max_round - 1} 輪）",
                        type="secondary",
                        use_container_width=True,
                    ):
                        df_swiss = df_swiss[
                            df_swiss["輪次"] != current_max_round
                        ]
                        save_swiss_matches(df_swiss)
                        st.toast(
                            f"已刪除第 {current_max_round} 輪對戰，順利返回第 {current_max_round - 1} 輪！"
                        )
                        st.rerun()
                elif current_max_round == 1:
                    if st.button(
                        "↩️ 撤銷第 1 輪對戰（重置編號與對戰表）",
                        type="secondary",
                        use_container_width=True,
                    ):
                        df_reg["編號"] = 0
                        save_registrations(df_reg)
                        save_swiss_matches(None)
                        st.toast("已重置第 1 輪對戰與編號，可重新產生盲抽！")
                        st.rerun()

# --- Tab 3: 瑞士輪樹狀圖 (Flowchart) ---
with tab_tree:
    st.header("🗺️ 瑞士輪賽程對戰樹 (Swiss Flowchart)")
    st.caption("依輪次與戰績分區橫向展示賽程全貌")

    if df_swiss is None or df_swiss.empty:
        st.info("⏳ 預賽尚未開始，請先完成抽籤並生成第 1 輪對戰！")
    else:
        (
            wins,
            losses,
            buchholz,
            point_diff,
            scores_for,
            scores_against,
            qualified,
            eliminated,
            active,
            _,
            _,
            _,
            _,
        ) = calculate_swiss_cutoff_standings()

        col_q, col_e = st.columns(2)
        with col_q:
            q_names = (
                [
                    f"{p}號"
                    f" {player_map.get(p, '')}(抗快:{buchholz[p]}|差:{point_diff[p]:+d})"
                    for p in qualified
                ]
                if qualified
                else ["尚無"]
            )
            st.success(
                f"🏆 **已達 3 勝名單 ({len(qualified)} 人)**：\n\n"
                + "、".join(q_names)
            )
        with col_e:
            e_names = (
                [f"{p}號 {player_map.get(p, '')}" for p in eliminated]
                if eliminated
                else ["尚無"]
            )
            st.error(
                f"❌ **已淘汰選手 ({len(eliminated)} 人)**：\n\n"
                + "、".join(e_names)
            )

        st.write("---")

        current_max_r = int(df_swiss["輪次"].max())
        cols = st.columns(5)

        for r_idx in range(1, 6):
            with cols[r_idx - 1]:
                st.markdown(f"### **第 {r_idx} 輪**")

                if r_idx <= current_max_r:
                    r_df = df_swiss[df_swiss["輪次"] == r_idx]
                    if r_df.empty:
                        st.caption("尚無對戰")
                    else:
                        unique_groups = r_df["組別標籤"].unique()
                        for g_tag in unique_groups:
                            st.caption(f"📌 {g_tag}")
                            g_matches = r_df[r_df["組別標籤"] == g_tag]

                            for _, m_row in g_matches.iterrows():
                                p1_id = int(m_row["選手A_編號"])
                                p2_id = int(m_row["選手B_編號"])
                                w_id = int(m_row["勝者_編號"])
                                s1 = int(m_row.get("選手A_得分", 0))
                                s2 = int(m_row.get("選手B_得分", 0))

                                p1_name = f"{p1_id}號 {player_map.get(p1_id, '')}"

                                with st.container(border=True):
                                    if p2_id == 0:
                                        st.markdown(
                                            f"🟢 **{p1_name}** ({s1}) 👑"
                                        )
                                        st.markdown("⚪ *輪空自動晉級*")
                                        if wins[p1_id] >= 3:
                                            st.caption("🎉 **取得第3勝！**")
                                    else:
                                        p2_name = f"{p2_id}號 {player_map.get(p2_id, '')}"
                                        if w_id == p1_id:
                                            st.markdown(
                                                f"🟢 **{p1_name}** ({s1}) 👑"
                                            )
                                            st.markdown(
                                                f"🔴 ~~{p2_name}~~ ({s2})"
                                            )
                                            if wins[p1_id] >= 3:
                                                st.caption("🎉 **取得第3勝！**")
                                            if losses[p2_id] >= 3:
                                                st.caption(
                                                    "💀 **累積3敗淘汰**"
                                                )
                                        elif w_id == p2_id:
                                            st.markdown(
                                                f"🔴 ~~{p1_name}~~ ({s1})"
                                            )
                                            st.markdown(
                                                f"🟢 **{p2_name}** ({s2}) 👑"
                                            )
                                            if wins[p2_id] >= 3:
                                                st.caption("🎉 **取得第3勝！**")
                                            if losses[p1_id] >= 3:
                                                st.caption(
                                                    "💀 **累積3敗淘汰**"
                                                )
                                        else:
                                            st.markdown(f"⚔️ {p1_name}")
                                            st.markdown(f" 🆚 {p2_name}")
                else:
                    st.caption("⏳ 尚未開打")
                    with st.container(border=True):
                        st.markdown("⚪ *TBD (待定)*")
                        st.markdown("⚪ *TBD (待定)*")

# --- Tab 4: 對戰紀錄 ---
with tab3:
    st.header("🗓️ 預賽對戰紀錄 (含小局比分)")
    if df_swiss is not None:
        for r in range(1, int(df_swiss["輪次"].max()) + 1):
            st.subheader(f"🌀 第 {r} 輪")
            r_df = df_swiss[df_swiss["輪次"] == r]
            disp = []
            for _, row in r_df.iterrows():
                p1_id, p2_id, w_id = (
                    int(row["選手A_編號"]),
                    int(row["選手B_編號"]),
                    int(row["勝者_編號"]),
                )
                s1 = int(row.get("選手A_得分", 0))
                s2 = int(row.get("選手B_得分", 0))

                disp.append({
                    "組別": row["組別標籤"],
                    "選手 A": f"{p1_id}號 {player_map.get(p1_id, '')}",
                    "選手 B": (
                        f"{p2_id}號 {player_map.get(p2_id, '')}"
                        if p2_id != 0
                        else "輪空 (Bye)"
                    ),
                    "對戰比分": f"{s1} : {s2}" if w_id != 0 else "⏳ 未完賽",
                    "獲勝者": (
                        player_map.get(w_id, "⏳ 待定")
                        if w_id != 0
                        else "⏳ 待定"
                    ),
                })
            st.dataframe(
                pd.DataFrame(disp),
                use_container_width=True,
                hide_index=True,
            )

# --- Tab 5: 決賽 & 18人外卡賽 ---
with tab4:
    st.header("🏆 決賽 & 18人外卡附加賽 (Play-In Match)")
    (
        wins,
        losses,
        buchholz,
        point_diff,
        scores_for,
        scores_against,
        qualified,
        eliminated,
        active,
        _,
        _,
        h2h_winners,
        unresolved_ties,
    ) = calculate_swiss_cutoff_standings()

    if len(active) > 0 or len(qualified) < 8:
        st.warning(
            f"⏳ 預賽瑞士輪尚未全數完賽（目前 {len(qualified)} 位 3 勝、尚有 {len(active)} 位選手比賽中），請待預賽全部結束後再進行外卡戰與八強抽籤！"
        )
    else:
        st.success(f"🎉 預賽已全數完賽，共有 {len(qualified)} 位選手取得 3 勝！")

        final_8_players = []

        if len(qualified) == 8:
            final_8_players = qualified.copy()
            st.info("💡 剛好 8 人 3 勝晉級，無需進行外卡賽，直通八強！")
        elif len(qualified) >= 9:
            # 檢查第 7、8、9 名邊緣是否有「五項積分完全相同且預賽未交手」的同分爭議
            def q_stats(x: int) -> Tuple[int, int, int, int, int]:
                return (
                    wins[x],
                    -losses[x],
                    buchholz[x],
                    point_diff[x],
                    scores_for[x],
                )

            boundary_tie_group = [
                p
                for p in qualified
                if p in unresolved_ties
                and (
                    q_stats(p) == q_stats(qualified[6])
                    or q_stats(p) == q_stats(qualified[7])
                    or q_stats(p) == q_stats(qualified[8])
                )
            ]

            top_7 = qualified[:7]
            p8 = qualified[7]
            p9 = qualified[8]

            if len(boundary_tie_group) >= 2:
                tie_names = "、".join([
                    f"**{p}號 {player_map.get(p,'')}**"
                    for p in boundary_tie_group
                ])
                st.warning(
                    f"⚠️ **偵測到晉級邊緣名次完全同分且預賽未交手**：{tie_names}\n\n"
                    f"建議現場以 **「1 分驟死戰（搶 1 分先勝）」或「抽籤／猜拳」** 決定誰拿保送席、誰打外卡戰；管理員可直接在下方調整外卡對戰選手！"
                )
                if is_admin:
                    with st.container(border=True):
                        st.markdown("##### 🔧 同分裁定：手動指定外卡對戰組合")
                        c_t1, c_t2 = st.columns(2)
                        with c_t1:
                            p8 = st.selectbox(
                                "外卡戰 選手 A（第 8 種子）：",
                                qualified,
                                index=qualified.index(p8),
                                format_func=lambda x: f"{x}號 {player_map.get(x,'')} (排名第{qualified.index(x)+1})",
                                key="override_p8",
                            )
                        with c_t2:
                            rem_q = [p for p in qualified if p != p8]
                            default_p9_idx = (
                                rem_q.index(p9) if p9 in rem_q else 0
                            )
                            p9 = st.selectbox(
                                "外卡戰 選手 B（第 9 種子）：",
                                rem_q,
                                index=default_p9_idx,
                                format_func=lambda x: f"{x}號 {player_map.get(x,'')} (排名第{qualified.index(x)+1})",
                                key="override_p9",
                            )
                        top_7 = [p for p in qualified if p not in [p8, p9]][:7]

            st.write("### ⚔️ 第一階段：18人外卡生死戰 (Play-In Match)")
            st.markdown(
                "* 🏆 **保送八強名單 (7 人)**："
                + "、".join([
                    f"**{p}號 {player_map.get(p,'')}**" for p in top_7
                ])
                + f"""
            * ⚔️ **外卡生死戰 (爭奪最後 1 張八強門票)**：
              * {p8}號 {player_map.get(p8,'')} (抗快:{buchholz[p8]}｜差:{point_diff[p8]:+d}) 🆚 {p9}號 {player_map.get(p9,'')} (抗快:{buchholz[p9]}｜差:{point_diff[p9]:+d})
            """
            )

            if (
                df_playin is None
                or df_playin.empty
                or int(
                    df_playin.loc[
                        df_playin["場次"] == "外卡戰", "選手A"
                    ].values[0]
                )
                != p8
                or int(
                    df_playin.loc[
                        df_playin["場次"] == "外卡戰", "選手B"
                    ].values[0]
                )
                != p9
            ):
                p_data = [
                    {"場次": "外卡戰", "選手A": p8, "選手B": p9, "勝者": 0}
                ]
                df_playin = pd.DataFrame(p_data)
                save_playin(df_playin)

            pi_w = int(
                df_playin.loc[df_playin["場次"] == "外卡戰", "勝者"].values[0]
            )
            opts_pi = [0, p8, p9]
            if pi_w not in opts_pi:
                pi_w = 0

            p8_str = f"{p8}號 {player_map.get(p8,'')}"
            p9_str = f"{p9}號 {player_map.get(p9,'')}"

            st.markdown(
                f"##### ⚔️ 外卡戰：**🔴 {p8_str}** 🆚 **🔵 {p9_str}**"
            )
            if is_admin:
                sel_pi = st.selectbox(
                    "選擇外卡戰勝者：",
                    opts_pi,
                    format_func=lambda x: "請選擇..."
                    if x == 0
                    else f"{x}號 {player_map.get(x,'')}",
                    index=opts_pi.index(pi_w),
                    key="sel_pi_18",
                )
                if sel_pi != pi_w:
                    df_playin.loc[df_playin["場次"] == "外卡戰", "勝者"] = (
                        sel_pi
                    )
                    save_playin(df_playin)
                    st.rerun()
            else:
                st.write(
                    f"勝者："
                    f" `{player_map.get(pi_w, '比賽中') if pi_w != 0 else '比賽中'}`"
                )

            if pi_w != 0:
                final_8_players = top_7 + [pi_w]
                f8_str = "、".join([
                    f"{p}號 {player_map.get(p,'')}" for p in final_8_players
                ])
                st.success(f"🎉 **最終八強產生**：{f8_str}")

        # ----------------------------------------
        # 八強單淘汰賽專區
        # ----------------------------------------
        st.write("---")
        st.write("### 🥊 第二階段：八強單淘汰決賽")

        if len(final_8_players) == 8:
            if is_admin:
                draw_btn_text = (
                    "🎲 進行八強隨機抽籤 / 重新對調"
                    if df_finals is not None and not df_finals.empty
                    else "🎲 進行八強隨機抽籤"
                )
                if st.button(draw_btn_text, type="primary"):
                    shuffled_8 = final_8_players.copy()
                    random.shuffle(shuffled_8)

                    s = [str(player_map.get(p, "")) for p in shuffled_8]
                    finals_data = [
                        {
                            "階段": "半準決賽1",
                            "選手1": s[0],
                            "選手2": s[1],
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "半準決賽2",
                            "選手1": s[2],
                            "選手2": s[3],
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "半準決賽3",
                            "選手1": s[4],
                            "選手2": s[5],
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "半準決賽4",
                            "選手1": s[6],
                            "選手2": s[7],
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "準決賽A",
                            "選手1": "待定",
                            "選手2": "待定",
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "準決賽B",
                            "選手1": "待定",
                            "選手2": "待定",
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "季軍賽",
                            "選手1": "待定",
                            "選手2": "待定",
                            "勝者": "",
                            "敗者": "",
                        },
                        {
                            "階段": "冠軍賽",
                            "選手1": "待定",
                            "選手2": "待定",
                            "勝者": "",
                            "敗者": "",
                        },
                    ]
                    df_finals = pd.DataFrame(finals_data)
                    save_finals(df_finals)
                    st.toast("🎲 八強對戰組合已產生！")
                    st.rerun()

            if df_finals is None or df_finals.empty:
                st.info(
                    "💡 請管理員點擊上方【🎲 進行八強隨機抽籤】以產生對戰圖！"
                )
            else:
                for col in ["階段", "選手1", "選手2", "勝者", "敗者"]:
                    df_finals[col] = df_finals[col].astype(str)

                st.subheader("🥊 1. 八強半準決賽 (Quarter-Finals)")
                col1, col2, col3, col4 = st.columns(4)

                q_stages = [
                    "半準決賽1",
                    "半準決賽2",
                    "半準決賽3",
                    "半準決賽4",
                ]
                q_cols = [col1, col2, col3, col4]

                for idx, stage in enumerate(q_stages):
                    with q_cols[idx]:
                        p1 = df_finals.loc[
                            df_finals["階段"] == stage, "選手1"
                        ].values[0]
                        p2 = df_finals.loc[
                            df_finals["階段"] == stage, "選手2"
                        ].values[0]
                        w = df_finals.loc[
                            df_finals["階段"] == stage, "勝者"
                        ].values[0]

                        st.markdown(f"##### ⚔️ {stage}")
                        st.write(f"🔴 **{p1}** VS 🔵 **{p2}**")

                        if is_admin:
                            opts = ["請選擇勝者...", p1, p2]
                            curr = w if w in opts else "請選擇勝者..."
                            sel = st.selectbox(
                                f"勝者 ({stage})：",
                                opts,
                                index=opts.index(curr),
                                key=f"sel_{stage}",
                            )
                            if sel != "請選擇勝者..." and sel != w:
                                loser = p2 if sel == p1 else p1
                                df_finals.loc[
                                    df_finals["階段"] == stage, "勝者"
                                ] = str(sel)
                                df_finals.loc[
                                    df_finals["階段"] == stage, "敗者"
                                ] = str(loser)

                                w1 = df_finals.loc[
                                    df_finals["階段"] == "半準決賽1",
                                    "勝者",
                                ].values[0]
                                w2 = df_finals.loc[
                                    df_finals["階段"] == "半準決賽2",
                                    "勝者",
                                ].values[0]
                                w3 = df_finals.loc[
                                    df_finals["階段"] == "半準決賽3",
                                    "勝者",
                                ].values[0]
                                w4 = df_finals.loc[
                                    df_finals["階段"] == "半準決賽4",
                                    "勝者",
                                ].values[0]

                                if w1 and w2:
                                    df_finals.loc[
                                        df_finals["階段"] == "準決賽A",
                                        "選手1",
                                    ] = str(w1)
                                    df_finals.loc[
                                        df_finals["階段"] == "準決賽A",
                                        "選手2",
                                    ] = str(w2)
                                if w3 and w4:
                                    df_finals.loc[
                                        df_finals["階段"] == "準決賽B",
                                        "選手1",
                                    ] = str(w3)
                                    df_finals.loc[
                                        df_finals["階段"] == "準決賽B",
                                        "選手2",
                                    ] = str(w4)

                                save_finals(df_finals)
                                st.rerun()
                        else:
                            st.write(f"勝者：`{w if w else '比賽中'}`")

                st.write("---")
                st.subheader("🥊 2. 準決賽 (Semi-Finals)")
                col_sfa, col_sfb = st.columns(2)

                sf_a_p1 = df_finals.loc[
                    df_finals["階段"] == "準決賽A", "選手1"
                ].values[0]
                sf_a_p2 = df_finals.loc[
                    df_finals["階段"] == "準決賽A", "選手2"
                ].values[0]
                sf_a_w = df_finals.loc[
                    df_finals["階段"] == "準決賽A", "勝者"
                ].values[0]

                sf_b_p1 = df_finals.loc[
                    df_finals["階段"] == "準決賽B", "選手1"
                ].values[0]
                sf_b_p2 = df_finals.loc[
                    df_finals["階段"] == "準決賽B", "選手2"
                ].values[0]
                sf_b_w = df_finals.loc[
                    df_finals["階段"] == "準決賽B", "勝者"
                ].values[0]

                with col_sfa:
                    st.markdown("##### ⚔️ 準決賽 A")
                    st.write(f"🔴 **{sf_a_p1}** VS 🔵 **{sf_a_p2}**")
                    if is_admin and sf_a_p1 != "待定" and sf_a_p2 != "待定":
                        opts_a = ["請選擇勝者...", sf_a_p1, sf_a_p2]
                        curr_a = (
                            sf_a_w if sf_a_w in opts_a else "請選擇勝者..."
                        )
                        sel_a = st.selectbox(
                            "選擇準決賽 A 勝者：",
                            opts_a,
                            index=opts_a.index(curr_a),
                            key="sel_sfa",
                        )
                        if sel_a != "請選擇勝者..." and sel_a != sf_a_w:
                            loser_a = sf_a_p2 if sel_a == sf_a_p1 else sf_a_p1
                            df_finals.loc[
                                df_finals["階段"] == "準決賽A", "勝者"
                            ] = str(sel_a)
                            df_finals.loc[
                                df_finals["階段"] == "準決賽A", "敗者"
                            ] = str(loser_a)

                            sf_b_l = df_finals.loc[
                                df_finals["階段"] == "準決賽B", "敗者"
                            ].values[0]
                            sf_b_w_curr = df_finals.loc[
                                df_finals["階段"] == "準決賽B", "勝者"
                            ].values[0]

                            if loser_a and sf_b_l and sf_b_l != "":
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "選手1"
                                ] = str(loser_a)
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "選手2"
                                ] = str(sf_b_l)
                            if sel_a and sf_b_w_curr and sf_b_w_curr != "":
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "選手1"
                                ] = str(sel_a)
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "選手2"
                                ] = str(sf_b_w_curr)

                            save_finals(df_finals)
                            st.rerun()
                    else:
                        st.write(f"勝者：`{sf_a_w if sf_a_w else '未決定'}`")

                with col_sfb:
                    st.markdown("##### ⚔️ 準決賽 B")
                    st.write(f"🔴 **{sf_b_p1}** VS 🔵 **{sf_b_p2}**")
                    if is_admin and sf_b_p1 != "待定" and sf_b_p2 != "待定":
                        opts_b = ["請選擇勝者...", sf_b_p1, sf_b_p2]
                        curr_b = (
                            sf_b_w if sf_b_w in opts_b else "請選擇勝者..."
                        )
                        sel_b = st.selectbox(
                            "選擇準決賽 B 勝者：",
                            opts_b,
                            index=opts_b.index(curr_b),
                            key="sel_sfb",
                        )
                        if sel_b != "請選擇勝者..." and sel_b != sf_b_w:
                            loser_b = sf_b_p2 if sel_b == sf_b_p1 else sf_b_p1
                            df_finals.loc[
                                df_finals["階段"] == "準決賽B", "勝者"
                            ] = str(sel_b)
                            df_finals.loc[
                                df_finals["階段"] == "準決賽B", "敗者"
                            ] = str(loser_b)

                            sf_a_l = df_finals.loc[
                                df_finals["階段"] == "準決賽A", "敗者"
                            ].values[0]
                            sf_a_w_curr = df_finals.loc[
                                df_finals["階段"] == "準決賽A", "勝者"
                            ].values[0]

                            if loser_b and sf_a_l and sf_a_l != "":
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "選手1"
                                ] = str(sf_a_l)
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "選手2"
                                ] = str(loser_b)
                            if sel_b and sf_a_w_curr and sf_a_w_curr != "":
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "選手1"
                                ] = str(sf_a_w_curr)
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "選手2"
                                ] = str(sel_b)

                            save_finals(df_finals)
                            st.rerun()
                    else:
                        st.write(f"勝者：`{sf_b_w if sf_b_w else '未決定'}`")

                st.write("---")
                st.subheader("🥇 3. 總決賽 (Finals)")
                col_3rd, col_1st = st.columns(2)

                p3_1 = str(
                    df_finals.loc[
                        df_finals["階段"] == "季軍賽", "選手1"
                    ].values[0]
                )
                p3_2 = str(
                    df_finals.loc[
                        df_finals["階段"] == "季軍賽", "選手2"
                    ].values[0]
                )
                p3_w = str(
                    df_finals.loc[
                        df_finals["階段"] == "季軍賽", "勝者"
                    ].values[0]
                )

                p1_1 = str(
                    df_finals.loc[
                        df_finals["階段"] == "冠軍賽", "選手1"
                    ].values[0]
                )
                p1_2 = str(
                    df_finals.loc[
                        df_finals["階段"] == "冠軍賽", "選手2"
                    ].values[0]
                )
                p1_w = str(
                    df_finals.loc[
                        df_finals["階段"] == "冠軍賽", "勝者"
                    ].values[0]
                )

                with col_3rd:
                    st.markdown("##### 🥉 季軍賽 (3rd Place)")
                    if p3_1 != "待定" and p3_2 != "待定":
                        st.write(f"🔴 **{p3_1}** VS 🔵 **{p3_2}**")
                        if is_admin:
                            opts_3 = ["請選擇勝者...", p3_1, p3_2]
                            curr_3 = (
                                p3_w if p3_w in opts_3 else "請選擇勝者..."
                            )
                            sel_3 = st.selectbox(
                                "選擇季軍賽勝者：",
                                opts_3,
                                index=opts_3.index(curr_3),
                                key="p3_sel",
                            )
                            if sel_3 != "請選擇勝者..." and sel_3 != p3_w:
                                loser_3 = p3_2 if sel_3 == p3_1 else p3_1
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "勝者"
                                ] = str(sel_3)
                                df_finals.loc[
                                    df_finals["階段"] == "季軍賽", "敗者"
                                ] = str(loser_3)
                                save_finals(df_finals)
                                st.rerun()
                        else:
                            st.write(f"勝者：`{p3_w if p3_w else '未決定'}`")

                with col_1st:
                    st.markdown("##### 👑 冠軍賽 (Championship)")
                    if p1_1 != "待定" and p1_2 != "待定":
                        st.write(f"🔴 **{p1_1}** VS 🔵 **{p1_2}**")
                        if is_admin:
                            opts_1 = ["請選擇勝者...", p1_1, p1_2]
                            curr_1 = (
                                p1_w if p1_w in opts_1 else "請選擇勝者..."
                            )
                            sel_1 = st.selectbox(
                                "選擇冠軍賽勝者：",
                                opts_1,
                                index=opts_1.index(curr_1),
                                key="p1_sel",
                            )
                            if sel_1 != "請選擇勝者..." and sel_1 != p1_w:
                                loser_1 = p1_2 if sel_1 == p1_1 else p1_1
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "勝者"
                                ] = str(sel_1)
                                df_finals.loc[
                                    df_finals["階段"] == "冠軍賽", "敗者"
                                ] = str(loser_1)
                                save_finals(df_finals)
                                st.rerun()
                        else:
                            st.write(f"勝者：`{p1_w if p1_w else '未決定'}`")

                if p1_w and p3_w and p1_w != "" and p3_w != "":
                    st.write("---")
                    st.balloons()
                    champion = df_finals.loc[
                        df_finals["階段"] == "冠軍賽", "勝者"
                    ].values[0]
                    runner_up = df_finals.loc[
                        df_finals["階段"] == "冠軍賽", "敗者"
                    ].values[0]
                    third_place = df_finals.loc[
                        df_finals["階段"] == "季軍賽", "勝者"
                    ].values[0]
                    fourth_place = df_finals.loc[
                        df_finals["階段"] == "季軍賽", "敗者"
                    ].values[0]

                    st.success(f"""
                    ### 🎉 第五屆 三重盃 正賽最終前 4 強榮譽榜：
                    * 🥇 **冠軍**：{champion}
                    * 🥈 **亞軍**：{runner_up}
                    * 🥉 **季軍**：{third_place}
                    * 🏅 **殿軍**：{fourth_place}
                    """)
        else:
            st.info("⏳ 請先完成外卡戰以判定最終 8 強名單！")

# --- Tab 6: 戰績榜 (含得失分與對戰勝負比序) ---
with tab5:
    st.header("📊 即時戰績榜 (依 勝 ➔ 敗 ➔ 抗快 ➔ 得失分 ➔ 對戰勝負 排序)")
    if df_swiss is not None:
        (
            wins,
            losses,
            buchholz,
            point_diff,
            scores_for,
            scores_against,
            qualified,
            eliminated,
            active,
            _,
            _,
            h2h_winners,
            unresolved_ties,
        ) = calculate_swiss_cutoff_standings()

        # 依最新完整比序規則排列全體選手（qualified -> active -> eliminated）
        all_p_sorted = qualified + active + eliminated

        tb = []
        for rank_idx, p_id in enumerate(all_p_sorted, 1):
            st_str = "🟢 進行中"
            if p_id in qualified:
                if len(qualified) > 8:
                    if rank_idx <= 7:
                        st_str = "🏆 保送八強 (1~7名)"
                    elif rank_idx <= 9:
                        st_str = "⚔️ 外卡生死戰 (8~9名)"
                    else:
                        st_str = "🏆 3勝晉級區"
                else:
                    st_str = "🏆 已晉級八強"
            elif p_id in eliminated:
                st_str = "❌ 已淘汰"

            if p_id in unresolved_ties:
                st_str += " ⚠️完全同分"

            tb.append({
                "排名名次": f"第 {rank_idx} 名",
                "編號": f"{p_id} 號",
                "選手名稱": player_map.get(p_id, ""),
                "勝場": wins[p_id],
                "敗場": losses[p_id],
                "抗快分 (Buchholz)": buchholz[p_id],
                "總得分": scores_for[p_id],
                "總失分": scores_against[p_id],
                "得失分差": f"{point_diff[p_id]:+d}",
                "當前狀態": st_str,
            })
        st.table(tb)

# --- Tab 7: 加賽：18人單敗淘汰賽 ---
with tab_se18:
    st.header("🔥 加賽：18人單敗淘汰賽 (Single Elimination)")
    st.caption(
        "正賽結束後加碼賽制：全體 18 位選手單敗淘汰（首輪 4 人打資格戰，14 人輪空進 16 強，含季軍賽）"
    )

    if len(df_reg) < 18:
        st.warning(
            f"⏳ 請先在【📝 選手報名與抽籤】湊滿 18 位選手（目前 {len(df_reg)} / 18 人）即可開啟 18 人單敗淘汰賽！"
        )
    else:
        if (df_reg["編號"] != 0).all():
            se_p_ids = [int(p) for p in df_reg["編號"].tolist()]
            se_name_map = dict(zip(df_reg["編號"], df_reg["選手名稱"]))
        else:
            se_p_ids = list(range(1, 19))
            se_name_map = {
                i + 1: str(df_reg.iloc[i]["選手名稱"]) for i in range(18)
            }

        # 管理員控制列：產生 / 重置 18 人單敗對戰表
        if is_admin:
            with st.container(border=True):
                st.markdown("#### 🛠️ 加賽賽程管理")
                col_se_btn1, col_se_btn2, col_se_btn3 = st.columns(3)

                with col_se_btn1:
                    if st.button(
                        "🎲 隨機抽籤產生 18 人單敗表",
                        type="primary",
                        use_container_width=True,
                    ):
                        rand_ids = se_p_ids.copy()
                        random.shuffle(rand_ids)
                        df_se18 = build_se18_bracket(rand_ids)
                        save_se18(df_se18)
                        st.toast("🎲 18 人單敗淘汰賽（隨機抽籤）已產生！")
                        st.rerun()

                with col_se_btn2:
                    if st.button(
                        "📊 依預賽戰績排名（種子序）產生",
                        type="secondary",
                        use_container_width=True,
                    ):
                        (
                            _,
                            _,
                            _,
                            _,
                            _,
                            _,
                            q_s,
                            e_s,
                            a_s,
                            _,
                            _,
                            _,
                            _,
                        ) = calculate_swiss_cutoff_standings()
                        seeded_ids = q_s + a_s + e_s
                        df_se18 = build_se18_bracket(seeded_ids)
                        save_se18(df_se18)
                        st.toast("📊 18 人單敗淘汰賽（預賽種子序）已產生！")
                        st.rerun()

                with col_se_btn3:
                    confirm_se_reset = st.checkbox(
                        "確認重置單敗賽程", key="chk_se18_reset"
                    )
                    if st.button(
                        "🗑️ 清空單敗加賽紀錄",
                        type="secondary",
                        use_container_width=True,
                        disabled=not confirm_se_reset,
                    ):
                        save_se18(None)
                        st.toast("已清空單敗淘汰加賽紀錄！")
                        st.rerun()

        if df_se18 is None or df_se18.empty:
            st.info(
                "💡 請管理員點擊上方【🎲 隨機抽籤產生 18 人單敗表】或【📊 依預賽戰績排名（種子序）產生】即可開始加賽！"
            )
        else:
            for col in ["選手A", "選手B", "勝者", "敗者"]:
                df_se18[col] = (
                    pd.to_numeric(df_se18[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )

            idx_by_id = {
                str(df_se18.at[i, "match_id"]): i for i in df_se18.index
            }

            eliminated_ids = {
                int(r["敗者"])
                for _, r in df_se18.iterrows()
                if int(r["敗者"]) != 0 and r["match_id"] not in ["SF_1", "SF_2"]
            }
            alive_list = [
                f"{p}號 {se_name_map.get(p, '')}"
                for p in se_p_ids
                if p not in eliminated_ids
            ]
            done_cnt = sum(1 for w in df_se18["勝者"] if int(w) != 0)

            st.info(
                f"### 📍 加賽進度：已完成 {done_cnt} / {len(df_se18)} 場\n"
                f"* 🟢 **仍在爭冠／爭季軍行列 ({len(alive_list)} 人)**：{'、'.join(alive_list) if alive_list else '無'}"
            )

            se_updated = False

            # ----------------------------------------
            # 1. 總決賽與季軍賽榮譽區
            # ----------------------------------------
            st.subheader("👑 總決賽 & 季軍賽 (Finals)")
            col_f1, col_f3 = st.columns(2)
            with col_f1:
                se_updated |= render_se18_card(
                    df_se18,
                    idx_by_id["FINAL"],
                    "👑 冠軍賽 (Championship)",
                    is_admin,
                    se_name_map,
                )
            with col_f3:
                se_updated |= render_se18_card(
                    df_se18,
                    idx_by_id["THIRD"],
                    "🥉 季軍賽 (3rd Place)",
                    is_admin,
                    se_name_map,
                )

            fin_w = int(df_se18.at[idx_by_id["FINAL"], "勝者"])
            fin_l = int(df_se18.at[idx_by_id["FINAL"], "敗者"])
            thd_w = int(df_se18.at[idx_by_id["THIRD"], "勝者"])

            if fin_w != 0 and thd_w != 0:
                st.balloons()
                st.success(f"""
                ### 🎉 18人單敗淘汰加賽 最終前 3 強榮譽榜：
                * 🥇 **冠軍（BX-23 鳳凰飛翼）**：{fin_w}號 {se_name_map.get(fin_w, '')}
                * 🥈 **亞軍（UX-17 隕星龍騎士）**：{fin_l}號 {se_name_map.get(fin_l, '')}
                * 🥉 **季軍（BX-49 蒼龍突襲）**：{thd_w}號 {se_name_map.get(thd_w, '')}
                """)

            st.write("---")

            # ----------------------------------------
            # 2. 單敗淘汰賽程樹 (4 欄橫向展開)
            # ----------------------------------------
            st.subheader("⚔️ 單敗淘汰賽程樹")
            b_cols = st.columns(4)

            rounds_cfg = [
                ("1️⃣ 首輪資格戰 (搶16強)", ["R1_1", "R1_2"]),
                (
                    "2️⃣ 16強賽 (Round of 16)",
                    [
                        "R16_1",
                        "R16_2",
                        "R16_3",
                        "R16_4",
                        "R16_5",
                        "R16_6",
                        "R16_7",
                        "R16_8",
                    ],
                ),
                (
                    "3️⃣ 八強半準決賽 (QF)",
                    ["QF_1", "QF_2", "QF_3", "QF_4"],
                ),
                ("4️⃣ 四強準決賽 (SF)", ["SF_1", "SF_2"]),
            ]

            for col_i, (r_title, m_ids) in enumerate(rounds_cfg):
                with b_cols[col_i]:
                    st.markdown(f"##### **{r_title}**")
                    for m_i, mid in enumerate(m_ids, 1):
                        se_updated |= render_se18_card(
                            df_se18,
                            idx_by_id[mid],
                            f"{r_title.split(' ')[1]} #{m_i}",
                            is_admin,
                            se_name_map,
                        )

            if se_updated:
                df_se18 = sync_se18_progression(df_se18)
                save_se18(df_se18)
                st.rerun()
