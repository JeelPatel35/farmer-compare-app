import streamlit as st
import pandas as pd
from rapidfuzz import process, fuzz
import re
import io
import time

# ── Page config ──────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Farmer Name Comparison Tool",
    page_icon="🌾",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Custom CSS for professional look ─────────────────────────────────────
st.markdown("""
<style>
    /* Hide default sidebar */
    [data-testid="collapsedControl"] { display: none; }

    /* Top header banner */
    .main-header {
        background: linear-gradient(135deg, #1B5E20, #388E3C, #43A047);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        text-align: center;
        box-shadow: 0 4px 15px rgba(0,0,0,0.15);
    }
    .main-header h1 {
        color: white;
        font-size: 2rem;
        margin: 0;
        font-weight: 700;
        letter-spacing: 0.5px;
    }
    .main-header p {
        color: #C8E6C9;
        font-size: 1rem;
        margin: 0.3rem 0 0 0;
    }

    /* Metric cards */
    [data-testid="stMetric"] {
        background: white;
        border: 1px solid #E0E0E0;
        border-radius: 10px;
        padding: 1rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
        text-align: center;
    }
    [data-testid="stMetricValue"] {
        font-size: 2rem !important;
        font-weight: 700 !important;
        color: #1B5E20 !important;
    }
    [data-testid="stMetricLabel"] {
        font-size: 0.9rem !important;
        font-weight: 600 !important;
        color: #555 !important;
    }

    /* Expander styling */
    .streamlit-expanderHeader {
        font-size: 1rem !important;
        font-weight: 600 !important;
        background: #F5F5F5;
        border-radius: 8px;
    }

    /* Scrollable table */
    .scroll-table-container {
        overflow-x: auto;
        overflow-y: auto;
        max-height: 350px;
        white-space: nowrap;
        max-width: 100%;
        border: 1px solid #E0E0E0;
        border-radius: 8px;
        background: white;
    }
    .scroll-table-container table {
        width: max-content;
        min-width: 100%;
        border-collapse: collapse;
        font-size: 0.85rem;
    }
    .scroll-table-container th {
        background: #2E7D32 !important;
        color: white !important;
        padding: 10px 14px !important;
        position: sticky;
        top: 0;
        z-index: 1;
        font-weight: 600;
    }
    .scroll-table-container td {
        padding: 8px 14px !important;
        border-bottom: 1px solid #EEEEEE;
    }

    /* Process button */
    .stButton > button {
        background: linear-gradient(135deg, #2E7D32, #43A047) !important;
        color: white !important;
        font-size: 1.05rem !important;
        font-weight: 600 !important;
        padding: 0.6rem 2.5rem !important;
        border: none !important;
        border-radius: 8px !important;
        box-shadow: 0 3px 10px rgba(46,125,50,0.3) !important;
        transition: all 0.2s !important;
        width: 100%;
    }
    .stButton > button:hover {
        box-shadow: 0 5px 15px rgba(46,125,50,0.45) !important;
        transform: translateY(-1px) !important;
    }

    /* Download button */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #1565C0, #1976D2) !important;
        color: white !important;
        font-size: 1rem !important;
        font-weight: 600 !important;
        padding: 0.6rem 2rem !important;
        border: none !important;
        border-radius: 8px !important;
        box-shadow: 0 3px 10px rgba(21,101,192,0.3) !important;
        width: 100%;
    }

    /* Divider */
    .section-divider {
        border: none;
        border-top: 2px solid #E8F5E9;
        margin: 1.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ── Suffixes / titles to strip before matching ──────────────────────────
OPTIONAL_SUFFIXES = [
    "BHAI", "LAL", "SINH", "SINGH", "BEN",
    "JI", "BA", "KUMAR", "DEVI",
]

_suffix_pattern = re.compile(
    r"\b(?:" + "|".join(OPTIONAL_SUFFIXES) + r")\b", re.IGNORECASE
)


def normalize_name(name: str) -> str:
    name = str(name).strip().upper()
    name = _suffix_pattern.sub("", name)
    name = re.sub(r"\s+", " ", name).strip()
    return name


def find_differences(name1: str, name2: str) -> str:
    words1 = name1.split()
    words2 = name2.split()
    diffs = []
    max_len = max(len(words1), len(words2))
    for i in range(max_len):
        w1 = words1[i] if i < len(words1) else "___"
        w2 = words2[i] if i < len(words2) else "___"
        if w1 != w2:
            diffs.append(f"'{w1}' → '{w2}'")
    if not diffs:
        return "✅ Exact match"
    return "⚠️ " + " | ".join(diffs)


def compare_farmers(titoni_df, atma_df, progress_bar):

    progress_bar.progress(10, text="📂 Reading files...")
    time.sleep(0.3)

    titoni_df["Farmer Name"] = titoni_df["Farmer Name"].astype(str).str.strip().str.upper()
    atma_df["Farmer Name"] = atma_df["Farmer Name"].astype(str).str.strip().str.upper()

    titoni_df["_norm"] = titoni_df["Farmer Name"].apply(normalize_name)
    atma_df["_norm"] = atma_df["Farmer Name"].apply(normalize_name)

    progress_bar.progress(20, text="🔤 Normalizing names & removing suffixes...")
    time.sleep(0.3)

    titoni_names_orig = titoni_df["Farmer Name"].tolist()
    titoni_names_norm = titoni_df["_norm"].tolist()
    atma_names_orig = atma_df["Farmer Name"].tolist()
    atma_names_norm = atma_df["_norm"].tolist()

    norm_to_orig_atma = dict(zip(atma_names_norm, atma_names_orig))

    same_rows = []
    new_rows = []
    matched_atma_orig = set()
    match_log = []

    progress_bar.progress(30, text="🔍 Finding exact matches...")
    time.sleep(0.3)

    total = len(titoni_names_orig)
    for idx, (orig, norm) in enumerate(zip(titoni_names_orig, titoni_names_norm)):

        pct = 30 + int((idx / max(total, 1)) * 40)
        if idx % max(1, total // 20) == 0:
            progress_bar.progress(pct, text=f"🔎 Matching farmer {idx + 1} of {total}...")

        if norm in atma_names_norm:
            row = titoni_df[titoni_df.index == titoni_df.index[titoni_names_orig.index(orig)]]
            same_rows.append(row)
            matched_atma_orig.add(norm_to_orig_atma[norm])
            match_log.append({
                "Titoni Name": orig,
                "Matched Atma Name": norm_to_orig_atma[norm],
                "Match Type": "Exact (after suffix removal)",
                "Score": 100,
                "Difference": find_differences(orig, norm_to_orig_atma[norm]),
            })
            continue

        best_score = 0
        best_match_norm = None
        best_method = ""

        result_sort = process.extractOne(norm, atma_names_norm, scorer=fuzz.token_sort_ratio)
        result_partial = process.extractOne(norm, atma_names_norm, scorer=fuzz.partial_ratio)
        result_ratio = process.extractOne(norm, atma_names_norm, scorer=fuzz.ratio)

        for res, method in [
            (result_sort, "token_sort_ratio"),
            (result_partial, "partial_ratio"),
            (result_ratio, "ratio"),
        ]:
            if res and res[1] > best_score:
                best_score = res[1]
                best_match_norm = res[0]
                best_method = method

        if best_score >= 85:
            row = titoni_df[titoni_df.index == titoni_df.index[titoni_names_orig.index(orig)]]
            same_rows.append(row)
            matched_orig = norm_to_orig_atma.get(best_match_norm, best_match_norm)
            matched_atma_orig.add(matched_orig)
            match_log.append({
                "Titoni Name": orig,
                "Matched Atma Name": matched_orig,
                "Match Type": f"Fuzzy ({best_method})",
                "Score": best_score,
                "Difference": find_differences(orig, matched_orig),
            })
        else:
            row = titoni_df[titoni_df.index == titoni_df.index[titoni_names_orig.index(orig)]]
            new_rows.append(row)

    progress_bar.progress(75, text="📋 Finding missing farmers...")
    time.sleep(0.3)

    missing_rows = []
    for orig, norm in zip(atma_names_orig, atma_names_norm):
        if orig not in matched_atma_orig:
            if norm not in [normalize_name(m.get("Matched Atma Name", "")) for m in match_log]:
                row = atma_df[atma_df["Farmer Name"] == orig]
                missing_rows.append(row)

    progress_bar.progress(85, text="📊 Building results...")
    time.sleep(0.3)

    same_df = pd.concat(same_rows).drop(columns=["_norm"]) if same_rows else pd.DataFrame()
    new_df = pd.concat(new_rows).drop(columns=["_norm"]) if new_rows else pd.DataFrame()
    missing_df = pd.concat(missing_rows).drop(columns=["_norm"]) if missing_rows else pd.DataFrame()
    match_log_df = pd.DataFrame(match_log) if match_log else pd.DataFrame()

    if not same_df.empty:
        same_df = same_df.drop_duplicates()
    if not new_df.empty:
        new_df = new_df.drop_duplicates()
    if not missing_df.empty:
        missing_df = missing_df.drop_duplicates()

    progress_bar.progress(100, text="✅ Processing complete!")
    time.sleep(0.5)

    return same_df, missing_df, new_df, match_log_df


def render_scrollable_table(df, highlight_fn=None):
    if highlight_fn:
        styled = df.style.apply(highlight_fn, axis=1)
    else:
        styled = df.style
    html = styled.to_html(escape=False)
    st.markdown(
        f'<div class="scroll-table-container">{html}</div>',
        unsafe_allow_html=True,
    )


# ══════════════════════════════════════════════════════════════════════════
#   LAYOUT
# ══════════════════════════════════════════════════════════════════════════

# ── Header ───────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🌾 Farmer Name Comparison Tool</h1>
    <p>Compare Titoni and Atma farmer lists — with smart fuzzy matching & suffix handling</p>
</div>
""", unsafe_allow_html=True)

# ── File uploaders side by side ──────────────────────────────────────────
col_left, col_right = st.columns(2)

with col_left:
    st.markdown("##### 📄 Titoni File")
    titoni_file = st.file_uploader("Upload Titoni Excel", type=["xlsx"], label_visibility="collapsed")
    if titoni_file:
        st.success(f"✔ {titoni_file.name}")

with col_right:
    st.markdown("##### 📄 Atma File")
    atma_file = st.file_uploader("Upload Atma Excel", type=["xlsx"], label_visibility="collapsed")
    if atma_file:
        st.success(f"✔ {atma_file.name}")

st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

# ── Process button & results ─────────────────────────────────────────────
if titoni_file and atma_file:

    titoni_df = pd.read_excel(titoni_file)
    atma_df = pd.read_excel(atma_file)

    # Show file summary
    col_info1, col_info2 = st.columns(2)
    col_info1.info(f"Titoni: **{len(titoni_df)}** farmers loaded")
    col_info2.info(f"Atma: **{len(atma_df)}** farmers loaded")

    st.markdown("")
    _, btn_col, _ = st.columns([1, 2, 1])
    with btn_col:
        process_clicked = st.button("⚡ Process Data", use_container_width=True)

    if process_clicked:

        # ── Progress bar ─────────────────────────────────────────
        progress_bar = st.progress(0, text="🚀 Starting comparison...")

        same_df, missing_df, new_df, match_log_df = compare_farmers(
            titoni_df.copy(), atma_df.copy(), progress_bar
        )

        # Clear progress bar after completion
        time.sleep(0.3)
        progress_bar.empty()

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

        # ── Summary metrics ──────────────────────────────────────
        st.markdown("### 📈 Results Summary")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("✅ Matched", len(same_df))
        col2.metric("❌ Missing from Titoni", len(missing_df))
        col3.metric("🆕 New in Titoni", len(new_df))
        total = len(same_df) + len(missing_df) + len(new_df)
        col4.metric("📊 Total", total)

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

        # ── Helpers ──────────────────────────────────────────────
        def highlight_mismatches(row):
            if row["Score"] < 100:
                return ["background-color: #fff3cd"] * len(row)
            return [""] * len(row)

        def highlight_compare_all(row):
            if "Matched" in str(row["Status"]):
                if row["Score"] != "—" and row["Score"] < 100:
                    return ["background-color: #fff3cd"] * len(row)
                return ["background-color: #d4edda"] * len(row)
            elif "New" in str(row["Status"]):
                return ["background-color: #cce5ff"] * len(row)
            elif "Missing" in str(row["Status"]):
                return ["background-color: #f8d7da"] * len(row)
            return [""] * len(row)

        # ── 1. Review Matched Pairs ──────────────────────────────
        if not match_log_df.empty:
            match_log_df = match_log_df.sort_values("Score", ascending=False).reset_index(drop=True)
            with st.expander(f"✅ Review Matched Pairs — {len(match_log_df)} farmers"):
                render_scrollable_table(match_log_df, highlight_mismatches)
                st.caption("🟡 Yellow rows = fuzzy matches (not 100%). Check the **Difference** column.")

        # ── 2. Missing from Titoni ───────────────────────────────
        with st.expander(f"❌ Missing from Titoni — {len(missing_df)} farmers"):
            if not missing_df.empty:
                render_scrollable_table(missing_df)
            else:
                st.info("No missing farmers found.")

        # ── 3. New in Titoni ─────────────────────────────────────
        with st.expander(f"🆕 New in Titoni — {len(new_df)} farmers"):
            if not new_df.empty:
                render_scrollable_table(new_df)
            else:
                st.info("No new farmers found.")

        # ── 4. Compare All ───────────────────────────────────────
        compare_all_rows = []

        if not match_log_df.empty:
            for _, row in match_log_df.iterrows():
                compare_all_rows.append({
                    "Titoni Name": row["Titoni Name"],
                    "Atma Name": row["Matched Atma Name"],
                    "Status": "✅ Matched",
                    "Score": row["Score"],
                    "Difference": row["Difference"],
                })

        if not new_df.empty:
            for _, row in new_df.iterrows():
                compare_all_rows.append({
                    "Titoni Name": row["Farmer Name"],
                    "Atma Name": "—",
                    "Status": "🆕 New in Titoni",
                    "Score": "—",
                    "Difference": "—",
                })

        if not missing_df.empty:
            for _, row in missing_df.iterrows():
                compare_all_rows.append({
                    "Titoni Name": "—",
                    "Atma Name": row["Farmer Name"],
                    "Status": "❌ Missing from Titoni",
                    "Score": "—",
                    "Difference": "—",
                })

        compare_all_df = pd.DataFrame(compare_all_rows) if compare_all_rows else pd.DataFrame()

        with st.expander(f"📊 Compare All — {len(compare_all_df)} farmers"):
            if not compare_all_df.empty:
                render_scrollable_table(compare_all_df, highlight_compare_all)
                st.caption("🟢 Matched  |  🟡 Fuzzy (<100%)  |  🔵 New in Titoni  |  🔴 Missing from Titoni")
            else:
                st.info("No data to compare.")

        st.markdown('<hr class="section-divider">', unsafe_allow_html=True)

        # ── Build output Excel ───────────────────────────────────
        output = io.BytesIO()

        # Filter match log: only scores above 85% in download
        match_log_download = match_log_df[match_log_df["Score"] > 85] if not match_log_df.empty else pd.DataFrame()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            same_df.to_excel(writer, sheet_name="Same Farmer", index=False)
            missing_df.to_excel(writer, sheet_name="Missing Farmers", index=False)
            new_df.to_excel(writer, sheet_name="New Farmers", index=False)
            if not match_log_download.empty:
                match_log_download.to_excel(writer, sheet_name="Match Log", index=False)
            if not compare_all_df.empty:
                compare_all_df.to_excel(writer, sheet_name="Compare All", index=False)

        _, dl_col, _ = st.columns([1, 2, 1])
        with dl_col:
            st.download_button(
                label="📥 Download Result Excel",
                data=output.getvalue(),
                file_name="Farmer_Comparison_Result.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )

else:
    st.markdown("""
    <div style="text-align: center; padding: 3rem; color: #888;">
        <p style="font-size: 3rem; margin: 0;">📂</p>
        <p style="font-size: 1.1rem;">Upload both Titoni and Atma Excel files to get started</p>
    </div>
    """, unsafe_allow_html=True)