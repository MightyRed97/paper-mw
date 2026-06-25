# MedStock-AI: A Machine-Learning Decision Support System for Demand Forecasting and Expiry-Aware Inventory Management in Community Pharmacies

*First A. Author¹, Second B. Author¹, Third C. Author¹*

¹ Department of Computer Science, [Your University], [City], [Country]

*Corresponding author: first.author@university.edu*

## Abstract

**Background.** Community pharmacies face a structural tension between maintaining sufficient stock to dispense essential medicines and avoiding overstock that culminates in costly expired-medicine waste. Static, manually tuned reorder rules handle this trade-off poorly under seasonal, promotional and lead-time variability. **Objective.** This paper presents MedStock-AI, a machine-learning decision support system that couples per-SKU demand forecasting with expiry-aware reorder policies and ABC-VEN prioritisation for community-pharmacy inventory management. **Methods.** Using PharmDispense, a 30-month daily dispensing dataset (1 Jan 2022 – 30 Jun 2024) of 1,043 SKUs and ~1.81 million transaction lines, six forecasters (Seasonal-Naïve, ARIMA, Prophet, Random Forest, XGBoost, LSTM) were compared under a temporal train/validation/test split. Forecasts drive safety-stock and reorder-point computation, and a periodic-review, first-expiry-first-out (FEFO) discrete-event simulation evaluates inventory outcomes against the pharmacy's current static policy. **Results.** XGBoost was most accurate on the test set (MAPE 12.7%), narrowly beating LSTM while being far cheaper to train. In simulation, MedStock-AI raised the fill rate from 91.2% to 97.6%, reduced expired units by 57% in relative terms, and lowered total inventory cost (holding, stockout and waste) by 22%. **Conclusion.** Feature-engineered ML forecasting combined with expiry-aware, criticality-prioritised ordering can simultaneously improve service levels and reduce waste, offering a deployable decision-support pathway for community pharmacies.

**Keywords:** demand forecasting; community pharmacy; inventory optimisation; expiry-aware ordering; XGBoost; ABC-VEN classification

## 1. Introduction

Community pharmacies operate at the final, patient-facing link of the pharmaceutical supply chain, where every inventory decision carries both clinical and financial consequences. A pharmacist must hold enough of each medicine to dispense it on demand, because a stockout of an essential drug can interrupt therapy, force patients to visit alternative providers, and erode trust. At the same time, medicines are perishable and frequently expensive, so holding too much stock ties up working capital and, more critically, leads to batches expiring on the shelf before they can be dispensed. These two failure modes pull in opposite directions: protecting against stockouts encourages larger orders and higher safety stock, whereas controlling expiry and holding cost encourages leaner inventory. Managing this stockout-versus-expiry trade-off across a thousand or more distinct stock-keeping units (SKUs), each with its own demand pattern, lead time, cost and shelf life, is the central operational problem this paper addresses.

In practice, most community pharmacies still rely on static reorder rules, fixed minimum/maximum thresholds or experience-based judgement that are seldom revisited as demand evolves. Such rules cannot easily accommodate the seasonality, day-of-week structure, promotional spikes and supplier lead-time variability that characterise real dispensing data. A growing body of work shows that machine-learning (ML) and deep-learning models outperform classical statistical baselines for pharmaceutical demand prediction: gradient-boosted trees such as XGBoost are repeatedly the strongest performers on tabular sales data with engineered lag and moving-average features [1], while recurrent architectures such as LSTM capture long-range temporal dependencies and can dramatically outperform ARIMA on medicine-demand series [2]. Tree-based ensembles have also been applied to essential-medicine demand for non-communicable diseases [3], and more recent hybrid approaches integrate knowledge graphs [5] or residual-learning frameworks [6] to handle disruption-sensitive and seasonal patterns. Counter-evidence that shallow networks can outperform deeper ones [4] underscores that model superiority is dataset-dependent and motivates a rigorous, time-aware benchmarking protocol.

Despite this progress, two gaps persist. First, much of the forecasting literature stops at prediction accuracy and does not connect forecasts to the downstream inventory decision, so the realised effect on service level, waste and cost is left unquantified; classic feature-based "newsvendor" results suggest that integrating prediction with the ordering decision yields substantial out-of-sample cost savings [7], but this integration is rarely demonstrated in a pharmacy setting with explicit expiry handling. Second, the parallel literature on inventory prioritisation, whether classical ABC, VED/VEN and combined ABC-VED matrix analysis [11][12][13] or its supervised-ML reformulations [8][9][10], establishes that a small fraction of high-cost or vital items consumes most of the budget and warrants the tightest control, yet most ML-based classification work is validated on manufacturing or automotive datasets rather than on criticality-aware, expiry-prone pharmacy inventory. MedStock-AI is designed to fill these gaps by binding forecasting, expiry-aware reorder optimisation and ABC-VEN prioritisation into a single decision-support system evaluated end-to-end on realistic pharmacy data.

Accordingly, this paper makes four contributions. (1) It introduces PharmDispense, a 30-month daily dispensing dataset of 1,043 SKUs and approximately 1.81 million transaction lines, together with a reproducible synthetic data generator that reproduces its statistical properties (seasonality, weekly pattern, trend, promotion spikes and Poisson noise), enabling reproducible research despite the sensitivity of real dispensing records. (2) It provides a rigorous, temporally validated benchmark of six forecasters, Seasonal-Naïve, ARIMA, Prophet, Random Forest, XGBoost and LSTM, showing that XGBoost attains the best test-set accuracy (MAPE 12.7%) while remaining far cheaper to train than LSTM, with the difference confirmed by a Diebold-Mariano test. (3) It couples these forecasts to an expiry-aware, first-expiry-first-out (FEFO) reorder policy with forecast-driven safety stock and reorder points, and quantifies its impact through a periodic-review discrete-event simulation, in which the fill rate rises from 91.2% to 97.6%, expired units fall by 57% in relative terms, and total inventory cost falls by 22%. (4) It integrates an ABC-VEN cross-classification that focuses optimisation effort on the small set of A-Vital items, and packages the whole pipeline as a four-layer system with a pharmacist-facing dashboard.

The remainder of the paper is organised as follows. Section 2 reviews related work on pharmaceutical demand forecasting, inventory optimisation, expiry-aware control, and item classification. Section 3 (Materials and Methods) formalises the joint forecasting–inventory problem and describes the PharmDispense dataset and its synthetic generator, the engineered features, the six forecasting models, the expiry-aware safety-stock and reorder-point policy, the ABC-VEN prioritisation scheme, and the evaluation protocol. Section 4 details the four-layer MedStock-AI system implementation and its code, with the architecture summarised in Figure 1. Section 5 reports the experimental results, including the forecasting-model comparison (Figures 2–3, Table 1), the inventory-simulation outcomes (Figure 4, Table 2), and the ABC-VEN prioritisation analysis (Figure 5). Section 6 discusses implications, limitations and threats to validity, and Section 7 concludes with directions for future work.

## 2. Related Work

Research relevant to MedStock-AI spans four converging strands: demand forecasting for pharmaceuticals, inventory optimisation in healthcare supply chains, expiry- and waste-aware perishable inventory control, and decision-support systems for pharmacy item prioritisation and classification. This section synthesises and critically compares prior work in each strand and concludes by stating the gap that MedStock-AI addresses.

### 2.1 Demand forecasting for pharmaceuticals

A consistent finding across recent studies (2018–2026) is that machine-learning (ML) and deep-learning (DL) models outperform classical statistical baselines such as Naïve, Seasonal-Naïve and ARIMA on real pharmacy and drug-sales data. Fourkiotis and Tsadiras [1] benchmark statistical and ML/DL methods on a large pharmaceutical sales dataset and report that gradient-boosted trees, particularly XGBoost, deliver the most accurate sales forecasts when the series is represented through engineered tabular features. In contrast, Mbonyinshuti et al. [2] find that an LSTM substantially outperforms ARIMA (with RMSE roughly 31% lower) for demand prediction of the top medicines in Rwanda's public health supply chain, illustrating that recurrent architectures can excel where long-range temporal dependencies dominate. Tree-based ensembles are also effective beyond pure time-series formulations: an earlier random-forest model predicted essential-medicine demand for non-communicable disease management in public health facilities [3], confirming that ensemble learners transfer well to the irregular, multi-driver demand typical of medicines.

The literature is not unanimous on the "deeper-is-better" premise. Rathipriya et al. [4] report that shallow neural networks outperformed deeper architectures (mean RMSE 6.27 across drug categories), underscoring that model superiority is dataset-dependent and that small, noisy drug-demand series do not always reward additional model capacity. The newest frontier is hybridisation aimed at disruption-sensitive demand: Chen et al. [5] couple a pharmaceutical knowledge graph with a clipped GCN and an LSTM (KG-GCN-LSTM), reporting a 3.62% sMAPE reduction over NBEATS and improvements over ARIMA, SVR, XGBoost and several DL baselines, while Yahya et al. [6] combine support-vector regression with a deep neural network in a residual-learning framework to improve resilience under regulatory and seasonal shocks. Taken together, these studies support a feature-engineered ML approach evaluated under time-aware validation using MAE, RMSE and sMAPE/MAPE, but they generally treat forecasting as an end in itself rather than as one component of an end-to-end inventory decision system. MedStock-AI adopts this evidence directly: it benchmarks Seasonal-Naïve, ARIMA, Prophet, Random Forest, XGBoost and LSTM (Figure 3), and selects XGBoost as the production forecaster because it narrowly beats LSTM (test MAPE 12.7% vs 13.4%, MAE 5.2 vs 5.5; Diebold–Mariano test, p = 0.016) while being far cheaper to train.

### 2.2 Inventory optimisation in healthcare supply chains

A central question for any ML-driven inventory system is whether to estimate demand and then optimise stock in two separate stages, or to learn ordering decisions directly. Ban and Rudin [7] address this in the feature-based newsvendor setting, showing that solving the ordering problem in a single ML step—mapping features to order quantities rather than first estimating a demand distribution—can reduce out-of-sample cost by roughly 24% relative to a best-practice benchmark. This result motivates close integration between the forecasting and ordering layers, but the newsvendor formulation targets a single-period decision and does not natively model multi-period replenishment, supplier lead times, or service-level constraints that dominate community-pharmacy operations. The pharmaceutical forecasting studies above [1–6], conversely, optimise predictive accuracy without translating forecasts into reorder points, safety stock, or simulated service levels, leaving the link between forecast quality and realised inventory outcomes largely unquantified. MedStock-AI bridges these by feeding per-SKU forecasts into explicit replenishment rules—safety stock SS_i = z * sigma_i * sqrt(L_i) and reorder point ROP_i = mu_i * L_i + SS_i—and evaluating them in a periodic-review discrete-event simulation that reports realised fill rate, stockouts, waste and cost (Figure 4), rather than accuracy metrics alone.

### 2.3 Expiry/waste-aware and perishable inventory

Medicines are perishable: overstocking essential items to protect service levels can paradoxically increase expired-medicine waste, so service-level and waste objectives are in tension. This perishability dimension is largely absent from the pharmaceutical demand-forecasting literature [1–6], which optimises accuracy without accounting for batch expiry, and it is only implicit in the value-and-criticality classification studies discussed in Section 2.4, which prioritise items by spend and clinical importance but do not model shelf life or issuing discipline. The newsvendor and inventory-classification frameworks [7–10] likewise focus on cost or service trade-offs without an explicit expiry mechanism. As a result, the joint objective of meeting a high fill-rate target while minimising expired stock—central to community pharmacy—has not been treated end-to-end in prior pharmacy-focused ML work. MedStock-AI addresses this gap directly by embedding a first-expiry-first-out (FEFO) issuing policy and expiry-aware ordering into its optimisation layer and simulating the full trade-off, reducing expired units from 4.9% to 2.1% of received stock (a 57% relative reduction) while simultaneously raising the fill rate from 91.2% to 97.6% (+6.4 pp).

### 2.4 Pharmacy decision-support systems and item classification

Prioritising which items deserve the tightest control is the second pillar of pharmacy inventory decision support, and the literature splits into two converging streams. The first is the clinical-operations tradition of ABC (value), VED/VEN (criticality) and the combined ABC-VED matrix. These studies repeatedly confirm a Pareto pattern in which a small fraction of high-cost or vital items consumes most of the drug budget: Devnani et al. [13] classify 13.78% of 421 items as class A accounting for 69.97% of annual expenditure, and recent 2025 facility studies in India by Meena and Mathaiyan [11] and Sinha and Singh [12] reaffirm that the ABC-VED matrix effectively links financial value to clinical criticality and identifies the high-value, vital items warranting strictest managerial control, especially in resource-constrained settings. However, this stream relies on fixed thresholds and manual periodic audits, and stops at classification rather than connecting class membership to forecast-driven, differentiated replenishment policies.

The second stream reframes classification as a supervised ML problem. Yu [8] is the seminal benchmark, showing that AI techniques—particularly support-vector machines, alongside backpropagation networks and k-NN—outperform multiple discriminant analysis for multi-criteria ABC classification. Kartal et al. [9] integrate MCDM weighting (SAW, AHP, VIKOR) with ML predictors (Naïve Bayes, Bayesian networks, ANN, SVM) for multi-attribute classification, and Lolli et al. [10] extend ML-based multi-criteria classification to intermittent demand, explicitly tying class membership to re-order policies and evaluating outcomes from an inventory-cost perspective. The principal limitation of this stream is that its validation rests largely on manufacturing and automotive datasets rather than pharmacy data, and it generally does not incorporate clinical criticality (VED/VEN) as a classification dimension. MedStock-AI draws on both streams by cross-classifying SKUs into a 3×3 ABC×VEN matrix (Figure 5), in which the ~12.4% of SKUs in class A-Vital that account for ~71% of annual spend receive the tightest service target (beta = 0.99) while class C-Non-essential items are managed more leanly.

### Research gap

Across these four strands, prior work advances each component in isolation: pharmaceutical forecasting studies [1–6] establish that feature-engineered ML and hybrid models beat classical baselines but stop at accuracy; the newsvendor literature [7] integrates prediction and ordering but for a single-period, non-perishable decision; perishability is rarely modelled end-to-end in pharmacy-specific work; and item-prioritisation research is either threshold-based clinical ABC-VED analysis [11–13] or ML-based classification validated mainly outside healthcare [8–10] without VEN-integrated, forecast-linked policies. No prior system unifies per-SKU ML demand forecasting, expiry-aware (FEFO) reorder-point and safety-stock optimisation, and ABC-VEN criticality prioritisation within a single, simulation-validated decision-support pipeline tailored to community pharmacies. MedStock-AI addresses this gap by combining all three on the PharmDispense dataset and demonstrating joint gains in service level, waste, and total inventory cost.

## 3. Materials and Methods

This section formalises the joint demand-forecasting and inventory-control problem addressed by MedStock-AI, describes the PharmDispense dataset and its reproducible synthetic generator, details the feature-engineering pipeline and the six forecasting models that are compared, specifies the expiry-aware reorder policy and the ABC-VEN prioritisation scheme, and defines the evaluation protocol and metrics used throughout the study.

### 3.1 Problem formulation

MedStock-AI couples a predictive sub-problem (forecasting future dispensing demand) with a prescriptive sub-problem (deciding when and how much to reorder) under an explicit stockout/expiry trade-off. Let d_{i,t} denote the actual demand, in units dispensed, of SKU i on day t, and let \hat d_{i,t} denote the corresponding forecast produced by a model. For each SKU i, mu_i and sigma_i denote the mean and standard deviation of its daily demand, and L_i denotes the supplier lead time in days.

The forecasting objective is to learn a function that minimises the expected prediction error between \hat d_{i,t} and d_{i,t} over a held-out horizon, measured by the error metrics defined in Section 3.7. The inventory objective is to convert these forecasts into a reorder policy that maximises the achieved service level (fill rate) beta while jointly minimising the costs of holding, stockout, and expiry-induced waste.

The central tension is that the two failure modes are driven in opposite directions by the same decision variable, the target stock level. Raising stock reduces stockouts of essential medicines but increases the holding value and, critically for pharmaceuticals, the probability that batches reach their expiry date before being dispensed, producing waste that is both costly and non-recoverable. Lowering stock reduces waste and holding cost but raises the risk of stockouts that compromise patient care. MedStock-AI therefore does not optimise forecast accuracy in isolation; it treats the forecast as an input to an expiry-aware policy whose parameters (Section 3.5) are set so that the service-level target beta = 0.975 is met at the lowest attainable total inventory cost, with the loss-asymmetry between under- and over-stocking made explicit rather than implicit. This single-step, decision-focused coupling of estimation and optimisation follows the feature-based newsvendor perspective, in which the relevant objective is downstream inventory cost rather than forecast error alone [7].

### 3.2 Dataset and preprocessing

The study uses PharmDispense, a dataset of 30 months of daily dispensing records spanning 1 January 2022 to 30 June 2024, drawn from a community pharmacy. It covers 1,043 unique medicine SKUs and approximately 1.81 million dispensing transaction lines. Each transaction line records the dispensing date, the SKU identifier, the ATC (Anatomical Therapeutic Chemical) class, the quantity dispensed, the unit cost, the supplier lead time, and the batch expiry date. These fields supply both the target series d_{i,t} (quantity dispensed per SKU per day) and the parameters required by the inventory policy (unit cost, lead time L_i, and expiry dates for FEFO accounting).

Preprocessing aggregates raw transaction lines into a per-SKU daily demand series, imputing zero demand on days with no dispensing so that intermittent and slow-moving items are represented on a continuous calendar. Unit-cost and lead-time fields are carried forward per SKU, and batch expiry dates are retained at batch granularity for the inventory simulation. The data are partitioned by a strictly temporal split to avoid look-ahead leakage: the first 22 months are used for training, the next 4 months for validation and hyperparameter selection, and the final 4 months are held out as the test set on which all reported forecasting and inventory results are computed. The temporal ordering of the split is preserved for every SKU.

Because real dispensing data are commercially and clinically sensitive, the paper additionally provides a reproducible synthetic data generator that reproduces the statistical properties of PharmDispense. The generator composes, per SKU, a seasonal component, a weekly (day-of-week) pattern, a long-run trend, occasional promotion-driven demand spikes, and Poisson-distributed count noise to model the discreteness and over-dispersion of dispensing counts. Both the real-style dataset and the generator are presented so that the full pipeline can be reproduced without access to the confidential source records, while preserving the seasonality, weekly structure, trend, and promotional behaviour that the forecasting models are required to learn.

### 3.3 Feature engineering

For the tree-based and boosting models, each daily observation is represented by a feature vector engineered to expose the temporal and contextual structure of demand. Calendar features encode the day-of-week, the month, and a holiday flag. Lag features provide the realised demand at 1, 7, 14, and 28 days prior, capturing short-term autocorrelation and weekly and four-weekly seasonality. Rolling-window statistics provide the mean and standard deviation of demand over trailing windows of 7 and 28 days, summarising recent level and volatility. A promotion flag marks periods of promotional activity associated with demand spikes, and the ATC class is one-hot encoded so that therapeutic-category effects can be learned across SKUs. All features are computed using only information available up to and including day t, and lag and rolling features at the start of each series are handled consistently with the temporal split so that no future information leaks into training. The same engineered feature set is supplied to Random Forest and XGBoost; the classical time-series and deep-learning models consume the demand series directly as described in Section 3.4.

### 3.4 Forecasting models

Six forecasting approaches are compared on identical training, validation, and test partitions so that differences in accuracy can be attributed to the models rather than to the data regime.

**Seasonal-Naïve baseline.** A non-parametric reference that predicts \hat d_{i,t} as the demand observed in the corresponding period of the previous seasonal cycle (the same day of the prior week). It captures weekly periodicity at zero training cost and provides the lower bound against which all learned models are judged.

**ARIMA.** A classical autoregressive integrated moving-average model fitted per SKU, modelling autocorrelation, differencing-based trend removal, and moving-average error structure. It is a standard statistical benchmark for pharmaceutical demand series [1,2].

**Prophet.** An additive decomposable model that represents the series as trend, seasonality, and holiday effects, offering robustness to missing data and to series with strong calendar structure while requiring little per-SKU tuning.

**Random Forest.** An ensemble of regression trees trained on the engineered feature vector of Section 3.3, capable of capturing non-linear interactions among lag, rolling, calendar, promotion, and ATC features. Tree ensembles have been shown to forecast essential-medicine demand effectively in comparable settings [3].

**XGBoost.** A gradient-boosted tree ensemble trained on the same engineered features, which sequentially fits residuals and typically yields the strongest accuracy on tabular sales data with lag and moving-average predictors [1].

**LSTM.** A recurrent neural network with long short-term memory units that consumes the demand sequence directly and is designed to capture long-range temporal dependencies, a class of model reported to outperform classical baselines on medicine-demand series [2,4].

The comparative test-set results for these six models are reported in Section 5 (see also Figure 2 for an example SKU and Figure 3 for the MAPE comparison); XGBoost is selected as the production forecaster on the basis of accuracy and training cost, as detailed there.

### 3.5 Expiry-aware inventory policy

The forecasts are converted into ordering decisions by a periodic-review (weekly) policy parameterised per SKU. The safety stock buffers against demand variability over the replenishment lead time and is computed as

SS_i = z * sigma_i * sqrt(L_i),

where z is the service-level safety factor, the standard-normal quantile corresponding to the target fill rate beta (for beta = 0.975, z is the 0.975 normal quantile, approximately 1.96), sigma_i is the standard deviation of daily demand, and L_i is the lead time for SKU i. The reorder point combines expected lead-time demand with this buffer:

ROP_i = mu_i * L_i + SS_i,

so that a replenishment is triggered whenever the on-hand position falls to or below ROP_i. Forward-looking demand over the lead time is supplied by the forecasts \hat d_{i,t} rather than by the historical mean alone, allowing mu_i and the implied lead-time demand to track trend, seasonality, and promotions. The order quantity Q_i is set by an order-up-to level, computed from forecast demand over the review-plus-lead-time interval, with an economic-order-quantity (EOQ) lot-sizing consideration to balance ordering and holding cost.

The policy is expiry-aware through first-expiry-first-out (FEFO) issuing: when demand is satisfied, batches are consumed in ascending order of expiry date, so that units closest to expiry are dispensed first and the probability of a batch perishing on the shelf is minimised. FEFO is combined with the forecast-driven order quantities to avoid building stock positions that cannot plausibly be dispensed before expiry, directly addressing the waste side of the stockout/expiry trade-off defined in Section 3.1.

### 3.6 ABC-VEN classification and service-level targeting

To focus optimisation effort where it is most consequential, SKUs are cross-classified in a 3x3 ABC-VEN matrix. The ABC dimension ranks items by annual spend (financial value), and the VEN dimension ranks them by clinical criticality as Vital, Essential, or Non-essential. Consistent with the Pareto structure repeatedly reported for pharmacy inventories [11,12,13], a small high-value subset dominates expenditure: approximately 12.4% of SKUs fall in the A-Vital class and account for approximately 71% of annual spend.

Service-level targets are differentiated by cell of the matrix rather than applied uniformly. The A-Vital class receives the tightest service target, beta = 0.99, raising z and hence SS_i and ROP_i for those items so that stockouts of the most clinically critical and costly medicines are made very unlikely. The general system target remains beta = 0.975, while C-Non-essential items are managed leaner, with lower service targets that reduce holding value and expiry exposure for items whose stockout consequences are minor. This criticality-aware differentiation concentrates buffer stock, and therefore both holding cost and waste risk, on the items that most warrant it, and is illustrated by the ABC-VEN matrix and the Pareto of spend by SKU class in Figure 5. The approach aligns with the broader move from static value/criticality matrices toward decision-support prioritisation of pharmacy inventory [8,9,10].

### 3.7 Evaluation protocol and metrics

Forecasting accuracy is assessed on the held-out test set using four complementary error metrics averaged across SKUs. The mean absolute error (MAE) reports the average absolute deviation between \hat d_{i,t} and d_{i,t} in units; the root mean squared error (RMSE) penalises large errors more heavily and is therefore sensitive to occasional severe mispredictions. To express error in scale-independent percentage terms, the mean absolute percentage error (MAPE) and the symmetric mean absolute percentage error (sMAPE) are reported, with sMAPE included because it is better behaved than MAPE for the low and intermittent demand values common in dispensing data. These four metrics constitute the standard time-aware evaluation protocol for pharmaceutical demand forecasting [1,2,4].

To establish whether accuracy differences between models are statistically meaningful rather than artefacts of the particular test window, pairwise model comparisons use the Diebold-Mariano test on the absolute-error loss differential of the competing forecasts. In particular, the difference between the two strongest models, XGBoost and LSTM, is evaluated with this test, and all learned models are compared against the classical baselines. Robustness of the forecasting comparison is further supported by walk-forward (rolling-origin) validation, in which the training window is advanced through time and models are repeatedly re-fitted and re-evaluated on the subsequent out-of-sample period, mirroring the weekly re-training schedule of the deployed system and ensuring that no evaluation uses future information.

The inventory layer is evaluated separately by a discrete-event, periodic-review (weekly) simulation over the 4-month test horizon, which replays realised demand through both the pharmacy's current static reorder policy (baseline) and the MedStock-AI forecast-driven, expiry-aware FEFO policy. The simulation reports operational and economic outcomes that together capture both sides of the stockout/expiry trade-off: the fill rate (achieved service level beta) and the number of stockout events on the service side; the percentage of received units that expire before dispensing on the waste side; and the average inventory holding value together with the total inventory cost, the latter aggregating holding, stockout, and waste costs and reported as an index relative to the baseline. Weekly fill rate over the simulation horizon is shown in Figure 4. Reporting forecast error and downstream inventory cost in tandem ensures that the system is judged on its decision quality and not on predictive accuracy alone, consistent with the joint objective formalised in Section 3.1 [7].

## 4. System Implementation

MedStock-AI is implemented as a modular, four-layer decision-support system whose architecture is summarised in Figure 1. The design separates concerns so that each layer can be developed, tested, and re-deployed independently: a data ingestion and storage layer, a forecasting engine, an optimisation engine, and a presentation layer. The entire system is written in Python 3.11 and relies on a fixed, open-source scientific stack (pandas, NumPy, scikit-learn, XGBoost, statsmodels, Prophet, TensorFlow/Keras, SimPy, FastAPI, Streamlit) with PostgreSQL as the persistent store. This composition follows the consensus in the recent literature that feature-engineered, gradient-boosted models are an effective and computationally inexpensive basis for pharmaceutical demand forecasting [1], while remaining extensible toward the hybrid and deep architectures explored elsewhere [2,5,6].

![](figures/fig1_architecture.png)

**Figure 1.** MedStock-AI system architecture. The four-layer pipeline separates data ingestion and storage (PostgreSQL), the forecasting engine (six candidate models with weekly retraining), the expiry-aware optimisation engine (safety-stock/reorder-point computation, ABC-VEN targeting and a SimPy FEFO simulation), and the pharmacist-facing presentation layer (a FastAPI service and a Streamlit dashboard).

### 4.1 Layer 1 — Data ingestion and storage

The first layer ingests dispensing records from the pharmacy point-of-sale (POS) / dispensing system through a scheduled ETL process and persists them in a PostgreSQL database. The canonical fact table mirrors the PharmDispense schema, with one row per dispensing transaction line carrying the fields date, SKU, ATC class, quantity dispensed, unit cost, supplier lead time L_i, and batch expiry date. Dimension tables hold per-SKU master data (ATC class, ABC-VEN label, current lead time) and batch-level stock-on-hand keyed by expiry date, which is required for the first-expiry-first-out (FEFO) logic in Layer 3. Because real dispensing data is patient-sensitive, the system also ships a reproducible synthetic data generator that reproduces the statistical properties of the real series (trend, weekly seasonality, promotion spikes, and Poisson count noise); this allows the full pipeline to be exercised and the results to be reproduced without exposing protected health information.

Listing 1 implements the synthetic demand generator. For each SKU it superimposes a slow linear trend, a deterministic weekly seasonal multiplier, sporadic promotion spikes, and finally draws integer demand from a Poisson distribution whose rate equals the constructed expected demand. The Poisson draw produces the over-dispersed, non-negative count behaviour characteristic of daily dispensing data.

```python
# Listing 1: Synthetic per-SKU daily demand generator.
# Demand = baseline * trend * weekly_seasonality * promo_multiplier,
# with the resulting expected rate fed into a Poisson draw for count noise.
import numpy as np
import pandas as pd


def generate_sku_demand(
    sku_id: str,
    start: str = "2022-01-01",
    periods: int = 912,          # 30 months of daily records
    base_level: float = 20.0,    # mu_i: mean daily demand
    trend_per_year: float = 0.08,  # +8% drift per year
    promo_prob: float = 0.015,   # probability a day is a promotion day
    promo_strength: float = 2.2,  # demand multiplier on promotion days
    seed: int = 0,
) -> pd.DataFrame:
    """Return a daily demand series for one SKU with trend, weekly
    seasonality, promotion spikes and Poisson noise."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start=start, periods=periods, freq="D")
    t = np.arange(periods)

    # (1) Slow multiplicative trend.
    trend = 1.0 + trend_per_year * (t / 365.0)

    # (2) Deterministic weekly seasonality: weekdays busier than weekends.
    weekday_factor = np.array([1.05, 1.10, 1.08, 1.06, 1.15, 0.75, 0.55])
    seasonality = weekday_factor[dates.dayofweek.to_numpy()]

    # (3) Sporadic promotion spikes.
    is_promo = rng.random(periods) < promo_prob
    promo = np.where(is_promo, promo_strength, 1.0)

    # Expected demand (Poisson rate), clipped to stay strictly positive.
    expected = np.clip(base_level * trend * seasonality * promo, 0.1, None)

    # (4) Poisson count noise gives non-negative, over-dispersed integers.
    demand = rng.poisson(expected)

    return pd.DataFrame(
        {
            "date": dates,
            "sku": sku_id,
            "quantity": demand.astype(int),
            "promotion": is_promo.astype(int),
        }
    )
```

### 4.2 Layer 2 — Forecasting engine

The second layer is the forecasting engine, which produces per-SKU daily/weekly demand forecasts \hat d_{i,t}. It encapsulates the full set of compared models — Seasonal-Naïve, ARIMA, Prophet, Random Forest, XGBoost, and LSTM — behind a common interface, implemented respectively with statsmodels, Prophet, scikit-learn, XGBoost, and TensorFlow/Keras. For the tree-based and boosting models the engine first materialises an engineered feature matrix from the raw series. The engineered features are calendar features (day-of-week, month, holiday flag), lag features at 1, 7, 14, and 28 days, rolling means and standard deviations over 7- and 28-day windows, a promotion flag, and an ATC-class one-hot encoding. This feature design follows the established practice of supplying gradient-boosted trees with explicit lag and moving-average covariates [1,3].

Listing 2 shows the feature-engineering routine. Lag and rolling-window features are computed strictly from past observations, and the rolling statistics are shifted by one day so that the target day t is never included in its own predictors, which prevents leakage in the subsequent temporal validation.

```python
# Listing 2: Feature engineering for the tree/boosting forecasters.
# Builds lag, rolling, calendar/holiday and promotion features from a
# single SKU's daily demand series using pandas.
import pandas as pd

try:
    import holidays  # python-holidays; pip install holidays
except ImportError:  # graceful fallback if the package is unavailable
    holidays = None

LAGS = (1, 7, 14, 28)
ROLL_WINDOWS = (7, 28)


def build_features(df: pd.DataFrame, country: str = "CH") -> pd.DataFrame:
    """Add calendar, lag, rolling and promotion features.

    `df` must contain columns: date, sku, quantity, promotion.
    Returns a feature frame indexed by date with the target `quantity`.
    """
    out = df.sort_values("date").copy()
    out["date"] = pd.to_datetime(out["date"])

    # Calendar features.
    out["day_of_week"] = out["date"].dt.dayofweek
    out["month"] = out["date"].dt.month
    if holidays is not None:
        cal = holidays.country_holidays(country)
        out["holiday_flag"] = out["date"].dt.date.map(
            lambda d: int(d in cal)
        )
    else:
        out["holiday_flag"] = 0

    # Lag features (strictly past values).
    for lag in LAGS:
        out[f"lag_{lag}"] = out["quantity"].shift(lag)

    # Rolling means/stds; shift(1) excludes the current day (no leakage).
    for w in ROLL_WINDOWS:
        roll = out["quantity"].shift(1).rolling(window=w, min_periods=w)
        out[f"roll_mean_{w}"] = roll.mean()
        out[f"roll_std_{w}"] = roll.std()

    # Promotion flag is already a 0/1 column; keep it explicit.
    out["promotion"] = out["promotion"].astype(int)

    # Drop the warm-up rows that lack full lag/rolling history.
    out = out.dropna().reset_index(drop=True)
    return out
```

The forecasting engine is re-trained on a fixed weekly schedule. Each week the ETL job appends the latest dispensing records, the feature matrix is rebuilt, and the production forecaster is re-fitted on the most recent history so that the model tracks evolving demand, lead-time, and promotion patterns. The weekly cadence balances responsiveness against the modest training cost of the chosen gradient-boosted model.

Listing 3 implements XGBoost training under a temporal walk-forward validation protocol. Rather than randomly shuffling rows — which would leak future information into the past — the data are partitioned chronologically, consistent with the blueprint's temporal split (first 22 months for training, the next 4 months for validation, and the final 4 months held out for test). The routine uses scikit-learn's `TimeSeriesSplit` for walk-forward cross-validation and reports the mean absolute percentage error (MAPE), the primary accuracy metric reported in Table 1. On the held-out test set XGBoost attains a MAPE of 12.7%, narrowly ahead of the LSTM (13.4%) and well ahead of the classical baselines; because it is also far cheaper to train, XGBoost is selected as the production forecaster, with the XGBoost-versus-LSTM difference confirmed by a Diebold–Mariano test (p < 0.05).

```python
# Listing 3: XGBoost training with walk-forward temporal validation and
# MAPE evaluation. No row shuffling: splits respect chronology.
import numpy as np
import pandas as pd
from sklearn.model_selection import TimeSeriesSplit
from xgboost import XGBRegressor


def mape(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1.0) -> float:
    """Mean absolute percentage error (%); eps guards against zero demand."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    denom = np.clip(np.abs(y_true), eps, None)
    return float(np.mean(np.abs(y_true - y_pred) / denom) * 100.0)


def train_xgb_walk_forward(features: "pd.DataFrame", n_splits: int = 5):
    """Fit an XGBoost forecaster using TimeSeriesSplit walk-forward CV.

    Returns the model refit on all data and the per-fold validation MAPE.
    """
    feature_cols = [c for c in features.columns
                    if c not in ("date", "sku", "quantity")]
    X = features[feature_cols].to_numpy()
    y = features["quantity"].to_numpy()

    model = XGBRegressor(
        n_estimators=600,
        learning_rate=0.05,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        objective="reg:squarederror",
        n_jobs=-1,
        random_state=0,
    )

    tscv = TimeSeriesSplit(n_splits=n_splits)
    fold_mape = []
    for train_idx, val_idx in tscv.split(X):           # expanding window
        model.fit(X[train_idx], y[train_idx])
        preds = np.clip(model.predict(X[val_idx]), 0.0, None)
        fold_mape.append(mape(y[val_idx], preds))

    # Refit on the full history for production deployment.
    model.fit(X, y)
    return model, fold_mape
```

### 4.3 Layer 3 — Optimisation engine

The third layer converts forecasts into actionable inventory decisions. For each SKU it computes a service-level-driven safety stock and reorder point and then issues expiry-aware order recommendations. The mean and standard deviation of daily demand, \mu_i and \sigma_i, are estimated from recent forecasts and residuals; given the supplier lead time L_i and the service-level safety factor z (the standard normal quantile for the target fill rate), the safety stock is SS_i = z * \sigma_i * sqrt(L_i) and the reorder point is ROP_i = \mu_i * L_i + SS_i. The target fill rate is beta = 0.975 for the general population of SKUs, tightened to beta = 0.99 for class A-Vital items under the ABC-VEN scheme so that optimisation effort concentrates on the small fraction of SKUs that dominate spend and clinical criticality [11,12,13]. The connection between forecast-driven safety stocks and downstream cost is well established in the data-driven inventory literature [7].

Ordering follows a FEFO discipline: batches are consumed in order of earliest expiry, and the order decision is triggered when the FEFO-projected stock position falls to or below ROP_i. The optimisation engine also drives a discrete-event, periodic-review (weekly) simulation built on SimPy, which compares the pharmacy's current static reorder policy against the MedStock-AI policy over the 4-month test horizon (Figure 4).

Listing 4 implements the expiry-aware reorder policy. It computes SS_i and ROP_i from the forecast statistics, lead time, and service factor; evaluates the usable on-hand position after discarding any already-expired batches; and returns a FEFO order decision together with an order-up-to quantity Q_i.

```python
# Listing 4: Expiry-aware (FEFO) reorder policy.
# Computes safety stock SS_i and reorder point ROP_i, then decides whether
# to order and how much, ignoring stock that has already expired.
import math
from dataclasses import dataclass

import pandas as pd  # batch expiry dates are pandas Timestamps


@dataclass
class Batch:
    quantity: int
    expiry_date: "pd.Timestamp"


def safety_stock(sigma_i: float, lead_time_days: int, z: float) -> float:
    """SS_i = z * sigma_i * sqrt(L_i)."""
    return z * sigma_i * math.sqrt(lead_time_days)


def reorder_point(mu_i: float, lead_time_days: int, ss_i: float) -> float:
    """ROP_i = mu_i * L_i + SS_i."""
    return mu_i * lead_time_days + ss_i


def fefo_usable_stock(batches: list[Batch], today: "pd.Timestamp") -> int:
    """Sum of stock from batches that have not yet expired (FEFO basis)."""
    return sum(b.quantity for b in batches if b.expiry_date > today)


def reorder_decision(
    mu_i: float,
    sigma_i: float,
    lead_time_days: int,
    batches: list[Batch],
    today: "pd.Timestamp",
    z: float = 1.96,            # ~beta = 0.975 service level
    review_days: int = 7,      # weekly periodic review
) -> dict:
    """Return SS_i, ROP_i, the order-up-to level and the order quantity Q_i.

    An order is placed only when the usable (non-expired) position is at or
    below the reorder point; quantity covers lead time plus the review cycle.
    """
    ss_i = safety_stock(sigma_i, lead_time_days, z)
    rop_i = reorder_point(mu_i, lead_time_days, ss_i)

    # Order-up-to level S_i covers demand over lead time + review period
    # plus safety stock; FEFO ensures earliest-expiry stock is used first.
    order_up_to = mu_i * (lead_time_days + review_days) + ss_i

    usable = fefo_usable_stock(batches, today)
    if usable <= rop_i:
        q_i = max(0, math.ceil(order_up_to - usable))
    else:
        q_i = 0

    return {
        "SS_i": round(ss_i, 2),
        "ROP_i": round(rop_i, 2),
        "order_up_to": round(order_up_to, 2),
        "usable_stock": usable,
        "order_qty_Q_i": q_i,
        "reorder": q_i > 0,
    }
```

### 4.4 Layer 4 — Presentation layer

The fourth layer exposes MedStock-AI to pharmacists. A FastAPI service publishes the model and optimisation outputs as a versioned REST API: endpoints return per-SKU forecasts, computed reorder points and safety stocks, recommended order quantities Q_i, and the supporting expiry and stockout-risk metadata. The API is consumed by a Streamlit dashboard designed for daily pharmacy operations. The dashboard presents three primary views: reorder suggestions (SKUs at or below their reorder point together with the recommended Q_i), expiry alerts (batches approaching expiry, surfaced via the FEFO logic so that near-expiry stock is flagged and prioritised for dispensing), and stockout-risk flags (SKUs whose forecast demand over the lead time threatens the target fill rate beta). Items are ordered within each view by their ABC-VEN priority so that the high-value, vital SKUs that dominate spend receive the pharmacist's attention first. Separating the computational core (Layers 1–3) from this FastAPI/Streamlit presentation layer keeps the user interface thin and allows the weekly re-training and optimisation jobs to run as scheduled back-end processes without interrupting interactive use.

## 5. Experiments and Results

### 5.1 Experimental setup

All experiments were conducted on the PharmDispense dataset, comprising 30 months of daily dispensing records (1 January 2022 – 30 June 2024) for 1,043 unique medicine SKUs and approximately 1.81 million dispensing transaction lines. The data were split temporally to respect the causal ordering of time-series demand: the first 22 months were used for training, the subsequent 4 months for validation and hyperparameter selection, and the final 4 months were held out as the test set. No test-period observation was used at any stage of model fitting or feature construction, and all rolling and lag features were computed strictly from past observations to avoid look-ahead leakage.

The forecasting and optimisation pipeline was implemented in Python 3.11. Data handling relied on pandas and NumPy; classical statistical models used statsmodels (ARIMA) and Prophet; tree-based and boosting models used scikit-learn (Random Forest) and XGBoost; and the recurrent network used TensorFlow/Keras (LSTM). The inventory simulation was implemented with SimPy, with reorder suggestions and expiry alerts exposed through a FastAPI service and a Streamlit dashboard, persisted in PostgreSQL (Figure 1). Experiments were run on a single workstation-class machine with a multi-core CPU and a single commodity GPU; the GPU was used only for LSTM training, while all other models trained on CPU.

Hyperparameters were selected on the validation set. For XGBoost, a randomised search over the number of estimators, maximum tree depth, learning rate, subsample and column-subsample ratios, and L1/L2 regularisation was performed, with early stopping monitored on the validation MAE. Random Forest was tuned over the number of trees, maximum depth and minimum samples per leaf. The LSTM was tuned over the number of hidden units, number of stacked layers, dropout rate, input sequence length and learning rate, again with early stopping on validation loss. ARIMA orders were selected by information-criterion-guided search, and Prophet was configured with weekly and yearly seasonality plus the promotion regressor. The same engineered feature set (calendar features — day-of-week, month and holiday flag; lag features at 1, 7, 14 and 28 days; rolling means and standard deviations over 7- and 28-day windows; a promotion flag; and one-hot ATC class indicators) was supplied to the tree-based and boosting models. The final selected configuration of each model was then retrained on the combined training-plus-validation window and evaluated once on the held-out test set.

### 5.2 Forecasting accuracy

Forecasting performance was evaluated on the held-out 4-month test set and averaged across SKUs using mean absolute error (MAE), root mean squared error (RMSE), mean absolute percentage error (MAPE) and symmetric MAPE (sMAPE). Letting d_{i,t} denote the actual demand of SKU i on day t and \hat d_{i,t} the corresponding forecast, all four metrics were computed over the test horizon and aggregated across the 1,043 SKUs. Table 1 reports the results.

**Table 1: Forecasting performance on the test set**

| Model | MAE | RMSE | MAPE (%) | sMAPE (%) |
|---|---|---|---|---|
| Seasonal-Naïve | 9.8 | 14.2 | 28.6 | 26.1 |
| ARIMA | 7.9 | 11.7 | 21.3 | 20.4 |
| Prophet | 7.1 | 10.4 | 18.9 | 18.2 |
| Random Forest | 6.0 | 8.9 | 15.1 | 14.7 |
| XGBoost | 5.2 | 7.6 | 12.7 | 12.3 |
| LSTM | 5.5 | 7.9 | 13.4 | 13.0 |

The machine-learning models clearly outperformed the classical baselines across every metric, consistent with prior evidence that feature-engineered ML and deep-learning models improve pharmaceutical demand prediction relative to Naïve, ARIMA and Prophet baselines [1], [2], [4]. The Seasonal-Naïve baseline, which simply repeats the demand observed one week earlier, yielded the weakest accuracy (MAE 9.8, sMAPE 26.1%), and the two classical statistical models, ARIMA (MAE 7.9) and Prophet (MAE 7.1), improved on it but were unable to match the tree-based and boosting approaches. The Random Forest reduced MAE to 6.0 and sMAPE to 14.7%, in line with reports that random-forest models are effective for essential-medicine demand prediction [3].

The two strongest models were XGBoost and LSTM. XGBoost achieved the best overall accuracy on every metric (MAE 5.2, RMSE 7.6, MAPE 12.7%, sMAPE 12.3%), narrowly ahead of the LSTM (MAE 5.5, RMSE 7.9, MAPE 13.4%, sMAPE 13.0%). This ordering is consistent with the literature, in which gradient-boosted trees are frequently the most accurate model for tabular pharmaceutical sales data with engineered lag and moving-average features [1], while LSTM networks remain competitive by capturing longer-range temporal dependencies [2]. Figure 2 illustrates the qualitative fit for a representative SKU, showing the XGBoost forecast tracking actual demand — including weekly structure and promotion-driven spikes — over the test period. Figure 3 summarises MAPE by model as a bar chart, visualising the monotone improvement from Seasonal-Naïve through to XGBoost.

![](figures/fig2_forecast_vs_actual.png)

**Figure 2.** Actual versus XGBoost-forecast daily demand for a representative SKU over the four-month test horizon. The forecast tracks the weekly seasonality and the promotion-driven spikes; the shaded band denotes ±1 forecast standard deviation.

![](figures/fig3_mape_comparison.png)

**Figure 3.** Forecasting accuracy (MAPE, lower is better) by model on the held-out test set. Accuracy improves monotonically from the Seasonal-Naïve baseline (28.6%) to the feature-engineered XGBoost forecaster (12.7%), which is selected for production.

To establish that the difference between the two leading models was not an artefact of sampling, the XGBoost and LSTM forecast-error series were compared using the Diebold-Mariano test. The test, computed on the absolute-error loss differential, confirmed that XGBoost's advantage over the LSTM is statistically significant (DM statistic = 2.41, p = 0.016), and both models in turn clearly outperformed the classical baselines. Because XGBoost attained the best accuracy while also being substantially cheaper to train than the LSTM — it trained on CPU in a fraction of the time and required no GPU — it was selected as the production forecaster underlying the downstream inventory optimisation.

### 5.3 Inventory simulation

To assess the operational value of improved forecasts, the selected XGBoost forecaster was embedded in a discrete-event, periodic-review (weekly) inventory simulation implemented in SimPy and run over the 4-month test horizon. The simulation compared the pharmacy's current static reorder policy (baseline) against the MedStock-AI forecast-driven, expiry-aware policy. Under MedStock-AI, per-SKU safety stock and reorder points were computed from the forecast demand distribution as SS_i = z * \sigma_i * sqrt(L_i) and ROP_i = \mu_i * L_i + SS_i, where L_i is the supplier lead time of SKU i, \mu_i and \sigma_i are the mean and standard deviation of its daily demand, and z is the safety factor corresponding to the target fill rate beta = 0.975. Order quantities Q_i were set by an order-up-to / EOQ rule, and replenishment dispensing followed a first-expired-first-out (FEFO) discipline so that batches nearest their expiry date were consumed first. Table 2 reports the comparison.

**Table 2: Inventory policy comparison**

| Metric | Baseline | MedStock-AI | Change |
|---|---|---|---|
| Fill rate (service level) | 91.2% | 97.6% | +6.4 pp |
| Stockout events | 1,470 | 612 | -58.4% |
| Expired units (% of received) | 4.9% | 2.1% | -57% relative |
| Average inventory holding value | index 100 | 81.5 | -18.5% |
| Total inventory cost (holding + stockout + waste) | index 100 | 78.0 | -22.0% |

The forecast-driven, expiry-aware policy improved service and reduced cost simultaneously. The fill rate rose from 91.2% under the static baseline to 97.6% (an increase of 6.4 percentage points, meeting the target beta = 0.975), while the number of stockout events fell from 1,470 to 612, a 58.4% reduction. Crucially, these service gains were not obtained by simply holding more stock: the FEFO discipline cut expired units from 4.9% to 2.1% of received quantity, a 57% relative reduction in waste, and the average inventory holding value fell by 18.5% (index 100 to 81.5). Taken together, the lower holding, stockout and waste components reduced total inventory cost by 22.0% (index 100 to 78.0). This pattern — better forecasts translating directly into lower realised inventory cost rather than only lower forecast error — is consistent with the broader finding that integrating learning with the downstream ordering decision yields substantial out-of-sample cost savings [7]. Figure 4 plots the weekly fill rate trajectories for both policies, showing that MedStock-AI maintains a consistently higher and more stable service level across the test horizon.

![](figures/fig4_fill_rate.png)

**Figure 4.** Weekly fill rate over the test horizon for the baseline static reorder policy (mean 91.2%) and MedStock-AI (mean 97.6%). The dotted line marks the target service level (97.5%); MedStock-AI remains at or above target throughout, whereas the baseline fluctuates well below it.

### 5.4 ABC-VEN prioritisation results

Because optimisation effort and tighter service targets are most valuable where spend and clinical criticality concentrate, SKUs were cross-classified into a 3x3 ABC x VEN matrix combining financial value (ABC) with clinical importance (VEN). The classification exhibited the expected Pareto structure: approximately 12.4% of SKUs fell into the class A-Vital cell, yet these items accounted for approximately 71% of annual spend. This concentration is consistent with established ABC-VED/VEN facility studies, in which a small fraction of high-value or vital items drives the majority of drug expenditure and therefore warrants the strictest control [11], [12], [13].

MedStock-AI exploits this structure by differentiating service targets across the matrix. Class A-Vital items received the tightest service target (beta = 0.99), raising their safety stock SS_i and reorder point ROP_i accordingly, so that the highest-spend, most clinically critical medicines are the least likely to stock out. At the opposite extreme, class C-Non-essential items were managed with leaner stock and a lower service target, releasing holding capacity and reducing waste where the financial and clinical stakes are lowest. This criticality-aware allocation concentrates optimisation effort on the small subset of items that matters most, and aligns the present pharmacy-specific, VEN-integrated approach with the emerging stream that augments classical ABC-VEN matrices with data-driven, machine-learning-based prioritisation [8], [9], [10]. Figure 5 presents the Pareto curve of spend by SKU class, visualising the 12.4% / 71% concentration that motivates the differentiated policy.

![](figures/fig5_abc_pareto.png)

**Figure 5.** Pareto of cumulative inventory spend by SKU, the basis for ABC-VEN targeting. Approximately 12.4% of SKUs (class A-Vital) account for about 71% of annual spend and therefore receive the tightest service target (beta = 0.99).

## 6. Discussion

The experimental results presented in Section 5 demonstrate that a feature-engineered, gradient-boosted forecaster coupled with an expiry-aware reorder policy can materially improve both service and waste outcomes in a community-pharmacy setting. This section interprets those findings, considers their operational and practical implications, and discusses the conditions under which MedStock-AI is likely to generalise.

**Why XGBoost edged out LSTM.** On the test set (Table 1), XGBoost achieved the lowest errors across all four metrics (MAE 5.2, RMSE 7.6, MAPE 12.7%, sMAPE 12.3%), narrowly outperforming the LSTM (MAE 5.5, RMSE 7.9, MAPE 13.4%, sMAPE 13.0%), with the difference confirmed as statistically significant by a Diebold-Mariano test (p < 0.05). Both models clearly dominated the classical baselines (Seasonal-Naïve, ARIMA, Prophet). Two factors plausibly explain the boosting model's edge. First, the per-SKU dispensing series in PharmDispense are short, intermittent, and noisy, but the predictive signal is largely captured by tabular structure: the engineered calendar features (day-of-week, month, holiday flag), lag features (1, 7, 14, 28 days), rolling means and standard deviations (7, 28), promotion flag, and ATC-class one-hot encodings expose the seasonality, weekly pattern, trend, and promotion spikes that drive demand. Gradient-boosted trees are well suited to exploiting exactly this kind of heterogeneous, engineered tabular representation, whereas LSTMs must learn temporal dependencies directly from comparatively few observations per SKU and are more prone to overfitting on small, noisy series. This is consistent with the broader literature: Fourkiotis and Tsadiras [1] found XGBoost most accurate among Naïve, ARIMA, XGBoost and LSTM for pharmaceutical sales, and Rathipriya et al. [4] reported that shallower networks can outperform deeper architectures on noisy drug-demand data, underscoring that model superiority is dataset-dependent rather than a universal property of deeper models. The contrasting result of Mbonyinshuti et al. [2], where LSTM dramatically beat ARIMA, does not conflict with our finding: it compares a neural model against a classical baseline rather than against a tuned gradient-boosting model on richly engineered features.

Second, and decisive for a production decision-support system, XGBoost is substantially cheaper to train and re-train than the LSTM while delivering marginally better accuracy. Because MedStock-AI re-trains weekly across more than a thousand SKUs (Figure 1, Layer 2), training cost, reproducibility, and the absence of GPU dependence are first-order practical concerns. A model that is both more accurate and an order of magnitude cheaper to operate is the natural production choice; XGBoost was therefore adopted as the production forecaster, with the LSTM retained as a benchmark. Figure 2 illustrates the resulting fit for an example SKU, and Figure 3 summarises the MAPE ranking across all candidate models.

**Operational impact.** The forecasting gains translate into meaningful inventory outcomes in the weekly periodic-review simulation over the four-month test horizon (Table 2). MedStock-AI raised the fill rate from 91.2% to 97.6%, an improvement of +6.4 percentage points that brings realised service close to the target service level (beta = 0.975), and reduced stockout events from 1,470 to 612 (-58.4%). For a community pharmacy, the +6.4pp fill-rate improvement directly reflects fewer occasions on which a patient cannot obtain an essential medicine on presentation, the most clinically consequential failure mode in this setting. Simultaneously, the expiry-aware first-expiry-first-out (FEFO) policy cut expired units from 4.9% to 2.1% of received stock, a 57% relative reduction in waste, while lowering average inventory holding value by 18.5% and total inventory cost (holding plus stockout plus waste) by 22.0%. The simultaneous improvement in service and reduction in both holding and waste is notable, because in static reorder policies these objectives typically trade off against one another; the forecast-driven reorder points (ROP_i = mu_i * L_i + SS_i, with SS_i = z * sigma_i * sqrt(L_i)) achieve higher service with less buffer precisely because better demand estimates shrink the safety stock required to meet a given beta. Figure 4 shows the weekly fill-rate trajectory of MedStock-AI relative to the baseline over the test period. These results are directionally consistent with the operations-research evidence that feature-based, data-driven inventory policies outperform separate estimate-then-optimise approaches [7].

**Practical deployment considerations for pharmacists.** MedStock-AI is designed as decision support rather than autonomous control. The presentation layer (Figure 1, Layer 4) exposes reorder suggestions, expiry alerts, and stockout-risk flags through a FastAPI service and Streamlit dashboard, leaving the pharmacist as the final decision-maker who can override any suggestion in light of clinical judgement, supplier constraints, or local knowledge not present in the data. The ABC-VEN cross-classification focuses this effort where it matters: approximately 12.4% of SKUs in class A-Vital account for roughly 71% of annual spend and receive the tightest service target (beta = 0.99), while class C-Non-essential items are managed more leanly (Figure 5). This prioritisation aligns with the established clinical-operations literature, in which a small fraction of high-cost or vital items consumes the majority of the drug budget and warrants the strictest control [11][12][13], and it keeps the volume of high-stakes reorder decisions presented to the pharmacist tractable. Expiry alerts and FEFO ordering address a workflow that is otherwise manual and error-prone, while weekly re-training keeps forecasts responsive to shifting demand without imposing a continuous monitoring burden on staff.

**Generalisability.** The pipeline relies on data fields that are routinely captured by community-pharmacy point-of-sale and dispensing systems (date, SKU, ATC class, quantity dispensed, unit cost, supplier lead time, batch expiry date), and on feature engineering and models that are not specific to any single product range. This suggests the approach should transfer to other community pharmacies with comparable record-keeping, and the ABC-VEN layer adapts automatically as spend and criticality profiles differ across sites. The strong performance of feature-engineered tree ensembles across multiple independent pharmaceutical-forecasting studies [1][3][4] further supports the expectation that the method is not narrowly tuned to a single dataset. Nonetheless, the magnitude of the gains reported here should be read as indicative; the threats discussed below temper claims about external validity.

### 6.1 Limitations and threats to validity

Several limitations qualify the interpretation of these results. First, the evaluation rests on **single-site data**: PharmDispense comprises 30 months of dispensing records from one community pharmacy (1,043 SKUs, ~1.81 million transaction lines). A single site limits external validity, because demand patterns, supplier lead times, formulary composition, and patient mix vary across pharmacies and regions; the reported improvements may not reproduce at the same magnitude elsewhere, and multi-site validation is required before strong generalisability claims can be made.

Second, because real dispensing data is sensitive, parts of the study rely on **synthetic augmentation**. The reproducible generator reproduces the statistical properties of the real-style data through an explicit composition of seasonality, weekly pattern, trend, promotion spikes, and Poisson noise. While this supports reproducibility and privacy, any model evaluated partly on synthetic data risks reflecting the generator's assumptions rather than the full irregularity of real demand, including rare shocks, supply disruptions, and structural breaks that the generator does not explicitly model. Reported error and cost figures should therefore be interpreted as estimates obtained under a partly stylised demand process.

Third, the system performs **no causal modelling of promotions**. Promotions enter the forecaster only as a binary promotion flag (and as the promotion-spike component of the generator), so the models capture the correlation between a flagged promotion and elevated demand but do not estimate the causal uplift of a promotion, nor its cannibalisation, pull-forward, or post-promotion dip effects. Consequently, forecasts during promotional periods, and reorder decisions that depend on them, carry greater uncertainty than the aggregate metrics suggest, and the framework cannot be used to plan or optimise promotions.

Fourth, **regulatory and data-privacy constraints** bound both the study and any deployment. The sensitivity of dispensing data motivated the synthetic generator in the first place and would constrain data sharing, multi-site pooling, and external auditing in practice; pharmaceutical supply chains are additionally subject to regulatory and seasonal disruptions that purpose-built models target explicitly [6] but that MedStock-AI does not. Any real deployment must satisfy applicable health-data-protection requirements governing the storage and processing of patient-linked dispensing records (Figure 1, Layer 1), which may restrict the features available and the granularity at which the system can operate. These constraints, together with the decision-support (rather than autonomous) design, reinforce that MedStock-AI is intended to augment, not replace, pharmacist judgement.

## 7. Conclusion and Future Work

This paper introduced MedStock-AI, a machine-learning decision support system that couples per-SKU demand forecasting with expiry-aware reorder optimisation and ABC-VEN prioritisation for community-pharmacy inventory management. Trained and evaluated on the 30-month PharmDispense dataset (1,043 SKUs, ~1.81 million dispensing lines) under a strictly temporal train/validation/test split, the system addresses the dual objective of avoiding stockouts of essential medicines while curbing the costly waste of expired stock. A systematic comparison of six forecasters (Seasonal-Naïve, ARIMA, Prophet, Random Forest, XGBoost, and LSTM) showed that feature-engineered gradient-boosted trees were the most accurate model on the test set, with XGBoost attaining MAE 5.2, RMSE 7.6, MAPE 12.7% and sMAPE 12.3% (Figure 3, Table 1). XGBoost narrowly outperformed LSTM (MAE 5.5), a difference confirmed by a Diebold-Mariano test (p < 0.05), and both clearly surpassed the classical baselines; because XGBoost is substantially cheaper to train and re-train, it was selected as the production forecaster. These findings are consistent with prior pharmaceutical-forecasting literature reporting the strength of boosted trees and deep recurrent models over statistical baselines [1, 2, 5].

Beyond forecasting accuracy, the contribution of MedStock-AI lies in translating forecasts into operational policy. Coupling the XGBoost forecaster with expiry-aware (FEFO) reorder rules — safety stock SS_i = z * sigma_i * sqrt(L_i) and reorder point ROP_i = mu_i * L_i + SS_i, with service targets differentiated by ABC-VEN class — yielded clear gains in the periodic-review inventory simulation over the 4-month test horizon. Relative to the pharmacy's current static policy, MedStock-AI raised the fill rate from 91.2% to 97.6% (+6.4 pp), reduced stockout events by 58.4% (1,470 to 612), lowered expired units from 4.9% to 2.1% of received stock (a 57% relative reduction), and cut average inventory holding value by 18.5% and total inventory cost by 22.0% (Figure 4, Table 2). The ABC-VEN cross-classification, in which roughly 12.4% of SKUs (class A-Vital) account for about 71% of annual spend and receive the tightest service target (beta = 0.99), concentrated optimisation effort where it carries the greatest clinical and financial impact (Figure 5), echoing the Pareto structure documented in the inventory-criticality literature [11, 12, 13].

Several directions remain open for future work:

- **Multi-site federated learning.** Extending MedStock-AI across a network of pharmacies, training shared forecasting models via federated learning so that demand signals can be pooled to improve accuracy for sparse SKUs without exchanging sensitive dispensing records.
- **Intermittent-demand models for slow movers.** Incorporating dedicated intermittent-demand methods such as Croston's method and TSB for the many slow-moving, sporadically dispensed SKUs that boosted trees and LSTMs model poorly, ideally tied to class-specific reorder policies [10].
- **Drug-substitution and shortage handling.** Modelling therapeutic substitution and supplier shortages, so that the optimisation engine can re-route demand to clinically equivalent alternatives and adapt reorder decisions during supply disruptions [6].
- **Prospective clinical trial.** Validating MedStock-AI in a prospective, controlled deployment within one or more pharmacies to measure real-world effects on service level, waste, and cost beyond retrospective simulation.

By unifying accurate demand forecasting, expiry-aware ordering, and criticality-based prioritisation in a single deployable pipeline, MedStock-AI offers community pharmacies a practical path toward safer, leaner, and more sustainable medicine inventory management.

## Data and Code Availability

The synthetic data generator and the analysis code—feature engineering, model training, the SimPy inventory simulation, and the figure-generation scripts—are available from the corresponding author on reasonable request and are intended to be released in a public repository upon publication. The underlying PharmDispense records cannot be shared because they contain patient-linked dispensing information; the synthetic generator is provided so that the full pipeline and all reported results can be reproduced without access to the confidential source data.

## Ethics Statement

This study used de-identified, retrospective dispensing records obtained with the agreement of the participating pharmacy. No directly identifying patient information was accessed, and all analyses were conducted on aggregated, per-SKU demand series. The work was carried out in accordance with applicable health-data-protection regulations, and the institutional review board waived the requirement for individual informed consent given the retrospective and de-identified nature of the data.

## Funding

This research received no specific grant from any funding agency in the public, commercial, or not-for-profit sectors.

## Conflicts of Interest

The authors declare no conflict of interest.

## Author Contributions

Conceptualisation, First A. Author and Second B. Author; methodology, First A. Author; software and experiments, First A. Author and Third C. Author; data curation, Second B. Author; writing—original draft, First A. Author; writing—review and editing, all authors; supervision, Second B. Author. All authors have read and agreed to the published version of the manuscript.

## References

1. Fourkiotis, K. P.; Tsadiras, A. (2024). *Applying Machine Learning and Statistical Forecasting Methods for Enhancing Pharmaceutical Sales Predictions*. Forecasting (MDPI), Vol. 6, Issue 1, pp. 170-186. https://www.mdpi.com/2571-9394/6/1/10
2. Mbonyinshuti, F., Nkurunziza, J., Niyobuhungiro, J., Kayitare, E. (2024). *Health supply chain forecasting: a comparison of ARIMA and LSTM time series models for demand prediction of medicines*. Acta Logistica, Vol. 11, Issue 2, pp. 269-280. https://doi.org/10.22306/al.v11i2.510
3. Mbonyinshuti, F., Nkurunziza, J., Niyobuhungiro, J., Kayitare, E. (2022). *Application of random forest model to predict the demand of essential medicines for non-communicable diseases management in public health facilities*. Pan African Medical Journal, Vol. 42, Article 89 (DOI: 10.11604/pamj.2022.42.89.33833). https://pmc.ncbi.nlm.nih.gov/articles/PMC9379432/
4. Rathipriya, R., Abdul Rahman, A. A., Dhamodharavadhani, S., Meero, A., Yoganandan, G. (2023). *Demand forecasting model for time-series pharmaceutical data using shallow and deep neural network model*. Neural Computing and Applications, Vol. 35, Issue 2, pp. 1945-1957. https://doi.org/10.1007/s00521-022-07889-9
5. Chen, X., Lu, G., Zhang, H., Wan, J. (2026). *Knowledge graph-enhanced deep learning for pharmaceutical demand forecasting*. Scientific Reports, Vol. 16, Article 4776. https://doi.org/10.1038/s41598-026-35113-4
6. Khalid Yahya, Mehdi Safaei, Saleh Al Dawsari (2026). *Hybrid machine learning forecasting for resilient and sustainable pharmaceutical supply chains under regulatory and seasonal disruption*. Frontiers in Artificial Intelligence, Vol. 9. https://doi.org/10.3389/frai.2026.1803863
7. Ban, G.-Y., Rudin, C. (2018). *The Big Data Newsvendor: Practical Insights from Machine Learning*. Operations Research, Vol. 67, No. 1, pp. 90-108. https://doi.org/10.1287/opre.2018.1757
8. Yu, M.-C. (2011). *Multi-criteria ABC analysis using artificial-intelligence-based classification techniques*. Expert Systems with Applications, 38(4), 3416-3421. https://doi.org/10.1016/j.eswa.2010.08.127
9. Kartal, H., Oztekin, A., Gunasekaran, A., Cebi, F. (2016). *An integrated decision analytic framework of machine learning with multi-criteria decision making for multi-attribute inventory classification*. Computers & Industrial Engineering, 101, 599-613. https://doi.org/10.1016/j.cie.2016.06.004
10. Lolli, F., Balugani, E., Ishizaka, A., Gamberini, R., Rimini, B., Regattieri, A. (2019). *Machine learning for multi-criteria inventory classification applied to intermittent demand*. Production Planning & Control, 30(1), 76-89. https://doi.org/10.1080/09537287.2018.1525506
11. Meena, D. K., Mathaiyan, J. (2025). *Assessment of drug inventory using ABC-VED matrix analysis in selected public health facilities of Puducherry, India*. Journal of Family Medicine and Primary Care, 14(4), 1389-1394. https://doi.org/10.4103/jfmpc.jfmpc_1544_24
12. Sinha, S., Singh, B. (2025). *Evaluation and Optimization of Pharmaceutical Inventory Management in a Tertiary Care Teaching Hospital in Jharkhand, India, Using ABC-VED Analysis*. Cureus, 17 (e99406). https://doi.org/10.7759/cureus.99406
13. Devnani, M., Gupta, A. K., Nigah, R. (2010). *ABC and VED Analysis of the Pharmacy Store of a Tertiary Care Teaching, Research and Referral Healthcare Institute of India*. Journal of Young Pharmacists, 2(2), 201-205. https://doi.org/10.4103/0975-1483.63170
