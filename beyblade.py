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
DE18_FILE = "de18_matches.csv"  # 加賽：18人雙敗淘汰賽檔案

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
def load_de18() -> Optional[pd.DataFrame]:
    if os.path.exists(DE18_FILE):
        df = pd.read_csv(DE18_FILE, dtype=str).fillna("")
        for col in ["選手A", "選手B", "勝者", "敗者"]:
            if col in df.columns:
                df[col] = (
                    pd.to_numeric(df[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )
            else:
                df[col] = 0
        for col in ["match_id", "bracket", "round_name", "p1_label", "p2_label"]:
            if col in df.columns:
                df[col] = df[col].astype(str)
            else:
                df[col] = ""
        return df
    return None


def save_de18(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(DE18_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(DE18_FILE):
        os.remove(DE18_FILE)
    st.cache_data.clear()


df_reg = load_registrations()
df_swiss = load_swiss_matches()
df_playin = load_playin()
df_finals = load_finals()
df_de18 = load_de18()

player_map = (
    dict(zip(df_reg["編號"], df_reg["選手名稱"])) if not df_reg.empty else {}
)


# ==========================================
# 3. 計算邏輯 (瑞士輪 + 抗快分 + 比分得失分 + 輪空保底)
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
                played_pairs.add(tuple(sorted([p1, p2])))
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

    sort_key = lambda x: (
        wins[x],
        -losses[x],
        buchholz[x],
        point_diff[x],
        scores_for[x],
    )

    qualified.sort(key=sort_key, reverse=True)
    active.sort(key=sort_key, reverse=True)
    eliminated.sort(key=sort_key, reverse=True)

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
# 4. 18人雙敗淘汰賽 (加賽) 賽程引擎
# ==========================================
def build_de18_bracket(seeded_ids: List[int]) -> pd.DataFrame:
    """建立 18 人完整雙敗淘汰賽賽程表 (勝部 17 場 + 敗部 16 場 + 總決賽 1~2 場)"""
    s = {i + 1: int(seeded_ids[i]) for i in range(18)}

    rows = [
        # --- 勝部 R1 (2 場：第 15~18 種子搶進 16 強) ---
        {
            "match_id": "W_R1_1",
            "bracket": "勝部",
            "round_name": "勝部 R1 (資格戰)",
            "p1_label": "種子16",
            "p2_label": "種子17",
            "選手A": s[16],
            "選手B": s[17],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R1_2",
            "bracket": "勝部",
            "round_name": "勝部 R1 (資格戰)",
            "p1_label": "種子15",
            "p2_label": "種子18",
            "選手A": s[15],
            "選手B": s[18],
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 R2 (8 場：勝部 16 強) ---
        {
            "match_id": "W_R2_1",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子1",
            "p2_label": "勝部R1-1 勝者",
            "選手A": s[1],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_2",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子8",
            "p2_label": "種子9",
            "選手A": s[8],
            "選手B": s[9],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_3",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子4",
            "p2_label": "種子13",
            "選手A": s[4],
            "選手B": s[13],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_4",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子5",
            "p2_label": "種子12",
            "選手A": s[5],
            "選手B": s[12],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_5",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子2",
            "p2_label": "勝部R1-2 勝者",
            "選手A": s[2],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_6",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子7",
            "p2_label": "種子10",
            "選手A": s[7],
            "選手B": s[10],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_7",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子3",
            "p2_label": "種子14",
            "選手A": s[3],
            "選手B": s[14],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R2_8",
            "bracket": "勝部",
            "round_name": "勝部 R2 (16強)",
            "p1_label": "種子6",
            "p2_label": "種子11",
            "選手A": s[6],
            "選手B": s[11],
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 R3 (4 場：勝部八強) ---
        {
            "match_id": "W_R3_1",
            "bracket": "勝部",
            "round_name": "勝部 R3 (八強)",
            "p1_label": "勝部R2-1 勝者",
            "p2_label": "勝部R2-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R3_2",
            "bracket": "勝部",
            "round_name": "勝部 R3 (八強)",
            "p1_label": "勝部R2-3 勝者",
            "p2_label": "勝部R2-4 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R3_3",
            "bracket": "勝部",
            "round_name": "勝部 R3 (八強)",
            "p1_label": "勝部R2-5 勝者",
            "p2_label": "勝部R2-6 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R3_4",
            "bracket": "勝部",
            "round_name": "勝部 R3 (八強)",
            "p1_label": "勝部R2-7 勝者",
            "p2_label": "勝部R2-8 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 SF (2 場：勝部四強) ---
        {
            "match_id": "W_SF_1",
            "bracket": "勝部",
            "round_name": "勝部四強",
            "p1_label": "勝部R3-1 勝者",
            "p2_label": "勝部R3-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_SF_2",
            "bracket": "勝部",
            "round_name": "勝部四強",
            "p1_label": "勝部R3-3 勝者",
            "p2_label": "勝部R3-4 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 Final (1 場：勝部冠軍賽) ---
        {
            "match_id": "W_Final",
            "bracket": "勝部",
            "round_name": "勝部冠軍賽",
            "p1_label": "勝部四強1 勝者",
            "p2_label": "勝部四強2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R1 (2 場：勝部R1敗者 vs 勝部R2敗者) ---
        {
            "match_id": "L_R1_1",
            "bracket": "敗部",
            "round_name": "敗部 R1",
            "p1_label": "勝部R1-1 敗者",
            "p2_label": "勝部R2-8 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R1_2",
            "bracket": "敗部",
            "round_name": "敗部 R1",
            "p1_label": "勝部R1-2 敗者",
            "p2_label": "勝部R2-4 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R2 (4 場：16強落敗區) ---
        {
            "match_id": "L_R2_1",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "勝部R2-1 敗者",
            "p2_label": "勝部R2-2 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R2_2",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "勝部R2-3 敗者",
            "p2_label": "敗部R1-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R2_3",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "勝部R2-5 敗者",
            "p2_label": "勝部R2-6 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R2_4",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "勝部R2-7 敗者",
            "p2_label": "敗部R1-1 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R3 (4 場：迎戰勝部八強敗者) ---
        {
            "match_id": "L_R3_1",
            "bracket": "敗部",
            "round_name": "敗部 R3",
            "p1_label": "敗部R2-1 勝者",
            "p2_label": "勝部R3-4 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R3_2",
            "bracket": "敗部",
            "round_name": "敗部 R3",
            "p1_label": "敗部R2-2 勝者",
            "p2_label": "勝部R3-3 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R3_3",
            "bracket": "敗部",
            "round_name": "敗部 R3",
            "p1_label": "敗部R2-3 勝者",
            "p2_label": "勝部R3-2 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R3_4",
            "bracket": "敗部",
            "round_name": "敗部 R3",
            "p1_label": "敗部R2-4 勝者",
            "p2_label": "勝部R3-1 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R4 (2 場) ---
        {
            "match_id": "L_R4_1",
            "bracket": "敗部",
            "round_name": "敗部 R4",
            "p1_label": "敗部R3-1 勝者",
            "p2_label": "敗部R3-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R4_2",
            "bracket": "敗部",
            "round_name": "敗部 R4",
            "p1_label": "敗部R3-3 勝者",
            "p2_label": "敗部R3-4 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R5 (2 場：敗部八強，迎戰勝部四強敗者) ---
        {
            "match_id": "L_R5_1",
            "bracket": "敗部",
            "round_name": "敗部 R5 (八強)",
            "p1_label": "敗部R4-1 勝者",
            "p2_label": "勝部四強2 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R5_2",
            "bracket": "敗部",
            "round_name": "敗部 R5 (八強)",
            "p1_label": "敗部R4-2 勝者",
            "p2_label": "勝部四強1 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 SF (1 場：敗部四強) ---
        {
            "match_id": "L_SF",
            "bracket": "敗部",
            "round_name": "敗部四強",
            "p1_label": "敗部R5-1 勝者",
            "p2_label": "敗部R5-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 Final (1 場：敗部冠軍賽，迎戰勝部冠軍賽敗者) ---
        {
            "match_id": "L_Final",
            "bracket": "敗部",
            "round_name": "敗部冠軍賽",
            "p1_label": "敗部四強 勝者",
            "p2_label": "勝部冠軍賽 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 總決賽 (1~2 場) ---
        {
            "match_id": "GF_1",
            "bracket": "總決賽",
            "round_name": "總決賽 第1戰",
            "p1_label": "勝部冠軍 (0敗)",
            "p2_label": "敗部冠軍 (1敗)",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "GF_2",
            "bracket": "總決賽",
            "round_name": "總決賽 Reset 加賽",
            "p1_label": "勝部冠軍 (1敗)",
            "p2_label": "敗部冠軍 (1敗)",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
    ]
    return pd.DataFrame(rows)


def sync_de18_progression(df: pd.DataFrame) -> pd.DataFrame:
    """依賽程拓撲順序自動推進勝者與敗者，修改上游時自動清除失效的下游結果"""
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

    # 1. 勝部 R1 -> 勝部 R2 (W_R2_1 & W_R2_5)
    w_r1_1, l_r1_1 = wl("W_R1_1")
    w_r1_2, l_r1_2 = wl("W_R1_2")
    assign("W_R2_1", int(df.at[idx_map["W_R2_1"], "選手A"]), w_r1_1)
    assign("W_R2_5", int(df.at[idx_map["W_R2_5"], "選手A"]), w_r1_2)

    # 2. 勝部 R2 -> 勝部 R3
    w_r2_1, l_r2_1 = wl("W_R2_1")
    w_r2_2, l_r2_2 = wl("W_R2_2")
    w_r2_3, l_r2_3 = wl("W_R2_3")
    w_r2_4, l_r2_4 = wl("W_R2_4")
    w_r2_5, l_r2_5 = wl("W_R2_5")
    w_r2_6, l_r2_6 = wl("W_R2_6")
    w_r2_7, l_r2_7 = wl("W_R2_7")
    w_r2_8, l_r2_8 = wl("W_R2_8")

    assign("W_R3_1", w_r2_1, w_r2_2)
    assign("W_R3_2", w_r2_3, w_r2_4)
    assign("W_R3_3", w_r2_5, w_r2_6)
    assign("W_R3_4", w_r2_7, w_r2_8)

    # 3. 勝部 R3 -> 勝部 SF
    w_r3_1, l_r3_1 = wl("W_R3_1")
    w_r3_2, l_r3_2 = wl("W_R3_2")
    w_r3_3, l_r3_3 = wl("W_R3_3")
    w_r3_4, l_r3_4 = wl("W_R3_4")

    assign("W_SF_1", w_r3_1, w_r3_2)
    assign("W_SF_2", w_r3_3, w_r3_4)

    # 4. 勝部 SF -> 勝部 Final
    w_sf_1, l_sf_1 = wl("W_SF_1")
    w_sf_2, l_sf_2 = wl("W_SF_2")
    assign("W_Final", w_sf_1, w_sf_2)

    # 5. 勝部 Final
    w_fin, l_fin = wl("W_Final")

    # 6. 敗部 R1 -> 敗部 R2 -> 敗部 R3 -> 敗部 R4 -> 敗部 R5 -> 敗部 SF -> 敗部 Final
    assign("L_R1_1", l_r1_1, l_r2_8)
    assign("L_R1_2", l_r1_2, l_r2_4)

    w_lr1_1, _ = wl("L_R1_1")
    w_lr1_2, _ = wl("L_R1_2")

    assign("L_R2_1", l_r2_1, l_r2_2)
    assign("L_R2_2", l_r2_3, w_lr1_2)
    assign("L_R2_3", l_r2_5, l_r2_6)
    assign("L_R2_4", l_r2_7, w_lr1_1)

    w_lr2_1, _ = wl("L_R2_1")
    w_lr2_2, _ = wl("L_R2_2")
    w_lr2_3, _ = wl("L_R2_3")
    w_lr2_4, _ = wl("L_R2_4")

    assign("L_R3_1", w_lr2_1, l_r3_4)
    assign("L_R3_2", w_lr2_2, l_r3_3)
    assign("L_R3_3", w_lr2_3, l_r3_2)
    assign("L_R3_4", w_lr2_4, l_r3_1)

    w_lr3_1, _ = wl("L_R3_1")
    w_lr3_2, _ = wl("L_R3_2")
    w_lr3_3, _ = wl("L_R3_3")
    w_lr3_4, _ = wl("L_R3_4")

    assign("L_R4_1", w_lr3_1, w_lr3_2)
    assign("L_R4_2", w_lr3_3, w_lr3_4)

    w_lr4_1, _ = wl("L_R4_1")
    w_lr4_2, _ = wl("L_R4_2")

    assign("L_R5_1", w_lr4_1, l_sf_2)
    assign("L_R5_2", w_lr4_2, l_sf_1)

    w_lr5_1, _ = wl("L_R5_1")
    w_lr5_2, _ = wl("L_R5_2")

    assign("L_SF", w_lr5_1, w_lr5_2)
    w_lsf, _ = wl("L_SF")

    assign("L_Final", w_lsf, l_fin)
    w_lfin, _ = wl("L_Final")

    # 7. 總決賽 & Bracket Reset
    assign("GF_1", w_fin, w_lfin)
    gf1_w, _ = wl("GF_1")
    if gf1_w != 0 and gf1_w == w_lfin:
        assign("GF_2", w_fin, w_lfin)
    else:
        assign("GF_2", 0, 0)

    return df


def render_de18_card(
    df: pd.DataFrame,
    row_idx: int,
    title: str,
    is_admin: bool,
    player_name_lookup: Dict[int, str],
) -> bool:
    """渲染雙敗淘汰單場對戰卡片，若有修改回傳 True"""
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
                key=f"de18_sel_{mid}",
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

tab1, tab2, tab_tree, tab3, tab4, tab5, tab_de18 = st.tabs([
    "📝 選手報名與抽籤",
    "⚔️ 預賽：瑞士輪控制台 (比分登記)",
    "🗺️ 瑞士輪對戰樹 (Swiss Flowchart)",
    "🗓️ 預賽對戰紀錄",
    "🏆 決賽 & 18人外卡附加賽",
    "📊 即時戰績榜 (含得失分與抗快分)",
    "🔥 加賽：18人雙敗淘汰賽",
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
                    save_de18(None)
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

# --- Tab 5: 決賽 & 18人外卡賽 (原汁原味保留不動) ---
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
    ) = calculate_swiss_cutoff_standings()

    if len(qualified) < 8:
        st.warning(
            f"⏳ 預賽尚未篩選出至少 8 位 3 勝選手（目前已有 {len(qualified)} 位 3 勝）"
        )
    else:
        st.success(f"🎉 預賽已有 {len(qualified)} 位選手取得 3 勝！")

        final_8_players = []

        if len(qualified) == 8:
            final_8_players = qualified.copy()
            st.info("💡 剛好 8 人 3 勝晉級，無需進行外卡賽，直通八強！")
        elif len(qualified) >= 9:
            top_7 = qualified[:7]
            p8 = qualified[7]
            p9 = qualified[8]

            st.write("### ⚔️ 第一階段：18人外卡生死戰 (Play-In Match)")
            st.markdown(
                "* 🏆 **前 1~7 名 (保送八強)**："
                + "、".join([
                    f"**{p}號 {player_map.get(p,'')}**" for p in top_7
                ])
                + f"""
            * ⚔️ **第 8 名 🆚 第 9 名 (爭奪最後 1 張八強門票)**：
              * **外卡生死戰**：{p8}號 {player_map.get(p8,'')} (差:{point_diff[p8]:+d}) 🆚 {p9}號 {player_map.get(p9,'')} (差:{point_diff[p9]:+d})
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
                    ### 🎉 第五屆 三重盃 最終前 4 強榮譽榜：
                    * 🥇 **冠軍**：{champion}
                    * 🥈 **亞軍**：{runner_up}
                    * 🥉 **季軍**：{third_place}
                    * 🏅 **殿軍**：{fourth_place}
                    """)
        else:
            st.info("⏳ 請先完成外卡戰以判定最終 8 強名單！")

# --- Tab 6: 戰績榜 (含得失分) ---
with tab5:
    st.header("📊 即時戰績榜 (依 勝 ➔ 敗 ➔ 抗快 ➔ 得失分 排序)")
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
        ) = calculate_swiss_cutoff_standings()

        total_p = len(df_reg) if not df_reg.empty else 18
        p_ids = (
            [int(p) for p in df_reg["編號"] if p != 0]
            if not df_reg.empty and (df_reg["編號"] != 0).any()
            else list(range(1, total_p + 1))
        )

        all_p_sorted = sorted(
            p_ids,
            key=lambda x: (
                wins[x],
                -losses[x],
                buchholz[x],
                point_diff[x],
                scores_for[x],
            ),
            reverse=True,
        )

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

# --- Tab 7: 加賽：18人雙敗淘汰賽 ---
with tab_de18:
    st.header("🔥 加賽：18人雙敗淘汰賽 (Double Elimination)")
    st.caption(
        "主賽事結束後加碼賽制：全體 18 位選手皆有兩次機會，累積 2 敗淘汰！"
    )

    if len(df_reg) < 18:
        st.warning(
            f"⏳ 請先在【📝 選手報名與抽籤】湊滿 18 位選手（目前 {len(df_reg)} / 18 人）即可開啟 18 人雙敗淘汰賽！"
        )
    else:
        # 確保有可用編號與名稱對照（若尚未執行主賽事抽籤，暫以報名順序 1~18 號對應）
        if (df_reg["編號"] != 0).all():
            de_p_ids = [int(p) for p in df_reg["編號"].tolist()]
            de_name_map = dict(zip(df_reg["編號"], df_reg["選手名稱"]))
        else:
            de_p_ids = list(range(1, 19))
            de_name_map = {
                i + 1: str(df_reg.iloc[i]["選手名稱"]) for i in range(18)
            }

        # 管理員控制列：產生 / 重置 18 人雙敗對戰表
        if is_admin:
            with st.container(border=True):
                st.markdown("#### 🛠️ 加賽賽程管理")
                col_de_btn1, col_de_btn2, col_de_btn3 = st.columns(3)

                with col_de_btn1:
                    if st.button(
                        "🎲 隨機抽籤產生 18 人雙敗表",
                        type="primary",
                        use_container_width=True,
                    ):
                        rand_ids = de_p_ids.copy()
                        random.shuffle(rand_ids)
                        df_de18 = build_de18_bracket(rand_ids)
                        save_de18(df_de18)
                        st.toast("🎲 18 人雙敗淘汰賽（隨機抽籤）已產生！")
                        st.rerun()

                with col_de_btn2:
                    if st.button(
                        "📊 依預賽戰績排名（種子序）產生",
                        type="secondary",
                        use_container_width=True,
                    ):
                        (
                            w_s,
                            l_s,
                            b_s,
                            pd_s,
                            sf_s,
                            _,
                            _,
                            _,
                            _,
                            _,
                            _,
                        ) = calculate_swiss_cutoff_standings()
                        seeded_ids = sorted(
                            de_p_ids,
                            key=lambda x: (
                                w_s.get(x, 0),
                                -l_s.get(x, 0),
                                b_s.get(x, 0),
                                pd_s.get(x, 0),
                                sf_s.get(x, 0),
                            ),
                            reverse=True,
                        )
                        df_de18 = build_de18_bracket(seeded_ids)
                        save_de18(df_de18)
                        st.toast("📊 18 人雙敗淘汰賽（預賽種子序）已產生！")
                        st.rerun()

                with col_de_btn3:
                    confirm_de_reset = st.checkbox(
                        "確認重置雙敗賽程", key="chk_de18_reset"
                    )
                    if st.button(
                        "🗑️ 清空雙敗加賽紀錄",
                        type="secondary",
                        use_container_width=True,
                        disabled=not confirm_de_reset,
                    ):
                        save_de18(None)
                        st.toast("已清空雙敗淘汰加賽紀錄！")
                        st.rerun()

        if df_de18 is None or df_de18.empty:
            st.info(
                "💡 請管理員點擊上方【🎲 隨機抽籤產生 18 人雙敗表】或【📊 依預賽戰績排名（種子序）產生】即可開始加賽！"
            )
        else:
            # 確保資料類型正確
            for col in ["選手A", "選手B", "勝者", "敗者"]:
                df_de18[col] = (
                    pd.to_numeric(df_de18[col], errors="coerce")
                    .fillna(0)
                    .astype(int)
                )

            idx_by_id = {
                str(df_de18.at[i, "match_id"]): i for i in df_de18.index
            }

            # 統計選手敗場狀態
            de_losses = {pid: 0 for pid in de_p_ids}
            for _, r in df_de18.iterrows():
                lid = int(r["敗者"])
                if lid in de_losses:
                    de_losses[lid] += 1

            alive_0 = [
                f"{p}號 {de_name_map.get(p, '')}"
                for p in de_p_ids
                if de_losses[p] == 0
            ]
            alive_1 = [
                f"{p}號 {de_name_map.get(p, '')}"
                for p in de_p_ids
                if de_losses[p] == 1
            ]
            elim_2 = [
                f"{p}號 {de_name_map.get(p, '')}"
                for p in de_p_ids
                if de_losses[p] >= 2
            ]

            core_matches = df_de18[df_de18["match_id"] != "GF_2"]
            done_cnt = sum(1 for w in core_matches["勝者"] if int(w) != 0)

            st.info(
                f"### 📍 加賽進度：已完成 {done_cnt} / {len(core_matches)} 場\n"
                f"* 🟢 **勝部存活（0 敗｜{len(alive_0)} 人）**：{'、'.join(alive_0) if alive_0 else '無'}\n"
                f"* 🟡 **敗部存活（1 敗｜{len(alive_1)} 人）**：{'、'.join(alive_1) if alive_1 else '無'}\n"
                f"* ❌ **已淘汰（2 敗｜{len(elim_2)} 人）**：{'、'.join(elim_2) if elim_2 else '無'}"
            )

            de_updated = False

            # ----------------------------------------
            # 1. 總決賽專區 (Grand Final)
            # ----------------------------------------
            st.subheader("👑 總決賽 (Grand Final)")
            gf1_idx = idx_by_id["GF_1"]
            gf2_idx = idx_by_id["GF_2"]
            gf1_pa = int(df_de18.at[gf1_idx, "選手A"])
            gf1_pb = int(df_de18.at[gf1_idx, "選手B"])
            gf1_w = int(df_de18.at[gf1_idx, "勝者"])

            need_reset = gf1_w != 0 and gf1_w == gf1_pb

            if need_reset:
                col_gf1, col_gf2 = st.columns(2)
                with col_gf1:
                    de_updated |= render_de18_card(
                        df_de18,
                        gf1_idx,
                        "總決賽 第1戰（敗部冠軍勝出 ➔ 觸發加賽！）",
                        is_admin,
                        de_name_map,
                    )
                with col_gf2:
                    de_updated |= render_de18_card(
                        df_de18,
                        gf2_idx,
                        "🔥 總決賽 Reset 加賽（雙方皆 1 敗，一戰定生死）",
                        is_admin,
                        de_name_map,
                    )
            else:
                col_gf1, _ = st.columns([1, 1])
                with col_gf1:
                    de_updated |= render_de18_card(
                        df_de18,
                        gf1_idx,
                        "總決賽 第1戰（勝部冠軍贏即奪冠；敗部冠軍贏則進入加賽）",
                        is_admin,
                        de_name_map,
                    )

            # 檢查雙敗加賽前 4 名是否出爐
            gf2_w = int(df_de18.at[gf2_idx, "勝者"])
            de_champ = 0
            de_runner = 0
            if gf1_w != 0 and gf1_w == gf1_pa:
                de_champ = gf1_w
                de_runner = int(df_de18.at[gf1_idx, "敗者"])
            elif need_reset and gf2_w != 0:
                de_champ = gf2_w
                de_runner = int(df_de18.at[gf2_idx, "敗者"])

            if de_champ != 0:
                de_3rd = int(df_de18.at[idx_by_id["L_Final"], "敗者"])
                de_4th = int(df_de18.at[idx_by_id["L_SF"], "敗者"])
                st.balloons()
                st.success(f"""
                ### 🎉 18人雙敗淘汰加賽 最終前 4 強榮譽榜：
                * 🥇 **冠軍**：{de_champ}號 {de_name_map.get(de_champ, '')}
                * 🥈 **亞軍**：{de_runner}號 {de_name_map.get(de_runner, '')}
                * 🥉 **季軍**：{de_3rd}號 {de_name_map.get(de_3rd, '')}
                * 🏅 **殿軍**：{de_4th}號 {de_name_map.get(de_4th, '')}
                """)

            st.write("---")

            # ----------------------------------------
            # 2. 勝部賽程樹 (Winners Bracket)
            # ----------------------------------------
            st.subheader("🔵 勝部賽程 (Winners Bracket｜0 敗區)")
            w_cols = st.columns(5)

            w_rounds = [
                ("勝部 R1 (資格戰)", ["W_R1_1", "W_R1_2"]),
                (
                    "勝部 R2 (16強)",
                    [
                        "W_R2_1",
                        "W_R2_2",
                        "W_R2_3",
                        "W_R2_4",
                        "W_R2_5",
                        "W_R2_6",
                        "W_R2_7",
                        "W_R2_8",
                    ],
                ),
                (
                    "勝部 R3 (八強)",
                    ["W_R3_1", "W_R3_2", "W_R3_3", "W_R3_4"],
                ),
                ("勝部四強", ["W_SF_1", "W_SF_2"]),
                ("勝部冠軍賽", ["W_Final"]),
            ]

            for col_i, (r_title, m_ids) in enumerate(w_rounds):
                with w_cols[col_i]:
                    st.markdown(f"##### **{r_title}**")
                    for m_i, mid in enumerate(m_ids, 1):
                        card_title = (
                            f"{r_title} #{m_i}" if len(m_ids) > 1 else r_title
                        )
                        de_updated |= render_de18_card(
                            df_de18,
                            idx_by_id[mid],
                            card_title,
                            is_admin,
                            de_name_map,
                        )

            st.write("---")

            # ----------------------------------------
            # 3. 敗部賽程樹 (Losers Bracket)
            # ----------------------------------------
            st.subheader("🔴 敗部賽程 (Losers Bracket｜1 敗區，再敗淘汰)")
            l_row1_cols = st.columns(4)
            l_rounds_row1 = [
                ("敗部 R1", ["L_R1_1", "L_R1_2"]),
                ("敗部 R2", ["L_R2_1", "L_R2_2", "L_R2_3", "L_R2_4"]),
                ("敗部 R3", ["L_R3_1", "L_R3_2", "L_R3_3", "L_R3_4"]),
                ("敗部 R4", ["L_R4_1", "L_R4_2"]),
            ]

            for col_i, (r_title, m_ids) in enumerate(l_rounds_row1):
                with l_row1_cols[col_i]:
                    st.markdown(f"##### **{r_title}**")
                    for m_i, mid in enumerate(m_ids, 1):
                        de_updated |= render_de18_card(
                            df_de18,
                            idx_by_id[mid],
                            f"{r_title} #{m_i}",
                            is_admin,
                            de_name_map,
                        )

            st.write("")
            l_row2_cols = st.columns(3)
            l_rounds_row2 = [
                ("敗部 R5 (八強)", ["L_R5_1", "L_R5_2"]),
                ("敗部四強", ["L_SF"]),
                ("敗部冠軍賽", ["L_Final"]),
            ]

            for col_i, (r_title, m_ids) in enumerate(l_rounds_row2):
                with l_row2_cols[col_i]:
                    st.markdown(f"##### **{r_title}**")
                    for m_i, mid in enumerate(m_ids, 1):
                        card_title = (
                            f"{r_title} #{m_i}" if len(m_ids) > 1 else r_title
                        )
                        de_updated |= render_de18_card(
                            df_de18,
                            idx_by_id[mid],
                            card_title,
                            is_admin,
                            de_name_map,
                        )

            if de_updated:
                df_de18 = sync_de18_progression(df_de18)
                save_de18(df_de18)
                st.rerun()
