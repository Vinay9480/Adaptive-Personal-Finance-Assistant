# FinanceIQ — Viva Preparation Guide
**KLE Institute of Technology Gokul | CSE 2024-25**

---

## 🎯 Project in One Sentence
An adaptive personal finance assistant that uses NLP, unsupervised clustering, anomaly detection, and linear regression to automatically categorize expenses, classify spending personality, detect unusual transactions, and provide personalized budget recommendations — built with Python/Flask, SQLite, and scikit-learn.

---

## 📋 Core Algorithm Answers

### Q: What algorithm do you use for expense categorization?
**TF-IDF Vectorizer + Logistic Regression (multi-class)**
- TF-IDF: unigrams + bigrams, 12,000 features, sublinear TF scaling
- Merchant name repeated 3× in feature text to boost weight
- Logistic Regression: C=5, balanced class weights, lbfgs solver
- 3-layer fallback: Merchant Dict → ML model (≥45% confidence) → Keyword rules
- Trained on 14,041 synthetic Indian transactions, 10 categories

### Q: How does SMS parsing work?
**Rule-Based Regex Pattern Matching Algorithm**
1. OTP detection → skip
2. Bank identification (14 patterns: SBI, HDFC, ICICI, Axis...)
3. Amount extraction (6 regex patterns, ₹1–₹1Cr sanity)
4. Debit vs credit classification (keyword signals)
5. Merchant extraction (brand match → UPI VPA → contextual)
6. Date parsing (ISO → Mon-yy → dd/mm/yy → today fallback)
7. NLP auto-classify → category

### Q: How is spending personality determined?
**KMeans Clustering (k=4, unsupervised)**
- Feature vector: 10 dimensions per user-month
  [expense_ratio, savings_rate, avg_txn_amount, txn_frequency,
   non_essential_pct, essential_pct, food_pct, shopping_pct,
   entertainment_pct, transport_pct]
- Averaged over last 3 months for stability
- StandardScaler → KMeans(n_clusters=4, n_init=20)
- Cluster labels assigned by inspecting centroids:
  - Lowest expense + highest savings → **Saver**
  - Highest avg_amount → **Luxury**
  - Highest txn_frequency → **Impulsive**
  - Lowest max-deviation from mean → **Balanced**

### Q: How is the Financial Health Score computed?
**Weighted Rule Engine (6 components)**
| Component | Weight | Target |
|---|---|---|
| Savings Rate | 30% | ≥ 20% |
| Expense Control | 25% | ≤ 70% of income |
| Essential Spending | 15% | ≥ 60% on essentials |
| Budget Adherence | 15% | 100% within budget |
| Transaction Diversity | 10% | Shannon entropy |
| No Anomalies | 5% | Zero flagged txns |

Grades: A+ (≥85) · A (≥75) · B+ (≥65) · B (≥55) · C (≥45) · D (≥35) · F

### Q: How does anomaly detection work?
**Isolation Forest (unsupervised)**
- Builds 200 random decision trees
- Anomalies have shorter average path lengths (isolated in fewer splits)
- contamination=0.05 (expects 5% anomalies)
- 7-dim feature vector: [amount_zscore, amount_cat_ratio, is_large,
  day_of_week, day_of_month, is_weekend, cat_frequency_ratio]
- Risk score: 0.0 (normal) → 1.0 (highly anomalous)
- Threshold: risk_score ≥ 0.55 → flagged

### Q: How does the expense forecaster work?
**Linear Regression + 3-month Rolling Average (ensemble)**
- Linear Regression: y = mx + b fitted on 6-month history
- 3-month rolling average: mean of last 3 non-zero months
- Ensemble: 60% rolling average + 40% LR (more weight on recent trend)
- Confidence interval: ±1 standard deviation of last 3 months
- Per-category: 3-month rolling average + slope extrapolation

### Q: How are recommendations generated?
**Rule-Based Engine + Personality-Adaptive Templates**
- Triggers: savings rate < 20%, over-budget categories, high-spend categories
- Personality-specific templates (Impulsive → entertainment cap, Luxury → shopping limit)
- Goal-based nudges (salary needed to hit monthly target)
- Priority: 1=High, 2=Medium, 3=Low
- Max 8 recommendations, deduplicated by category

---

## 🏗️ Architecture Questions

### Q: What is the technology stack?
- **Backend**: Python 3.12, Flask 2.3 (Application Factory pattern)
- **Database**: SQLite via Flask-SQLAlchemy (11 tables)
- **ML**: scikit-learn 1.8 (TF-IDF, LR, KMeans, IsolationForest)
- **PDF**: ReportLab 4.4
- **Auth**: Flask-Login + Flask-Bcrypt
- **Frontend**: Bootstrap 5 design system (custom CSS), Chart.js 4.4, Jinja2

### Q: Why Application Factory pattern?
Allows creating multiple app instances (development/testing/production) with different configs. Essential for pytest — each test module creates its own in-memory SQLite app.

### Q: What are the 11 database tables?
users, transactions, categories, merchant_dictionary, budgets, savings_goals, behavior_profiles, recommendations, anomaly_logs, monthly_reports, sms_parse_logs

### Q: What is the folder structure?
```
app/
  models/       — 11 SQLAlchemy models
  routes/       — 12 Flask blueprints
  ml/           — 5 ML modules
  services/     — 6 service layers
  templates/    — 40+ Jinja2 templates
  static/       — CSS + JS
data/synthetic/ — 14k transaction dataset
models/         — saved .pkl files
tests/          — 326 tests
```

---

## 📊 Numbers to Know

| Metric | Value |
|---|---|
| Test coverage | 326 tests passing |
| Dataset size | 14,041 synthetic transactions |
| Demo users | 5 (4 personalities + admin) |
| Categories | 10 |
| Merchants in dictionary | 100 |
| Banks supported (SMS) | 14 |
| ML models saved | 4 (.pkl files) |
| Routes (blueprints) | 12 |
| Database tables | 11 |
| Charts on dashboard | 5 (donut, line, bar, weekday, doughnut) |

---

## 💡 Unique Features (say these confidently)

1. **3-layer classification**: merchant dict → ML model → keyword fallback
2. **Adaptive recommendations**: different tips per personality type
3. **Live SMS preview**: AJAX parse before import
4. **Confidence interval**: forecast shows ±1 std range
5. **Shannon entropy diversity score**: part of health score calculation
6. **Auto-training**: `train_if_models_missing()` — works on fresh clone
7. **Indian locale**: ₹ formatting, Indian merchants, Indian city names

---

## 🚀 How to Run (show examiner)

```bash
python init_db.py          # seed demo data
python run.py              # start server → http://localhost:5000

# Login with:
demo@financeiq.com / demo123    ← Balanced
riya@financeiq.com / demo123    ← Impulsive
priya@financeiq.com / demo123   ← Saver
arjun@financeiq.com / demo123   ← Luxury

# Run all 326 tests:
pytest tests/ -v
```
