import os
import json
import time
import urllib.parse
import hashlib
from datetime import datetime
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from streamlit.errors import StreamlitSecretNotFoundError
from pydantic import BaseModel, Field
from google import genai
from google.genai import types

st.set_page_config(page_title="WasteWise AI | Industrial Waste Valorization", layout="wide")

st.markdown("""
<style>
div[data-testid="stMetric"] {
    background-color: #1E293B;
    border: 1px solid #334155;
    padding: 16px;
    border-radius: 12px;
    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.25);
}
div[data-testid="stMetricLabel"] { color: #94A3B8 !important; font-weight: 600 !important; }
div[data-testid="stMetricValue"] { color: #F8FAFC !important; }
h1 { color: #10B981 !important; font-weight: 800 !important; }
</style>
""", unsafe_allow_html=True)

if "custom_waste_count" not in st.session_state:
    st.session_state.custom_waste_count = 1
if "ai_result" not in st.session_state:
    st.session_state.ai_result = None

class WasteAnalysis(BaseModel):
    what_can_be_made: list[str]
    what_cannot_be_made: list[str]
    technical_summary: str
    best_recommendation: str
    recommended_product: str
    shape_key: str = Field(description="One of: blocks, pavers, aggregate, custom")
    cao_pct: float
    mgo_pct: float
    value_per_ton: float
    chemistry_title: str
    chemistry_description: str
    latex_equation: str
def run_gemini_analysis(wastes: list[str], co2_pct: float, waste_tons: float) -> WasteAnalysis:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        try:
            api_key = st.secrets.get("GEMINI_API_KEY", "").strip()
        except StreamlitSecretNotFoundError as exc:
            if exc.error_id != "no-secrets-found":
                raise
            api_key = ""
    if not api_key:
        raise ValueError(
            "GEMINI_API_KEY not found. Create C:\\app demo - Copy - Copy\\carbon_rock_ai\\.streamlit\\secrets.toml "
            "with: GEMINI_API_KEY = \"your-key\""
        )
    client = genai.Client(api_key=api_key)
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"Analyze CO2 bio-mineralization of wastes: {wastes} ({waste_tons} t/day, {co2_pct}% CO2). Pick the best product for profit and pollution reduction.",
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=WasteAnalysis,
                ),
            )
            return response.parsed
        except genai.errors.APIError as exc:
            if exc.code != 503 and exc.status != "UNAVAILABLE":
                raise
            if attempt == 2:
                raise RuntimeError(
                    f"Gemini remained unavailable after 3 attempts: {exc}"
                ) from exc
            time.sleep(2 ** attempt)

    raise RuntimeError("Gemini analysis ended without a response.")

def calculate_max_co2_capacity(cao_pct, mgo_pct, waste_tons):
    return (waste_tons * cao_pct / 100.0) * (44.01 / 56.08) + (waste_tons * mgo_pct / 100.0) * (44.01 / 40.30)

def simulate_reactor_batch(cao_pct, mgo_pct, waste_tons, co2_conc_pct, temp_c, water_ratio, pressure_bar, time_hrs, bio_catalyst="none", grid_ef=0.02):
    max_co2 = calculate_max_co2_capacity(cao_pct, mgo_pct, waste_tons)
    if bio_catalyst == "enzyme":
        temp_factor = np.exp(-((temp_c - 34.0) ** 2) / (2 * 12.0 ** 2))
        pressure_factor = 1.0 - np.exp(-1.35 * pressure_bar)
        rate_boost, bio_cost, mpa = 0.72, waste_tons * 2.20, 24.5
    elif bio_catalyst == "bacteria":
        temp_factor = np.exp(-((temp_c - 30.0) ** 2) / (2 * 10.0 ** 2))
        pressure_factor = 1.0 - np.exp(-1.50 * pressure_bar)
        rate_boost, bio_cost, mpa = 0.65, waste_tons * 1.60, 28.0
    else:
        temp_factor = np.exp(-((temp_c - 65.0) ** 2) / (2 * 22.0 ** 2))
        pressure_factor = 1.0 - np.exp(-0.60 * pressure_bar)
        rate_boost, bio_cost, mpa = 0.45, 0.0, 19.0

    water_factor = np.exp(-((water_ratio - 0.22) ** 2) / (2 * 0.09 ** 2))
    gas_factor = min(1.0, (co2_conc_pct / 20.0) ** 0.5)
    time_factor = 1.0 - np.exp(-rate_boost * time_hrs * (0.5 + 0.5 * temp_factor))

    efficiency = float(np.clip(0.93 * temp_factor * water_factor * pressure_factor * gas_factor * time_factor, 0.0, 0.95))
    gross_co2 = max_co2 * efficiency
    energy_kwh = waste_tons * (0.8 * max(0.0, temp_c - 25.0) + 12.0 * (pressure_bar - 1.0) + 1.5 * time_hrs)
    energy_co2 = (energy_kwh * grid_ef) / 1000.0
    net_co2 = max(0.0, gross_co2 - energy_co2)
    return efficiency, gross_co2, net_co2, energy_kwh, energy_co2, bio_cost, mpa

def optimize_recipe(cao_pct, mgo_pct, waste_tons, co2_conc_pct, carbon_price, elec_cost, bio_catalyst="none", grid_ef=0.02, product_val=10.0):
    best_score = -1e9
    best_params = None
    temps = (28.0, 34.0, 42.0) if bio_catalyst == "enzyme" else ((25.0, 30.0, 36.0) if bio_catalyst == "bacteria" else (45.0, 65.0, 85.0))
    pressures = (1.1, 1.5, 2.5) if bio_catalyst == "enzyme" else ((1.0, 1.3, 2.0) if bio_catalyst == "bacteria" else (1.5, 3.0, 5.0))

    for t in temps:
        for w in (0.15, 0.22, 0.30):
            for p in pressures:
                for hr in (2.0, 4.0, 6.0):
                    eff, gross, net_co2, kwh, e_co2, bio_cost, mpa = simulate_reactor_batch(
                        cao_pct, mgo_pct, waste_tons, co2_conc_pct, t, w, p, hr, bio_catalyst, grid_ef
                    )
                    bio_bonus = 2.0 if bio_catalyst != "none" else 0.0
                    agg_val = (waste_tons + net_co2) * (product_val + bio_bonus)
                    profit = (net_co2 * carbon_price) + agg_val - (kwh * elec_cost) - bio_cost
                    if profit > best_score:
                        best_score = profit
                        best_params = (t, w, p, hr, eff, gross, net_co2, kwh, e_co2, bio_cost, mpa, profit)
    return best_params

st.title("♻️ WasteWise AI: Industrial Waste Valorization")

FACTORIES = {
    "Hetauda Cement Plant (Low-Carbon Concrete Blocks)": (52.0, 4.5, 22.0, "Cement Kiln Dust", "Concrete Blocks", "blocks", 12.0),
    "Bhaktapur Brick Kiln (Carbon-Negative Pavers)": (18.0, 6.0, 14.0, "Brick Kiln Bottom Ash", "Eco-Paver Bricks", "pavers", 10.0),
    "Bheri Basalt Quarry (Road-Base Aggregate)": (11.0, 9.5, 18.0, "Basalt Quarry Tailings", "Carbonated Aggregate", "aggregate", 8.0),
    "Custom Mix": (30.0, 5.0, 18.0, "Custom Waste", "AI Product", "custom", 11.0),
}

BIO_MODES = {
    "Thermal-Chemical (Standard 65°C)": ("none", "THERMAL"),
    "🧬 Carbonic Anhydrase Enzyme (34°C)": ("enzyme", "BIO-ENZYME"),
    "🦠 Sporosarcina Bacteria (30°C • High Strength)": ("bacteria", "MICROBIAL"),
}

GRIDS = {
    "Nepal Clean Hydro Grid (0.02 kg/kWh)": ("Hydro Grid", 0.02),
    "On-Site Solar Microgrid (0.00 kg/kWh)": ("Solar Grid", 0.00),
    "Regional Coal-Heavy Grid (0.82 kg/kWh)": ("Coal Grid", 0.82),
}

def reset_factory_inputs():
    cao_pct, mgo_pct, co2_pct, *_ = FACTORIES[st.session_state.factory_choice]
    st.session_state.cao_pct = cao_pct
    st.session_state.mgo_pct = mgo_pct
    st.session_state.co2_conc_pct = co2_pct
    st.session_state.ai_result = None
    st.session_state.gas_mix_indices = ()

with st.sidebar:
    st.header("1. Factory & Waste Input")
    choice = st.selectbox(
        "Select Factory (Target Product)",
        tuple(FACTORIES.keys()),
        key="factory_choice",
        on_change=reset_factory_inputs,
    )
    def_cao, def_mgo, def_co2, waste_name, byproduct_name, shape_key, product_val = FACTORIES[choice]
    display_factory = choice.split(" (")[0]
    is_custom = choice == "Custom Mix"

    st.session_state.setdefault("waste_tons", 50)
    st.session_state.setdefault("cao_pct", def_cao)
    st.session_state.setdefault("mgo_pct", def_mgo)
    st.session_state.setdefault("co2_conc_pct", def_co2)

    chem_title = f"{display_factory}: {byproduct_name} from {waste_name}"
    chem_desc = (
        f"{display_factory} carbonates the reactive oxides in {waste_name} with dissolved CO₂, "
        f"forming minerals used to produce {byproduct_name}."
    )
    chem_eq = (
        rf"\text{{CaO in {waste_name}}} + \text{{CO}}_2 \rightarrow \text{{CaCO}}_3"
        r"\qquad"
        rf"\text{{MgO in {waste_name}}} + \text{{CO}}_2 \rightarrow \text{{MgCO}}_3"
    )

    if is_custom:
        entered_wastes = list()
        entered_waste_indices = list()
        for i in range(st.session_state.custom_waste_count):
            w_in = st.text_input(f"Waste #{i + 1}", key=f"w_{i}", placeholder="Enter waste material...")
            if w_in.strip():
                entered_wastes.append(w_in.strip())
                entered_waste_indices.append(i)

        c_add, c_sub = st.columns(2)
        with c_add:
            if st.button("➕ Add Tab", width="stretch"):
                st.session_state.custom_waste_count += 1
                st.rerun()
        with c_sub:
            submitted = st.button("🚀 Submit", type="primary", width="stretch")

        if submitted and entered_wastes:
            with st.spinner("Analyzing with Gemini AI..."):
                try:
                    res = run_gemini_analysis(
                        entered_wastes,
                        st.session_state.co2_conc_pct,
                        st.session_state.waste_tons,
                    )
                    st.session_state.ai_result = (entered_wastes, res)
                    st.session_state.cao_pct = float(np.clip(res.cao_pct, 5.0, 70.0))
                    st.session_state.mgo_pct = float(np.clip(res.mgo_pct, 1.0, 30.0))
                except Exception as exc:
                    st.error(f"AI Error: {exc}")

        if st.session_state.ai_result:
            saved_wastes, res = st.session_state.ai_result
            display_factory = "Custom AI Facility"
            waste_name = " + ".join(saved_wastes)
            byproduct_name = res.recommended_product
            shape_key = res.shape_key if res.shape_key in ("blocks", "pavers", "aggregate", "custom") else "custom"
            product_val = float(res.value_per_ton)
            def_cao = float(np.clip(res.cao_pct, 5.0, 70.0))
            def_mgo = float(np.clip(res.mgo_pct, 1.0, 30.0))
            chem_title = res.chemistry_title
            chem_desc = res.chemistry_description
            chem_eq = res.latex_equation

    st.info(f"🏭 **Waste:** {waste_name}\n\n📦 **Product:** {byproduct_name}")

    if is_custom:
        current_gas_indices = tuple(entered_waste_indices)
        if st.session_state.get("gas_mix_indices") != current_gas_indices:
            base_share, remainder = divmod(100, len(current_gas_indices)) if current_gas_indices else (0, 0)
            for position, index in enumerate(current_gas_indices):
                st.session_state[f"gas_pct_{index}"] = base_share + (position < remainder)
            st.session_state.gas_mix_indices = current_gas_indices
        batch_label = "Daily Gas Mix (Metric Tons)"
    else:
        batch_label = f"Daily {waste_name} Batch (Metric Tons)"

    waste_tons = st.slider(batch_label, 5, 200, key="waste_tons")
    gas_mix = list()
    if is_custom:
        if entered_wastes:
            for waste_index, gas_name in zip(entered_waste_indices, entered_wastes):
                key = f"gas_pct_{waste_index}"
                st.session_state.setdefault(key, 100 // len(entered_wastes))
                gas_pct = st.slider(
                    gas_name,
                    0,
                    100,
                    key=key,
                    format="%d%%",
                    help="Share of the total custom gas mix.",
                )
                gas_mix.append({"name": gas_name, "percent": gas_pct})

            mix_total = sum(item["percent"] for item in gas_mix)
            if mix_total != 100:
                st.warning(f"Gas mix percentages total {mix_total}%; adjust the sliders to total 100%.")
            else:
                st.caption("Gas mix total: 100%.")

        with st.expander("Mineralization model inputs (separate from the gas mix)"):
            st.caption("These settings are used by the existing mineralization calculation, not by the gas-mix sliders.")
            cao_pct = st.slider("Calcium Oxide (CaO %)", 5.0, 70.0, key="cao_pct")
            mgo_pct = st.slider("Magnesium Oxide (MgO %)", 1.0, 30.0, key="mgo_pct")
            co2_conc_pct = st.slider("Chimney Flue-Gas CO₂ (%)", 5.0, 40.0, key="co2_conc_pct")
    else:
        cao_pct = st.slider(f"{waste_name} CaO Content (%)", 5.0, 70.0, key="cao_pct")
        mgo_pct = st.slider(f"{waste_name} MgO Content (%)", 1.0, 30.0, key="mgo_pct")
        co2_conc_pct = st.slider("Chimney Flue-Gas CO₂ (%)", 5.0, 40.0, key="co2_conc_pct")

    st.header("2. Bio-Mineralization & Grid")
    bio_label = st.selectbox("Catalyst Mode", tuple(BIO_MODES.keys()))
    bio_catalyst, mode_tag = BIO_MODES[bio_label]
    grid_label = st.selectbox("Power Grid", tuple(GRIDS.keys()))
    grid_short, grid_ef = GRIDS[grid_label]

    st.header("3. Economics")
    carbon_price = st.number_input("Carbon Credit ($/ton CO₂)", value=85)
    elec_cost = st.number_input("Electricity Cost ($/kWh)", value=0.08)

if is_custom and st.session_state.ai_result:
    _, res = st.session_state.ai_result
    st.subheader("🤖 Gemini AI Analysis")
    col1, col2 = st.columns(2)
    with col1:
        st.success("✅ **What CAN Be Made**")
        for x in res.what_can_be_made:
            st.markdown(f"- {x}")
    with col2:
        st.error("🚫 **What CANNOT Be Made**")
        for x in res.what_cannot_be_made:
            st.markdown(f"- {x}")
    st.info(f"**Summary:** {res.technical_summary}")
    st.warning(f"**Best Economic & Pollution Choice:** {res.best_recommendation}")
    st.divider()

opt_t, opt_w, opt_p, opt_hr, opt_eff, opt_gross, opt_net, opt_kwh, opt_eco2, opt_bio_cost, opt_mpa, opt_profit = optimize_recipe(
    cao_pct, mgo_pct, waste_tons, co2_conc_pct, carbon_price, elec_cost, bio_catalyst, grid_ef, product_val
)
_, _, base_net, _, _, _, _ = simulate_reactor_batch(cao_pct, mgo_pct, waste_tons, co2_conc_pct, 25.0, 0.10, 1.0, 2.0, "none", grid_ef)

with open("factory.html", "r", encoding="utf-8") as f:
    raw_html = f.read()

params = urllib.parse.urlencode({
    "factory": display_factory,
    "wasteName": waste_name,
    "gasMix": json.dumps(gas_mix, separators=(",", ":")),
    "byproduct": byproduct_name,
    "shape": shape_key,
    "waste": waste_tons,
    "cao": cao_pct,
    "mgo": mgo_pct,
    "co2": co2_conc_pct,
    "temp": opt_t,
    "waterPct": round(opt_w * 100, 0),
    "waterTons": round(waste_tons * opt_w, 1),
    "press": opt_p,
    "hrs": opt_hr,
    "netCo2": round(opt_net, 2),
    "outTons": round(waste_tons + opt_net, 1),
    "profit": round(opt_profit, 0),
    "mode": mode_tag,
    "mpa": opt_mpa,
    "grid": grid_short,
    "credit": carbon_price,
    "elec": elec_cost
})
components.html(raw_html.replace("window.location.search", f"'?{params}'"), height=305)

st.subheader(f"✅ Optimal Action Plan: Producing {byproduct_name}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("🌡️ Target Reactor Temp", f"{opt_t:.0f} °C", f"{opt_mpa} MPa {byproduct_name}")
c2.metric("💧 Water-to-Dust Ratio", f"{opt_w*100:.0f}%", f"{waste_tons * opt_w:.1f} tons water")
c3.metric("⚙️ Gas Injection Pressure", f"{opt_p:.1f} bar", f"For {opt_hr:.1f} hours")
c4.metric("🪨 Net CO₂ Locked Forever", f"{opt_net:.2f} tons/day", f"+{opt_net - base_net:.2f}t vs unoptimized")

st.divider()

tab1, tab2, tab3, tab4 = st.tabs((
    "📊 Live Optimizer & Charts",
    "📂 Multi-Batch Fleet (CSV)",
    "📜 dMRV Carbon Certificate",
    "🧪 Product & Bio-Mineralization Chemistry"
))

with tab1:
    col_left, col_right = st.columns(2)
    with col_left:
        st.subheader("📊 Unoptimized vs. AI-Optimized CO₂ Capture")
        fig_bar = go.Figure(data=(
            go.Bar(name="Unoptimized (Ambient)", x=("Daily CO₂ Locked (Tons)",), y=(base_net,), marker_color="#94A3B8"),
            go.Bar(name="Optimized Recipe", x=("Daily CO₂ Locked (Tons)",), y=(opt_net,), marker_color="#10B981")
        ))
        fig_bar.update_layout(barmode="group", height=350)
        st.plotly_chart(fig_bar, width="stretch")

    with col_right:
        st.subheader("📈 Reaction Curve Over Time")
        hours = np.linspace(0.5, 8.0, 20)
        curve_co2 = tuple(
            simulate_reactor_batch(cao_pct, mgo_pct, waste_tons, co2_conc_pct, opt_t, opt_w, opt_p, float(h), bio_catalyst, grid_ef)[2]
            for h in hours
        )
        fig_line = go.Figure(data=go.Scatter(x=hours, y=curve_co2, mode="lines+markers", line=dict(color="#10B981", width=3)))
        fig_line.update_layout(xaxis_title="Reaction Time (Hours)", yaxis_title="Net CO₂ Locked (Tons)", height=350)
        st.plotly_chart(fig_line, width="stretch")

    st.info(
        f"**Summary Output:** **{display_factory}** converts **{waste_tons} tons** of **{waste_name}** + **{waste_tons * opt_w:.1f} tons water** "
        f"at **{opt_t}°C** and **{opt_p} bar** for **{opt_hr} hours** ({bio_label}) into **{waste_tons + opt_net:.1f} tons of {byproduct_name}**, "
        f"permanently locking **{opt_net:.2f} tons CO₂/day** and generating **${opt_profit:,.0f}/day**."
    )

with tab2:
    st.subheader("📂 Multi-Batch Industrial Fleet Optimizer")
    sample_df = pd.DataFrame({
        "Batch_ID": ("HTD-CEM-01", "BKT-BRK-02", "BHR-BAS-03", "BRG-SLG-04", "LAL-ASH-05"),
        "Waste_Tons": (80, 45, 110, 60, 50),
        "CaO_pct": (52.0, 18.0, 11.0, 42.0, 21.0),
        "MgO_pct": (4.5, 6.0, 9.5, 8.0, 5.5),
        "CO2_Conc_pct": (22.0, 14.0, 18.0, 20.0, 15.0),
    })
    uploaded_file = st.file_uploader("Upload Fleet CSV", type=("csv",))
    fleet_df = pd.read_csv(uploaded_file) if uploaded_file is not None else sample_df

    results = list()
    for _, row in fleet_df.iterrows():
        b_t, b_w, b_p, b_hr, _, _, b_net, _, _, _, b_mpa, b_prof = optimize_recipe(
            row["CaO_pct"], row["MgO_pct"], row["Waste_Tons"], row["CO2_Conc_pct"],
            carbon_price, elec_cost, bio_catalyst, grid_ef, product_val
        )
        results.append({
            "Batch_ID": row["Batch_ID"],
            "Waste (t)": row["Waste_Tons"],
            "Temp (°C)": b_t,
            "Water (t)": round(row["Waste_Tons"] * b_w, 1),
            "Pressure (bar)": b_p,
            "Time (hrs)": b_hr,
            "Strength (MPa)": b_mpa,
            "Net CO₂ (t)": round(b_net, 2),
            "Est. Profit ($)": round(b_prof, 2)
        })

    res_df = pd.DataFrame(results)
    st.dataframe(res_df, width="stretch")
    st.metric("Total Fleet Net CO₂ Locked", f"{res_df['Net CO₂ (t)'].sum():.2f} tons/day", f"${res_df['Est. Profit ($)'].sum():,.2f} total daily profit")

with tab3:
    st.subheader("📜 Digital MRV (dMRV) Carbon Removal Certificate")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S UTC")
    raw_record = f"{timestamp}|{display_factory}|{waste_name}|{byproduct_name}|{waste_tons}|{opt_net:.4f}|{mode_tag}"
    cert_hash = hashlib.sha256(raw_record.encode()).hexdigest()

    st.success(f"**Cryptographic Ledger Hash (SHA-256):** `{cert_hash}`")
    col_a, col_b = st.columns(2)
    with col_a:
        st.write(f"**Timestamp:** {timestamp}")
        st.write(f"**Facility:** {display_factory}")
        st.write(f"**Waste Feedstock:** {waste_name} ({waste_tons} metric tons)")
        st.write(f"**Manufactured Product:** {byproduct_name} ({waste_tons + opt_net:.1f} tons @ {opt_mpa} MPa)")
    with col_b:
        st.write(f"**Catalyst Pathway:** {bio_label}")
        st.write(f"**Gross Mineralized CO₂:** {opt_gross:.2f} tons")
        st.write(f"**Process Energy Penalty:** -{opt_eco2:.3f} tons CO₂ ({opt_kwh:.1f} kWh)")
        st.write(f"**Verified Net Permanent Removal:** **{opt_net:.2f} tons CO₂**")

with tab4:
    st.subheader(f"🧪 Chemistry of Making {byproduct_name} from {waste_name}")
    st.info(f"**{chem_title}:** {chem_desc}")
    st.latex(chem_eq)

    st.divider()
    st.markdown(f"### Step-by-Step Reactor & Catalyst Mechanism ({bio_label})")

    col_c1, col_c2 = st.columns(2)
    with col_c1:
        st.markdown("#### 1. Alkaline Leaching & Hydration")
        st.markdown(f"Water ({opt_w*100:.0f}% ratio) hydrates reactive oxides inside **{waste_name}**, releasing divalent cations:")
        st.latex(r"\text{CaO} + \text{H}_2\text{O} \rightarrow \text{Ca}^{2+} + 2\text{OH}^-")
        st.latex(r"\text{MgO} + \text{H}_2\text{O} \rightarrow \text{Mg}^{2+} + 2\text{OH}^-")

    with col_c2:
        st.markdown("#### 2. CO₂ Dissolution & Bio-Catalysis")
        if bio_catalyst == "enzyme":
            st.markdown("**Carbonic Anhydrase (CA)** lowers activation energy at **34°C**, accelerating $\text{CO}_2$ hydration by $10^6\times$:")
            st.latex(r"\text{CO}_2 + \text{H}_2\text{O} \xrightarrow{\text{Zn}^{2+}\text{-CA Enzyme}} \text{HCO}_3^- + \text{H}^+")
        elif bio_catalyst == "bacteria":
            st.markdown("**Sporosarcina pasteurii** elevates local pH via ureolysis and provides negatively charged cell walls as nucleation templates (**28.0 MPa** strength):")
            st.latex(r"\text{CO(NH}_2)_2 + 2\text{H}_2\text{O} \xrightarrow{\text{Urease}} 2\text{NH}_4^+ + \text{CO}_3^{2-}")
        else:
            st.markdown("**Thermal-Pressure Kinetics** at **65°C** and elevated $\text{CO}_2$ partial pressure drive carbonic acid dissociation:")
            st.latex(r"\text{CO}_2(g) + \text{OH}^- \xrightarrow{\Delta, P} \text{HCO}_3^- \rightleftharpoons \text{CO}_3^{2-} + \text{H}^+")

    st.markdown(f"#### 3. Curing & Solidification into {byproduct_name}")
    st.markdown(fr"Carbonate ions ($\text{{CO}}_3^{{2-}}$) bind with $\text{{Ca}}^{{2+}}$ and $\text{{Mg}}^{{2+}}$ inside the press mold, locking **{opt_net:.2f} tons of CO₂/day** into permanent mineral crystals:")
    st.latex(r"\text{Ca}^{2+} + \text{Mg}^{2+} + 2\text{CO}_3^{2-} \rightarrow \text{CaCO}_3\text{ (Calcite)} + \text{MgCO}_3\text{ (Magnesite)}")
