#!/usr/bin/env -S streamlit run
import io
import os
import google.oauth2.service_account
import gspread
import polars as pl
import requests
import streamlit as st

BRAND_NAME = "𝓵𝓾𝒾ş 𝕄Ｏηģⓔ 𝓝卂𝐑ⓥ𝐀𝕖𝐳"
PROFILE_NAME = "Luis Monge Narvaez"
LEAD_IN = "Created by"
BANNER_IMAGE_PATH = "profile_banner.jpg"
BANNER_WIDTH = 420
ADMIN_PASSCODE = "2026"
DEFAULT_FB_MARKETPLACE_URL = "https://www.facebook.com/marketplace/profile/100007841508125/"
SET_MARKETPLACE_URLS = {
    "1964 Topps Baseball": "https://www.facebook.com/share/18cFz3gL6Z/",
    "1968 Topps Baseball": "https://www.facebook.com/share/1R2tidWx9V/",
    "1969 Topps Baseball": "https://www.facebook.com/share/1A22p1uCJE/",
}

st.set_page_config(
    page_title=f"Sports Card Dashboard | {PROFILE_NAME}",
    page_icon="⚾",
    layout="wide",
)

if os.path.exists(BANNER_IMAGE_PATH):
    st.image(BANNER_IMAGE_PATH, width=BANNER_WIDTH)
else:
    st.info(
        f"Tip: Add `{BANNER_IMAGE_PATH}` next to `Google.py` to show your Facebook banner or profile photo here."
    )

st.title("⚾ Sports Card Collection Board")
st.caption(f"{LEAD_IN} **{PROFILE_NAME}** (`{BRAND_NAME}`)")

sheet_id = "121WYq0sNSxhR2r_Tb_OPNHdrRwyR9KRC6e1pokCwsLQ"
csv_url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet=Inventory_Log"
parquet_cache = "inventory_cache.parquet"


@st.cache_resource
def get_gspread_client():
    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive",
    ]
    creds_path = "credentials.json"
    if not os.path.exists(creds_path):
        st.error(
            f"Missing '{creds_path}'! Please place your Google Cloud credentials JSON file in the project folder."
        )
        st.stop()

    creds = google.oauth2.service_account.Credentials.from_service_account_file(
        creds_path, scopes=SCOPES
    )
    return gspread.authorize(creds)


def safe_add_card(
    card_number: str,
    set_name: str,
    qty: int,
    player: str,
    team: str,
    sport: str,
    est_value: float,
    notes: str = "",
):
    client = get_gspread_client()
    worksheet = client.open_by_key(sheet_id).worksheet("Inventory_Log")

    est_val_formatted = f"${est_value:.2f}"
    new_row = [
        str(card_number),
        str(set_name),
        int(qty),
        str(player),
        str(team),
        str(sport),
        est_val_formatted,
        "",
        str(notes),
    ]

    worksheet.append_row(new_row, value_input_option="USER_ENTERED")
    st.cache_data.clear()


@st.cache_data(ttl=60)
def load_and_cache_data():
    response = requests.get(csv_url)
    text_lines = response.text.splitlines()

    header_idx = 0
    found_header = False
    for idx, line in enumerate(text_lines):
        if "Card Number" in line and "Set Name" in line:
            header_idx = idx
            found_header = True
            break

    if not found_header:
        st.error("Could not find header row containing 'Card Number' and 'Set Name'.")
        st.stop()

    csv_data = "\n".join(text_lines[header_idx:])

    raw_df = pl.read_csv(
        io.StringIO(csv_data),
        infer_schema_length=0,
        ignore_errors=True,
    )

    clean_cols = [str(c).replace('"', "").strip() for c in raw_df.columns]
    raw_df.columns = clean_cols

    df = raw_df.filter(
        pl.col("Set Name").is_not_null()
        & (pl.col("Set Name") != "Set Name")
        & (pl.col("Card Number") != "Card Number")
    )

    for col_name in ["Player", "Set Name", "Sport", "Team", "Notes"]:
        if col_name in df.columns:
            df = df.with_columns(
                pl.col(col_name).cast(pl.Utf8).fill_null("").str.strip_chars()
            )
        else:
            df = df.with_columns(pl.lit("").alias(col_name))

    if "Qty" in df.columns:
        df = df.with_columns(
            pl.col("Qty")
            .cast(pl.Utf8)
            .str.replace_all(",", "")
            .cast(pl.Float64, strict=False)
            .fill_null(0.0)
        )
    else:
        df = df.with_columns(pl.lit(0.0).alias("Qty"))

    if "Estimate Value" in df.columns:
        df = df.with_columns(
            pl.col("Estimate Value")
            .cast(pl.Utf8)
            .str.replace_all(r"[\$,]", "")
            .cast(pl.Float64, strict=False)
            .fill_null(0.0)
            .alias("Estimate_Value_Num")
        )
    else:
        df = df.with_columns(pl.lit(0.0).alias("Estimate_Value_Num"))

    if "Total Value" in df.columns:
        df = df.with_columns(
            pl.col("Total Value")
            .cast(pl.Utf8)
            .str.replace_all(r"[\$,]", "")
            .cast(pl.Float64, strict=False)
            .fill_null(0.0)
            .alias("Total Value_Num")
        )
    else:
        df = df.with_columns(pl.lit(0.0).alias("Total Value_Num"))

    df.write_parquet(parquet_cache)
    return df


df = load_and_cache_data()

# --- BUYER-FACING SIDEBAR STATUS & PASSWORD-PROTECTED ADMIN ---
st.sidebar.success("🟢 Live Collection Status — Updated Daily")
st.sidebar.markdown(f"**{LEAD_IN}:** {PROFILE_NAME} (`{BRAND_NAME}`)")
st.sidebar.caption("Se habla español — mensajes bienvenidos")

with st.sidebar.expander("Seller Admin (Add Card)"):
    passcode_input = st.text_input(
        "Admin Passcode:", type="password", key="admin_passcode_input"
    )
    if passcode_input == ADMIN_PASSCODE:
        with st.form("add_card_form", clear_on_submit=True):
            new_card_num = st.text_input("Card Number #:", value="")
            new_set_name = st.text_input("Set Name:", value="")
            new_qty = st.number_input("Quantity:", min_value=1, value=1, step=1)
            new_player = st.text_input("Player Name:", value="")
            new_team = st.text_input("Team:", value="")

            existing_sports = (
                sorted(
                    [
                        s
                        for s in df["Sport"].unique().to_list()
                        if s is not None and str(s).strip() != ""
                    ]
                )
                if "Sport" in df.columns
                else ["MLB", "NFL", "NBA", "NHL"]
            )
            new_sport = st.selectbox("Sport:", options=existing_sports)
            new_est_val = st.number_input(
                "Estimated Value ($):", min_value=0.0, value=0.15, step=0.05
            )
            new_notes = st.text_input("Notes / Tags (e.g. RC, HOF, VAR):", value="")

            submit_btn = st.form_submit_button("Append to Google Sheets")

            if submit_btn:
                if not new_card_num or not new_set_name or not new_player:
                    st.error("Please fill in Card Number, Set Name, and Player Name.")
                else:
                    try:
                        safe_add_card(
                            card_number=new_card_num,
                            set_name=new_set_name,
                            qty=new_qty,
                            player=new_player,
                            team=new_team,
                            sport=new_sport,
                            est_value=new_est_val,
                            notes=new_notes,
                        )
                        st.success(f"Successfully appended {new_player} (#{new_card_num})!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error appending card: {e}")
    elif passcode_input:
        st.error("Incorrect passcode.")

st.sidebar.markdown("---")

# --- SIDEBAR: ADDITIONAL FILTERS ---
st.sidebar.header("Filter Collection")

show_hof_rc_only = st.sidebar.checkbox(
    "⭐ Show HOF & RC Cards Only",
    value=False,
    help="Instantly filter view to show only in-stock Hall of Fame and Rookie cards.",
)

st.sidebar.subheader("🏷️ Tag / Attribute Filter")
available_tags = ["RC", "VAR", "HOF", "UER", "SSS", "CPC"]
selected_tags = st.sidebar.multiselect(
    "Filter by Tags (Notes):",
    options=available_tags,
    default=[],
    help="Select tags to filter records containing specific attributes like Rookie (RC) or Hall of Fame (HOF).",
)

search_query = st.sidebar.text_input("Search Player, Set, or Notes:").strip()

# --- BASE IN-STOCK INVENTORY (ALL SPORTS) ---
base_in_stock_df = df.filter(pl.col("Qty") > 0) if "Qty" in df.columns else df

sports_list = []
if "Sport" in base_in_stock_df.columns:
    sports_list = sorted(
        [
            s
            for s in base_in_stock_df["Sport"].unique().to_list()
            if s is not None and str(s).strip() != ""
        ]
    )

# --- MAIN SCREEN: SPORT SELECTION FILTER ---
st.markdown("---")
st.subheader("🏟️ Select Sport")

sport_options = ["All"] + sports_list
default_sport = "MLB" if "MLB" in sports_list else "All"

selected_sport = st.segmented_control(
    "Browse by Sport",
    options=sport_options,
    default=default_sport,
    label_visibility="collapsed",
)

# --- FILTERING LOGIC FOR ACTIVE VIEW ---
filtered_df = base_in_stock_df

if selected_sport and selected_sport != "All" and "Sport" in filtered_df.columns:
    filtered_df = filtered_df.filter(pl.col("Sport") == selected_sport)

if show_hof_rc_only:
    filtered_df = filtered_df.filter(
        pl.col("Notes").str.contains(r"\b(RC|HOF)\b", literal=False)
    )

if selected_tags:
    tag_conditions = [
        pl.col("Notes").str.contains(rf"\b{tag}\b", literal=False)
        for tag in selected_tags
    ]
    combined_tag_filter = tag_conditions[0]
    for cond in tag_conditions[1:]:
        combined_tag_filter = combined_tag_filter | cond

    filtered_df = filtered_df.filter(combined_tag_filter)

if search_query:
    q_lower = search_query.lower()
    filtered_df = filtered_df.filter(
        pl.col("Player").str.to_lowercase().str.contains(q_lower, literal=True)
        | pl.col("Set Name").str.to_lowercase().str.contains(q_lower, literal=True)
        | pl.col("Notes").str.to_lowercase().str.contains(q_lower, literal=True)
    )

total_entries = (
    int(filtered_df["Qty"].sum()) if "Qty" in filtered_df.columns else len(filtered_df)
)
total_val = (
    float(filtered_df["Total Value_Num"].sum())
    if "Total Value_Num" in filtered_df.columns
    else 0.0
)

all_sports_entries = (
    int(base_in_stock_df["Qty"].sum())
    if "Qty" in base_in_stock_df.columns
    else len(base_in_stock_df)
)
all_sports_val = (
    float(base_in_stock_df["Total Value_Num"].sum())
    if "Total Value_Num" in base_in_stock_df.columns
    else 0.0
)

# --- ON-DEMAND LOT OR COLLECTION INQUIRY ---
st.markdown("---")
with st.expander("💬 Lot or Collection Inquiry", expanded=False):
    set_summary_map = {}
    choice_to_set_name = {}

    if len(filtered_df) > 0 and "Set Name" in filtered_df.columns:
        grouped_sets = (
            filtered_df.filter(pl.col("Set Name") != "")
            .group_by("Set Name")
            .agg(
                [
                    pl.col("Qty").sum().alias("set_qty"),
                    pl.col("Total Value_Num").sum().alias("set_val"),
                ]
            )
            .sort("Set Name")
        )

        for row in grouped_sets.iter_rows(named=True):
            s_name = row["Set Name"]
            s_qty = int(row["set_qty"])
            s_val = float(row["set_val"])
            label = f"Set Name : {s_name} ({s_qty:,} cards — ${s_val:,.2f})"
            set_summary_map[label] = label
            choice_to_set_name[label] = s_name

    inquiry_choices = []

    if selected_sport and selected_sport != "All":
        current_sport_label = (
            f"Current {selected_sport} Selection ({total_entries:,} cards — ${total_val:,.2f})"
        )
        choice_to_set_name[current_sport_label] = None
        inquiry_choices.append(current_sport_label)

    all_sports_label = (
        f"Entire Collection — All Sports ({all_sports_entries:,} cards — ${all_sports_val:,.2f})"
    )
    choice_to_set_name[all_sports_label] = None
    inquiry_choices.append(all_sports_label)

    inquiry_choices.extend(list(set_summary_map.keys()))

    inq_col1, inq_col2 = st.columns([2, 1])
    with inq_col1:
        selected_choice = st.selectbox(
            "Select Set, Current Sport, or Entire Collection (All Sports):",
            options=inquiry_choices,
        )
    with inq_col2:
        inquiry_action = st.radio(
            "Action:",
            options=["Request Hold", "Make Cash Offer"],
            horizontal=True,
        )

    offer_text = ""
    if inquiry_action == "Make Cash Offer":
        offer_amount = st.text_input(
            "Your Offer (optional, e.g. $65 or $1,200):",
            value="",
        ).strip()
        if offer_amount:
            offer_text = f" My offer is {offer_amount}."

    if selected_choice == all_sports_label:
        target_desc = all_sports_label
    elif selected_choice in set_summary_map:
        target_desc = set_summary_map[selected_choice]
    else:
        target_desc = selected_choice

    if inquiry_action == "Request Hold":
        generated_dm = (
            f"Hi Luis , interested in placing a hold on {target_desc} . "
            f"Let me know if it's available"
        )
    else:
        generated_dm = (
            f"Hi Luis , interested in {target_desc} .{offer_text} "
            f"Let me know if it's available"
        )

    st.text_area(
        "Copy and paste this message to send on Facebook:",
        value=generated_dm,
        height=80,
    )

    selected_set_name = choice_to_set_name.get(selected_choice)
    active_fb_url = (
        SET_MARKETPLACE_URLS.get(selected_set_name, DEFAULT_FB_MARKETPLACE_URL).strip()
        if selected_set_name
        else DEFAULT_FB_MARKETPLACE_URL.strip()
    )

    if active_fb_url:
        st.link_button("Open Facebook Marketplace Listing", active_fb_url)

# --- MAIN INVENTORY VIEW & METRICS ---
st.markdown("---")

col1, col2 = st.columns(2)
col1.metric("In-Stock Cards", f"{total_entries:,}")
col2.metric("Estimated Sale Value", f"${total_val:,.2f}")

st.markdown("---")

if len(filtered_df) > 0:
    chart_df = filtered_df.with_columns(
        pl.when(pl.col("Notes").str.contains(r"\bRC\b", literal=False))
        .then(pl.lit("Rookie Cards (RC)"))
        .when(pl.col("Notes").str.contains(r"\bHOF\b", literal=False))
        .then(pl.lit("Hall of Famers (HOF)"))
        .when(pl.col("Set Name").str.contains("1966|1968", literal=False))
        .then(pl.lit("Vintage Sets (1966/1968)"))
        .otherwise(pl.lit("Standard Inventory"))
        .alias("Card Tier")
    )

    tier_summary = (
        chart_df.group_by("Card Tier")
        .agg(
            [
                pl.col("Total Value_Num").sum().alias("Total Value ($)"),
                pl.len().alias("Card Quantity"),
            ]
        )
        .sort("Total Value ($)", descending=True)
        .to_pandas()
    )

    with st.expander(
        "📊 Collection Breakdown by Tier (Quantities & Values)", expanded=False
    ):
        st.bar_chart(
            data=tier_summary,
            x="Card Tier",
            y=["Total Value ($)", "Card Quantity"],
            use_container_width=True,
        )
        st.dataframe(tier_summary, use_container_width=True, hide_index=True)

st.markdown("---")

display_cols = [
    c
    for c in [
        "Card Number",
        "Set Name",
        "Qty",
        "Player",
        "Team",
        "Sport",
        "Estimate Value",
        "Total Value",
        "Notes",
    ]
    if c in filtered_df.columns
]

st.dataframe(
    filtered_df.select(display_cols).to_pandas(),
    use_container_width=True,
    height=550,
)
