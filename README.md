Team memeber
1)Sanjiv Lama
2)Amshu Bhandari
3) Bhuwan Rai
# WasteWise AI: Industrial Waste Valorization

An interactive Streamlit prototype for exploring waste mineralization, reactor operating conditions, and estimated carbon removal. Choose a facility profile or enter a custom mix, adjust process assumptions, and review the resulting action plan and visual digital twin.

> **Prototype notice:** Results are model estimates for exploration, not engineering design guidance, verified carbon credits, or a substitute for laboratory and site-specific validation.

## Features

- **Facility profiles** with feedstock, product, and chemistry defaults for cement kiln dust, brick kiln bottom ash, and basalt quarry tailings.
- **Custom Mix analysis** using Gemini to suggest products and return a structured waste analysis.
- **Interactive controls** for daily feed, oxide content, flue-gas CO₂, catalyst, electricity grid, and economic assumptions.
- **Reactor optimization** that estimates water ratio, temperature, pressure, reaction time, CO₂ capture, energy use, and profit.
- **Live digital twin** animation reflecting the selected feedstock, product, and operating results.
- **Fleet analysis** for batches provided as a CSV file.
- **Carbon-removal summary** with a SHA-256 digest of the displayed record.

### Facility profiles

The following are starting values. Selecting a facility loads its profile; the user can adjust the operating controls.

| Facility | Feedstock | Product | CaO | MgO | Flue-gas CO₂ |
| --- | --- | --- | ---: | ---: | ---: |
| Hetauda Cement Plant | Cement kiln dust | Concrete blocks | 52.0% | 4.5% | 22.0% |
| Bhaktapur Brick Kiln | Brick kiln bottom ash | Eco-paver bricks | 18.0% | 6.0% | 14.0% |
| Bheri Basalt Quarry | Basalt quarry tailings | Carbonated aggregate | 11.0% | 9.5% | 18.0% |

The selected facility is manual; the app does not automatically assign a company to a custom waste.

## Requirements

- Python
- Streamlit 1.68 or newer
- A Gemini API key for the Custom Mix analysis feature

The app can be opened without a Gemini key, but submitting a Custom Mix for AI analysis requires one.

## Installation

From the project directory, create and activate a virtual environment, then install the packages used by the app:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install "streamlit>=1.68" numpy pandas plotly google-genai pydantic
```

## Configure Gemini

Set `GEMINI_API_KEY` in the environment:

```powershell
$env:GEMINI_API_KEY = "your-gemini-api-key"
```

Alternatively, create `.streamlit/secrets.toml` locally:

```toml
GEMINI_API_KEY = "your-gemini-api-key"
```

Keep API keys private. Do not commit `.streamlit/secrets.toml` or put credentials in source files.

## Run

From the directory containing `app.py` and `factory.html`:

```powershell
streamlit run app.py
```

Keep `factory.html` beside `app.py`; the app loads it to render the digital-twin animation.

## Using the app

1. Select a facility profile, or choose **Custom Mix** and enter one or more material/gas names.
2. Set the daily batch size and operating assumptions. Facility changes load that facility's CaO, MgO, and flue-gas CO₂ defaults.
3. Select a catalyst, power grid, and economic assumptions to calculate an optimized recipe.
4. Review the action plan, charts, animation, fleet results, carbon-removal record, and chemistry details.
5. For **Custom Mix**, submit the names to request an AI analysis. Gas-mix sliders represent each entry's percentage share; their values should total 100%.

### Custom gas-mix behavior

The Custom Mix gas percentages are currently **display and input summaries only**. They do not feed a gas-separation, methane-conversion, or other gas-treatment model. The existing mineralization optimizer remains separate and uses the CaO/MgO and chimney-CO₂ inputs in the collapsed **Mineralization model inputs** section.

## Controls: what they do and why

### 2. Bio-Mineralization & Grid

#### Catalyst Mode

The catalyst setting selects the modeled reaction pathway and changes the temperature and pressure options considered by the optimizer.

- **Thermal-Chemical (Standard 65°C):** uses the model's non-biological, heat-driven pathway.
- **Carbonic Anhydrase Enzyme (34°C):** models enzyme-assisted CO₂ hydration at a lower operating temperature, including the modeled enzyme cost.
- **Sporosarcina Bacteria (30°C):** models a microbial pathway, including the modeled culture cost and product-strength assumption.

These are simplified scenario assumptions, not measured performance guarantees. Comparing modes helps show how catalyst choice may affect capture, energy use, estimated cost, and product strength.

#### Power Grid

The selected grid supplies the emissions factor used to estimate CO₂ produced by process electricity. The current presets are:

| Grid | Modeled emissions factor |
| --- | ---: |
| Nepal Clean Hydro Grid | 0.02 kg CO₂/kWh |
| On-Site Solar Microgrid | 0.00 kg CO₂/kWh |
| Regional Coal-Heavy Grid | 0.82 kg CO₂/kWh |

The factor is used to subtract estimated energy-related emissions from gross mineralized CO₂. This makes the net-removal estimate sensitive to the assumed electricity source.

### 3. Economics

- **Carbon Credit ($/ton CO₂):** assumed value per ton of net CO₂ removal. It contributes to the optimizer's estimated revenue.
- **Electricity Cost ($/kWh):** assumed price per unit of reactor energy. It contributes to estimated operating costs.

Together with the facility's product-value assumption and any modeled catalyst cost, these inputs let the optimizer compare candidate recipes by estimated profit. They are editable scenario inputs, not live market prices or quotes.

## Dashboard and analysis tabs

### Optimal Action Plan

The action plan summarizes the best recipe found in the optimizer's search for the selected feedstock, catalyst, grid, and economic assumptions. It reports target temperature, water ratio and amount, injection pressure, reaction time, estimated net CO₂ locked, and estimated profit. Facility changes reload that facility's composition defaults and recalculate the plan.

Water is included because the current facility profiles model solid-waste mineral carbonation, where water supports hydration and dissolution of reactive oxides. The Custom Mix gas sliders are separate from this calculation, as described above.

### 📊 Live Optimizer & Charts

- **Unoptimized vs. AI-Optimized CO₂ Capture** compares the model's baseline case with the selected optimized recipe.
- **Reaction Curve Over Time** estimates net CO₂ capture over a range of reaction durations using the current recipe.
- The summary below the charts restates the modeled daily feed, product, operating conditions, removal, and profit.

These views help compare scenarios and understand how the recipe affects modeled removal; they are not process measurements.

### 📂 Multi-Batch Fleet (CSV)

The fleet view optimizes each CSV row using its feed amount and chemistry, then reports estimated operating conditions, net CO₂, and profit by batch. It also totals fleet removal and estimated profit. This is useful for comparing multiple batches under the currently selected catalyst, grid, and economics.

### 📜 dMRV Carbon Certificate

This view assembles a timestamped summary of the selected facility, feedstock, product, modeled removal, and catalyst, then displays its SHA-256 digest. The digest can help identify changes to that summary; it does **not** independently verify the measurements or issue, register, or certify carbon credits.

### 🧪 Product & Bio-Mineralization Chemistry

This view explains the selected feedstock and product, shows the carbonation reaction, and describes the modeled leaching, CO₂ dissolution/catalysis, and curing steps. The selected catalyst changes the mechanism description. The underlying Ca/Mg carbonation reaction is shared by the solid-waste facility profiles; the feedstock and product descriptions change with the selected facility.

## Fleet CSV format

Upload a CSV with these columns:

```text
Batch_ID,Waste_Tons,CaO_pct,MgO_pct,CO2_Conc_pct
```

Each row is optimized as a separate batch. Numeric columns should contain valid numeric values and percentages should use percentage points (for example, `22.0` for 22%).

## Model notes

- Custom Mix analysis uses the `gemini-3.5-flash-lite` model and retries temporary Gemini `503 UNAVAILABLE` responses up to three attempts.
- The displayed SHA-256 digest is generated from the app's summary record. It is not a blockchain transaction, third-party verification, or carbon-credit issuance.
- Optimizer outputs depend on the app's simplified assumptions and user-provided inputs. Validate feedstock composition, process conditions, emissions factors, costs, and product properties before operational use.

## Project files

```text
app.py        Streamlit interface, analysis, simulation, and optimization
factory.html  Animated digital-twin visualization
```
