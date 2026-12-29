import os
import random
from typing import Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st

# ==========================================
# 1. 基礎設定與檔案路徑
# ==========================================
st.set_page_config(
    page_title="戰鬥陀螺 11人雙敗淘汰賽", page_icon="💥", layout="wide"
)

REG_FILE = "players_de11.csv"  # 選手報名名單 (上限 11 人，與 18 人賽制獨立)
DE11_FILE = "de11_matches.csv"  # 11 人雙敗淘汰賽程檔案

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
def load_de11() -> Optional[pd.DataFrame]:
    if os.path.exists(DE11_FILE):
        df = pd.read_csv(DE11_FILE, dtype=str).fillna("")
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


def save_de11(df: Optional[pd.DataFrame]) -> None:
    if df is not None:
        df.to_csv(DE11_FILE, index=False, encoding="utf-8-sig")
    elif os.path.exists(DE11_FILE):
        os.remove(DE11_FILE)
    st.cache_data.clear()


# ==========================================
# 3. 11人雙敗淘汰賽程引擎 (勝部10場 + 敗部9場 + 季殿軍加賽1場 + 總決賽1~2場)
# ==========================================
def build_de11_bracket(seeded_ids: List[int]) -> pd.DataFrame:
    """建立 11 人標準雙敗淘汰賽程表（含季殿軍加賽，Seeds 1~5 首輪輪空，Seeds 6~11 打勝部 R1）"""
    s = {i + 1: int(seeded_ids[i]) for i in range(11)}

    rows = [
        # --- 勝部 R1 (3 場：種子 6~11 搶進勝部八強) ---
        {
            "match_id": "W_R1_1",
            "bracket": "勝部",
            "round_name": "勝部 R1 (資格戰)",
            "p1_label": "種子8",
            "p2_label": "種子9",
            "選手A": s[8],
            "選手B": s[9],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R1_2",
            "bracket": "勝部",
            "round_name": "勝部 R1 (資格戰)",
            "p1_label": "種子7",
            "p2_label": "種子10",
            "選手A": s[7],
            "選手B": s[10],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_R1_3",
            "bracket": "勝部",
            "round_name": "勝部 R1 (資格戰)",
            "p1_label": "種子6",
            "p2_label": "種子11",
            "選手A": s[6],
            "選手B": s[11],
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 QF (4 場：勝部八強) ---
        {
            "match_id": "W_QF_1",
            "bracket": "勝部",
            "round_name": "勝部八強",
            "p1_label": "種子1 (首輪輪空)",
            "p2_label": "勝部R1-1 勝者",
            "選手A": s[1],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_QF_2",
            "bracket": "勝部",
            "round_name": "勝部八強",
            "p1_label": "種子4 (首輪輪空)",
            "p2_label": "種子5 (首輪輪空)",
            "選手A": s[4],
            "選手B": s[5],
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_QF_3",
            "bracket": "勝部",
            "round_name": "勝部八強",
            "p1_label": "種子2 (首輪輪空)",
            "p2_label": "勝部R1-2 勝者",
            "選手A": s[2],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_QF_4",
            "bracket": "勝部",
            "round_name": "勝部八強",
            "p1_label": "種子3 (首輪輪空)",
            "p2_label": "勝部R1-3 勝者",
            "選手A": s[3],
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 勝部 SF (2 場：勝部四強) ---
        {
            "match_id": "W_SF_1",
            "bracket": "勝部",
            "round_name": "勝部四強",
            "p1_label": "勝部八強#1 勝者",
            "p2_label": "勝部八強#2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "W_SF_2",
            "bracket": "勝部",
            "round_name": "勝部四強",
            "p1_label": "勝部八強#3 勝者",
            "p2_label": "勝部八強#4 勝者",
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
            "p1_label": "勝部四強#1 勝者",
            "p2_label": "勝部四強#2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R1 (3 場：勝部R1敗者 vs 勝部八強敗者；勝部八強#1敗者輪空直進敗部R2) ---
        {
            "match_id": "L_R1_1",
            "bracket": "敗部",
            "round_name": "敗部 R1",
            "p1_label": "勝部R1-1 敗者",
            "p2_label": "勝部八強#2 敗者",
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
            "p2_label": "勝部八強#4 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R1_3",
            "bracket": "敗部",
            "round_name": "敗部 R1",
            "p1_label": "勝部R1-3 敗者",
            "p2_label": "勝部八強#3 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R2 (2 場) ---
        {
            "match_id": "L_R2_1",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "勝部八強#1 敗者 (R1輪空)",
            "p2_label": "敗部R1-1 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R2_2",
            "bracket": "敗部",
            "round_name": "敗部 R2",
            "p1_label": "敗部R1-2 勝者",
            "p2_label": "敗部R1-3 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 R3 (2 場：六強戰，上下半區交叉避免重戰) ---
        {
            "match_id": "L_R3_1",
            "bracket": "敗部",
            "round_name": "敗部 R3 (六強)",
            "p1_label": "敗部R2-1 勝者",
            "p2_label": "勝部四強#2 敗者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        {
            "match_id": "L_R3_2",
            "bracket": "敗部",
            "round_name": "敗部 R3 (六強)",
            "p1_label": "敗部R2-2 勝者",
            "p2_label": "勝部四強#1 敗者",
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
            "p1_label": "敗部R3-1 勝者",
            "p2_label": "敗部R3-2 勝者",
            "選手A": 0,
            "選手B": 0,
            "勝者": 0,
            "敗者": 0,
        },
        # --- 敗部 Final (1 場：敗部冠軍賽) ---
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
        # --- 季殿軍加賽 (1 場：敗部冠軍賽敗者 vs 敗部四強敗者) ---
        {
            "match_id": "THIRD",
            "bracket": "季軍加賽",
            "round_name": "季殿軍加賽",
            "p1_label": "敗部冠軍賽 敗者",
            "p2_label": "敗部四強 敗者",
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


def sync_de11_progression(df: pd.DataFrame) -> pd.DataFrame:
    """依拓撲順序自動推進勝者與敗者，修改上游勝負時自動清除失效下游"""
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

    # 1. 勝部 R1 -> 勝部 QF
    w_r1_1, l_r1_1 = wl("W_R1_1")
    w_r1_2, l_r1_2 = wl("W_R1_2")
    w_r1_3, l_r1_3 = wl("W_R1_3")

    assign("W_QF_1", int(df.at[idx_map["W_QF_1"], "選手A"]), w_r1_1)
    assign("W_QF_3", int(df.at[idx_map["W_QF_3"], "選手A"]), w_r1_2)
    assign("W_QF_4", int(df.at[idx_map["W_QF_4"], "選手A"]), w_r1_3)

    # 2. 勝部 QF -> 勝部 SF
    w_qf1, l_qf1 = wl("W_QF_1")
    w_qf2, l_qf2 = wl("W_QF_2")
    w_qf3, l_qf3 = wl("W_QF_3")
    w_qf4, l_qf4 = wl("W_QF_4")

    assign("W_SF_1", w_qf1, w_qf2)
    assign("W_SF_2", w_qf3, w_qf4)

    # 3. 勝部 SF -> 勝部 Final
    w_sf1, l_sf1 = wl("W_SF_1")
    w_sf2, l_sf2 = wl("W_SF_2")

    assign("W_Final", w_sf1, w_sf2)
    w_fin, l_fin = wl("W_Final")

    # 4. 敗部 R1 (避開同組初輪重戰)
    assign("L_R1_1", l_r1_1, l_qf2)
    assign("L_R1_2", l_r1_2, l_qf4)
    assign("L_R1_3", l_r1_3, l_qf3)

    w_lr1_1, _ = wl("L_R1_1")
    w_lr1_2, _ = wl("L_R1_2")
    w_lr1_3, _ = wl("L_R1_3")

    # 5. 敗部 R2 (W_QF_1 敗者輪空直進敗部 R2)
    assign("L_R2_1", l_qf1, w_lr1_1)
    assign("L_R2_2", w_lr1_2, w_lr1_3)

    w_lr2_1, _ = wl("L_R2_1")
    w_lr2_2, _ = wl("L_R2_2")

    # 6. 敗部 R3 (上下半區交叉，完全避免與勝部四強敗者重戰)
    assign("L_R3_1", w_lr2_1, l_sf2)
    assign("L_R3_2", w_lr2_2, l_sf1)

    w_lr3_1, _ = wl("L_R3_1")
    w_lr3_2, _ = wl("L_R3_2")

    # 7. 敗部 SF -> 敗部 Final
    assign("L_SF", w_lr3_1, w_lr3_2)
    w_lsf, l_lsf = wl("L_SF")

    assign("L_Final", w_lsf, l_fin)
    w_lfin, l_lfin = wl("L_Final")

    # 7.5 季殿軍加賽 (敗部冠軍賽敗者 vs 敗部四強敗者)
    if "THIRD" in idx_map:
        assign("THIRD", l_lfin, l_lsf)

    # 8. 總決賽 & Bracket Reset
    assign("GF_1", w_fin, w_lfin)
    gf1_w, _ = wl("GF_1")
    if gf1_w != 0 and w_lfin != 0 and gf1_w == w_lfin:
        assign("GF_2", w_fin, w_lfin)
    else:
        assign("GF_2", 0, 0)

    return df


def ensure_third_match(df: Optional[pd.DataFrame]) -> Optional[pd.DataFrame]:
    """相容舊版 de11_matches.csv：若缺少 THIRD 場次，自動補上並同步帶入對戰選手"""
    if df is None or df.empty:
        return df
    if "THIRD" not in df["match_id"].astype(str).values:
        third_row = pd.DataFrame([
            {
                "match_id": "THIRD",
                "bracket": "季軍加賽",
                "round_name": "季殿軍加賽",
                "p1_label": "敗部冠軍賽 敗者",
                "p2_label": "敗部四強 敗者",
                "選手A": 0,
                "選手B": 0,
                "勝者": 0,
                "敗者": 0,
            }
        ])
        gf_mask = df["match_id"].astype(str).isin(["GF_1", "GF_2"])
        df = pd.concat(
            [df[~gf_mask], third_row, df[gf_mask]], ignore_index=True
        )
        df = sync_de11_progression(df)
        save_de11(df)
    return df


def render_de11_card(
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
                key=f"de11_sel_{mid}",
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


# 載入資料並自動補齊舊檔缺少的季殿軍加賽
df_reg = load_registrations()
df_de11 = ensure_third_match(load_de11())
bracket_started = df_de11 is not None and not df_de11.empty

player_map: Dict[int, str] = (
    dict(zip(df_reg["編號"], df_reg["選手名稱"])) if not df_reg.empty else {}
)


# ==========================================
# 4. 側邊欄與管理員驗證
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
# 5. 主頁面
# ==========================================
st.title("💥 戰鬥陀螺 11人雙敗淘汰賽")
st.caption(
    "限額 11 人｜種子 1～5 號首輪輪空，種子 6～11 號打勝部 R1｜累積 2 敗淘汰｜含季殿軍加賽與總決賽 Bracket Reset"
)

tab_reg, tab_bracket, tab_standings = st.tabs([
    "📝 選手報名與抽籤",
    "⚔️ 雙敗淘汰賽程樹",
    "📋 即時名次與對戰紀錄",
])


# --- Tab 1: 報名與抽籤 ---
with tab_reg:
    st.header("📝 選手報名 (限定 11 人)")

    if is_admin:
        if bracket_started:
            st.info(
                "🔒 賽程已開打，單獨新增、刪除與調整順序已鎖定；如需重新報名，請使用下方「清空所有選手名單與賽程」。"
            )
        else:
            with st.form("reg_form_11", clear_on_submit=True):
                col_name, col_btn = st.columns([3, 1])
                with col_name:
                    name = st.text_input("輸入選手名稱*")
                with col_btn:
                    st.markdown("<br>", unsafe_allow_html=True)
                    submit_reg = st.form_submit_button(
                        "📥 新增選手", use_container_width=True
                    )

                if submit_reg:
                    clean_name = name.strip()
                    if not clean_name:
                        st.error("❌ 名稱不能為空！")
                    elif clean_name in df_reg["選手名稱"].values:
                        st.error(f"❌ 選手【{clean_name}】已在名單中！")
                    elif len(df_reg) >= 11:
                        st.error("❌ 限定 11 人，已滿額！")
                    else:
                        new_p = {"編號": 0, "選手名稱": clean_name}
                        df_reg = pd.concat(
                            [df_reg, pd.DataFrame([new_p])], ignore_index=True
                        )
                        save_registrations(df_reg)
                        st.success(f"🎉 選手【{clean_name}】報名成功！")
                        st.rerun()

    st.subheader(f"👥 已報名選手名單 (共 {len(df_reg)} / 11 人)")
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
                    disabled=bracket_started,
                )
                if st.button(
                    "確認刪除該選手",
                    type="secondary",
                    use_container_width=True,
                    disabled=bracket_started,
                    key="btn_del_player",
                ):
                    df_reg = df_reg[
                        df_reg["選手名稱"] != player_to_del
                    ].reset_index(drop=True)
                    save_registrations(df_reg)
                    st.toast(f"已刪除選手：{player_to_del}")
                    st.rerun()

            with col_m2:
                st.markdown("#### 🔀 調整種子 / 交換順序")
                p_list = df_reg["選手名稱"].tolist()
                if len(p_list) >= 2:
                    p_swap1 = st.selectbox(
                        "選手 A：",
                        p_list,
                        index=0,
                        key="swap_p1",
                        disabled=bracket_started,
                    )
                    p_swap2 = st.selectbox(
                        "選手 B：",
                        p_list,
                        index=min(1, len(p_list) - 1),
                        key="swap_p2",
                        disabled=bracket_started,
                    )
                    btn_col1, btn_col2 = st.columns(2)
                    with btn_col1:
                        if st.button(
                            "🔄 對調位置",
                            type="secondary",
                            use_container_width=True,
                            disabled=bracket_started,
                            key="btn_swap",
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
                            disabled=bracket_started,
                            key="btn_shuffle",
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
                confirm_clear = st.checkbox(
                    "勾選以確認清空所有名單與賽程", key="chk_clear_all"
                )
                if st.button(
                    "⚠️ 清空所有選手名單與賽程",
                    type="primary",
                    use_container_width=True,
                    disabled=not confirm_clear,
                    key="btn_clear_all",
                ):
                    save_registrations(
                        pd.DataFrame(columns=["編號", "選手名稱"])
                    )
                    save_de11(None)
                    st.toast("已清空所有名單與賽程資料！")
                    st.rerun()

            st.write("---")

        disp_reg = df_reg[["編號", "選手名稱"]].copy()
        disp_reg["種子順位"] = [f"順位 {i}" for i in range(1, len(disp_reg) + 1)]
        st.dataframe(
            disp_reg[["種子順位", "編號", "選手名稱"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("目前尚未有選手報名。")

    # 滿 11 人且尚未開賽：提供隨機抽籤或依目前順序開賽
    if is_admin and len(df_reg) == 11 and not bracket_started:
        st.write("---")
        st.subheader("🚀 產生 11 人雙敗淘汰賽程")
        c_draw1, c_draw2 = st.columns(2)
        with c_draw1:
            if st.button(
                "🎲 隨機抽籤產生種子 1～11 號並開賽",
                type="primary",
                use_container_width=True,
                key="btn_rand_draw",
            ):
                shuffled_df = df_reg.sample(frac=1).reset_index(drop=True)
                shuffled_df["編號"] = list(range(1, 12))
                save_registrations(shuffled_df)
                save_de11(build_de11_bracket(list(range(1, 12))))
                st.toast("🎲 隨機抽籤完成，11 人雙敗賽程已產生！")
                st.rerun()
        with c_draw2:
            if st.button(
                "📊 依目前名單順序設為種子 1～11 號並開賽",
                type="secondary",
                use_container_width=True,
                key="btn_seed_draw",
            ):
                seeded_df = df_reg.reset_index(drop=True).copy()
                seeded_df["編號"] = list(range(1, 12))
                save_registrations(seeded_df)
                save_de11(build_de11_bracket(list(range(1, 12))))
                st.toast("📊 已依名單順序建立種子 1～11 號雙敗賽程！")
                st.rerun()


# --- Tab 2: 雙敗淘汰賽程樹 ---
with tab_bracket:
    st.header("⚔️ 雙敗淘汰賽程樹 (Double Elimination)")

    if not bracket_started:
        st.warning(
            f"⏳ 請先於【📝 選手報名與抽籤】湊滿 11 位選手並產生賽程（目前 {len(df_reg)} / 11 人）！"
        )
    else:
        for col in ["選手A", "選手B", "勝者", "敗者"]:
            df_de11[col] = (
                pd.to_numeric(df_de11[col], errors="coerce")
                .fillna(0)
                .astype(int)
            )

        de_p_ids = [int(p) for p in df_reg["編號"].tolist()]
        de_name_map = dict(zip(df_reg["編號"], df_reg["選手名稱"]))
        idx_by_id = {str(df_de11.at[i, "match_id"]): i for i in df_de11.index}

        # 管理員賽程重抽 / 清空（需勾選防呆）
        if is_admin:
            with st.expander("🛠️ 賽程管理（重抽／清空紀錄）", expanded=False):
                confirm_de_op = st.checkbox(
                    "勾選確認執行（會清除目前賽程結果）",
                    key="chk_de11_ops",
                )
                col_op1, col_op2, col_op3 = st.columns(3)
                with col_op1:
                    if st.button(
                        "🎲 重新隨機抽籤",
                        use_container_width=True,
                        disabled=not confirm_de_op,
                        key="btn_redraw_rand",
                    ):
                        shuffled_df = df_reg.sample(frac=1).reset_index(
                            drop=True
                        )
                        shuffled_df["編號"] = list(range(1, 12))
                        save_registrations(shuffled_df)
                        save_de11(build_de11_bracket(list(range(1, 12))))
                        st.toast("已重新隨機抽籤！")
                        st.rerun()
                with col_op2:
                    if st.button(
                        "🔄 保留編號重置賽程",
                        use_container_width=True,
                        disabled=not confirm_de_op,
                        key="btn_reset_keep_seed",
                    ):
                        save_de11(build_de11_bracket(de_p_ids))
                        st.toast("已重置賽程紀錄，保留原種子編號！")
                        st.rerun()
                with col_op3:
                    if st.button(
                        "🗑️ 清空賽程（解鎖名單）",
                        type="primary",
                        use_container_width=True,
                        disabled=not confirm_de_op,
                        key="btn_clear_bracket_only",
                    ):
                        reset_df = df_reg.copy()
                        reset_df["編號"] = 0
                        save_registrations(reset_df)
                        save_de11(None)
                        st.toast("已清空賽程並解鎖名單編輯！")
                        st.rerun()

        # 統計敗場狀態
        de_losses = {pid: 0 for pid in de_p_ids}
        for _, r in df_de11.iterrows():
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

        gf1_idx = idx_by_id["GF_1"]
        gf2_idx = idx_by_id["GF_2"]
        third_idx = idx_by_id["THIRD"]

        gf1_pa = int(df_de11.at[gf1_idx, "選手A"])
        gf1_pb = int(df_de11.at[gf1_idx, "選手B"])
        gf1_w = int(df_de11.at[gf1_idx, "勝者"])
        need_reset = gf1_w != 0 and gf1_pb != 0 and gf1_w == gf1_pb

        total_matches = 22 if need_reset else 21
        done_cnt = sum(
            1
            for _, r in df_de11.iterrows()
            if int(r["勝者"]) != 0 and (need_reset or r["match_id"] != "GF_2")
        )
        reset_note = "（已觸發 Reset 加賽）" if need_reset else ""

        st.info(
            f"### 📍 賽事進度：已完成 {done_cnt} / {total_matches} 場{reset_note}\n"
            f"* 🟢 **勝部存活（0 敗｜{len(alive_0)} 人）**：{'、'.join(alive_0) if alive_0 else '無'}\n"
            f"* 🟡 **敗部存活（1 敗｜{len(alive_1)} 人）**：{'、'.join(alive_1) if alive_1 else '無'}\n"
            f"* ❌ **已淘汰（2 敗以上｜{len(elim_2)} 人）**：{'、'.join(elim_2) if elim_2 else '無'}"
        )

        de_updated = False

        # ----------------------------------------
        # 1. 總決賽 & 季殿軍加賽專區
        # ----------------------------------------
        st.subheader("👑 總決賽 & 季殿軍加賽 (Finals)")
        if need_reset:
            col_gf1, col_gf2, col_3rd = st.columns(3)
            with col_gf1:
                de_updated |= render_de11_card(
                    df_de11,
                    gf1_idx,
                    "總決賽 第1戰（敗部冠軍勝出 ➔ 觸發加賽！）",
                    is_admin,
                    de_name_map,
                )
            with col_gf2:
                de_updated |= render_de11_card(
                    df_de11,
                    gf2_idx,
                    "🔥 總決賽 Reset 加賽（雙方皆 1 敗，一戰定生死）",
                    is_admin,
                    de_name_map,
                )
            with col_3rd:
                de_updated |= render_de11_card(
                    df_de11,
                    third_idx,
                    "🥉 季殿軍加賽（決定第 3、4 名）",
                    is_admin,
                    de_name_map,
                )
        else:
            col_gf1, col_3rd = st.columns(2)
            with col_gf1:
                de_updated |= render_de11_card(
                    df_de11,
                    gf1_idx,
                    "總決賽 第1戰（勝部冠軍贏即奪冠；敗部冠軍贏則進入加賽）",
                    is_admin,
                    de_name_map,
                )
            with col_3rd:
                de_updated |= render_de11_card(
                    df_de11,
                    third_idx,
                    "🥉 季殿軍加賽（決定第 3、4 名）",
                    is_admin,
                    de_name_map,
                )

        # 檢查最終前 4 強是否出爐
        gf2_w = int(df_de11.at[gf2_idx, "勝者"])
        third_pa = int(df_de11.at[third_idx, "選手A"])
        third_pb = int(df_de11.at[third_idx, "選手B"])
        third_w = int(df_de11.at[third_idx, "勝者"])
        third_l = int(df_de11.at[third_idx, "敗者"])

        de_champ = 0
        de_runner = 0
        if gf1_w != 0 and gf1_w == gf1_pa:
            de_champ = gf1_w
            de_runner = int(df_de11.at[gf1_idx, "敗者"])
        elif need_reset and gf2_w != 0:
            de_champ = gf2_w
            de_runner = int(df_de11.at[gf2_idx, "敗者"])

        if de_champ != 0:
            if third_w != 0:
                third_str = f"{third_w}號 {de_name_map.get(third_w, '')}"
                fourth_str = f"{third_l}號 {de_name_map.get(third_l, '')}"
                st.balloons()
            else:
                vs_note = (
                    f"（{third_pa}號 {de_name_map.get(third_pa, '')} vs {third_pb}號 {de_name_map.get(third_pb, '')}）"
                    if third_pa != 0 and third_pb != 0
                    else ""
                )
                third_str = f"⏳ 待季殿軍加賽決定{vs_note}"
                fourth_str = "⏳ 待季殿軍加賽決定"

            st.success(f"""
            ### 🎉 11人雙敗淘汰賽 最終前 4 強榮譽榜：
            * 🥇 **冠軍**：{de_champ}號 {de_name_map.get(de_champ, '')}
            * 🥈 **亞軍**：{de_runner}號 {de_name_map.get(de_runner, '')}
            * 🥉 **季軍**：{third_str}
            * 🏅 **殿軍**：{fourth_str}
            """)

        st.write("---")

        # ----------------------------------------
        # 2. 勝部賽程樹 (Winners Bracket)
        # ----------------------------------------
        st.subheader("🔵 勝部賽程 (Winners Bracket｜0 敗區)")
        w_cols = st.columns(4)
        w_rounds = [
            ("勝部 R1 (資格戰)", ["W_R1_1", "W_R1_2", "W_R1_3"]),
            ("勝部八強 (QF)", ["W_QF_1", "W_QF_2", "W_QF_3", "W_QF_4"]),
            ("勝部四強 (SF)", ["W_SF_1", "W_SF_2"]),
            ("勝部冠軍賽", ["W_Final"]),
        ]

        for col_i, (r_title, m_ids) in enumerate(w_rounds):
            with w_cols[col_i]:
                st.markdown(f"##### **{r_title}**")
                for m_i, mid in enumerate(m_ids, 1):
                    card_title = (
                        f"{r_title} #{m_i}" if len(m_ids) > 1 else r_title
                    )
                    de_updated |= render_de11_card(
                        df_de11,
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
        l_cols = st.columns(5)
        l_rounds = [
            ("敗部 R1", ["L_R1_1", "L_R1_2", "L_R1_3"]),
            ("敗部 R2", ["L_R2_1", "L_R2_2"]),
            ("敗部 R3 (六強)", ["L_R3_1", "L_R3_2"]),
            ("敗部四強", ["L_SF"]),
            ("敗部冠軍賽", ["L_Final"]),
        ]

        for col_i, (r_title, m_ids) in enumerate(l_rounds):
            with l_cols[col_i]:
                st.markdown(f"##### **{r_title}**")
                for m_i, mid in enumerate(m_ids, 1):
                    card_title = (
                        f"{r_title} #{m_i}" if len(m_ids) > 1 else r_title
                    )
                    de_updated |= render_de11_card(
                        df_de11,
                        idx_by_id[mid],
                        card_title,
                        is_admin,
                        de_name_map,
                    )

        if de_updated:
            df_de11 = sync_de11_progression(df_de11)
            save_de11(df_de11)
            st.rerun()


# --- Tab 3: 即時名次與對戰紀錄 ---
with tab_standings:
    st.header("📋 即時名次與對戰紀錄")

    if not bracket_started:
        st.info("⏳ 賽程尚未開打，產生賽程後即會顯示即時名次與完整對戰紀錄。")
    else:
        for col in ["選手A", "選手B", "勝者", "敗者"]:
            df_de11[col] = (
                pd.to_numeric(df_de11[col], errors="coerce")
                .fillna(0)
                .astype(int)
            )

        de_p_ids = [int(p) for p in df_reg["編號"].tolist()]
        de_name_map = dict(zip(df_reg["編號"], df_reg["選手名稱"]))
        idx_by_id = {str(df_de11.at[i, "match_id"]): i for i in df_de11.index}

        wins_cnt = {pid: 0 for pid in de_p_ids}
        losses_cnt = {pid: 0 for pid in de_p_ids}
        for _, r in df_de11.iterrows():
            wid, lid = int(r["勝者"]), int(r["敗者"])
            if wid in wins_cnt:
                wins_cnt[wid] += 1
            if lid in losses_cnt:
                losses_cnt[lid] += 1

        # 依淘汰場次與季殿軍加賽決定最終名次
        placement: Dict[int, Tuple[float, str]] = {}

        def set_place(pid: int, sort_rank: float, label: str) -> None:
            if pid != 0:
                placement[pid] = (sort_rank, label)

        for mid in ["L_R1_1", "L_R1_2", "L_R1_3"]:
            set_place(int(df_de11.at[idx_by_id[mid], "敗者"]), 9, "並列第 9 名")
        for mid in ["L_R2_1", "L_R2_2"]:
            set_place(int(df_de11.at[idx_by_id[mid], "敗者"]), 7, "並列第 7 名")
        for mid in ["L_R3_1", "L_R3_2"]:
            set_place(int(df_de11.at[idx_by_id[mid], "敗者"]), 5, "並列第 5 名")

        l_sf_loser = int(df_de11.at[idx_by_id["L_SF"], "敗者"])
        l_fin_loser = int(df_de11.at[idx_by_id["L_Final"], "敗者"])
        third_w = int(df_de11.at[idx_by_id["THIRD"], "勝者"])
        third_l = int(df_de11.at[idx_by_id["THIRD"], "敗者"])

        if third_w != 0:
            set_place(third_w, 3, "🥉 季軍 (第 3 名)")
            set_place(third_l, 4, "🏅 殿軍 (第 4 名)")
        else:
            if l_fin_loser != 0:
                set_place(l_fin_loser, 3, "⚔️ 待打季殿軍加賽 (原第3)")
            if l_sf_loser != 0:
                set_place(l_sf_loser, 3.5, "⚔️ 待打季殿軍加賽 (原第4)")

        gf1_pa = int(df_de11.at[idx_by_id["GF_1"], "選手A"])
        gf1_pb = int(df_de11.at[idx_by_id["GF_1"], "選手B"])
        gf1_w = int(df_de11.at[idx_by_id["GF_1"], "勝者"])
        gf2_w = int(df_de11.at[idx_by_id["GF_2"], "勝者"])

        if gf1_w != 0 and gf1_w == gf1_pa:
            set_place(gf1_w, 1, "🥇 冠軍 (第 1 名)")
            set_place(int(df_de11.at[idx_by_id["GF_1"], "敗者"]), 2, "🥈 亞軍 (第 2 名)")
        elif gf1_w != 0 and gf1_pb != 0 and gf1_w == gf1_pb and gf2_w != 0:
            set_place(gf2_w, 1, "🥇 冠軍 (第 1 名)")
            set_place(int(df_de11.at[idx_by_id["GF_2"], "敗者"]), 2, "🥈 亞軍 (第 2 名)")

        st.subheader("🏆 即時名次與戰績表")
        standing_rows = []
        for pid in de_p_ids:
            if pid in placement:
                rank_key, status_str = placement[pid]
            elif losses_cnt[pid] == 0:
                rank_key, status_str = 0, "🟢 勝部存活 (0 敗)"
            else:
                rank_key, status_str = 0.5, "🟡 敗部存活 (1 敗)"

            standing_rows.append({
                "_sort": (rank_key, -wins_cnt[pid], losses_cnt[pid], pid),
                "編號": f"{pid} 號",
                "選手名稱": de_name_map.get(pid, ""),
                "勝場": wins_cnt[pid],
                "敗場": losses_cnt[pid],
                "名次／狀態": status_str,
            })

        standing_rows.sort(key=lambda x: x["_sort"])
        for row in standing_rows:
            row.pop("_sort")
        st.dataframe(
            pd.DataFrame(standing_rows),
            use_container_width=True,
            hide_index=True,
        )

        st.write("---")
        st.subheader("🗓️ 完整對戰紀錄")
        gf1_need_reset = gf1_w != 0 and gf1_pb != 0 and gf1_w == gf1_pb
        hist_rows = []
        for _, r in df_de11.iterrows():
            if r["match_id"] == "GF_2" and not gf1_need_reset:
                continue
            pa, pb, w = int(r["選手A"]), int(r["選手B"]), int(r["勝者"])
            p_a_str = (
                f"{pa}號 {de_name_map.get(pa, '')}"
                if pa != 0
                else f"待定 ({r['p1_label']})"
            )
            p_b_str = (
                f"{pb}號 {de_name_map.get(pb, '')}"
                if pb != 0
                else f"待定 ({r['p2_label']})"
            )
            w_str = (
                f"{w}號 {de_name_map.get(w, '')}" if w != 0 else "⏳ 待定／比賽中"
            )
            hist_rows.append({
                "組別": r["bracket"],
                "輪次": r["round_name"],
                "選手 A": p_a_str,
                "選手 B": p_b_str,
                "勝者": w_str,
            })

        st.dataframe(
            pd.DataFrame(hist_rows),
            use_container_width=True,
            hide_index=True,
        )
