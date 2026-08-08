# 💰 FinanceIQ — Adaptive Personal Finance Assistant

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-2.3-lightgrey?logo=flask)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.3-orange?logo=scikit-learn&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-3-blue?logo=sqlite)
![License](https://img.shields.io/badge/License-MIT-green)
![Status](https://img.shields.io/badge/Status-Active%20Development-brightgreen)

> An intelligent, machine-learning-driven personal finance platform that understands **how** you spend, not just **what** you spend.

---

## 🎓 Academic Context

**Project Title:** Adaptive Personal Finance Assistant with Spending Behavior Modeling  
**Institution:** KLE Institute of Technology Gokul, Hubballi-27  
**Department:** Computer Science and Engineering (VTU Affiliated)  
**Batch:** 2024–25  
**Guide:** Mrs. Shanta Kallur  

**Team:**
| Name | USN |
|------|-----|
| Shreyas Anand Bandi | 2KE23CS134 |
| Suraj M Todkar | 2KE23CS158 |
| Tarun V Shetty | 2KE23CS169 |
| Vinay S C | 2KE23CS182 |

---

## 🚀 What Makes This Different

Most expense apps just record what you spend. FinanceIQ understands **why** and **how**, then fixes it.

| Feature | Basic Expense App | FinanceIQ |
|---|---|---|
| Record expenses | ✅ | ✅ |
| Auto-categorize with NLP | ❌ | ✅ |
| SMS invoice parsing | ❌ | ✅ |
| Behavioral clustering | ❌ | ✅ |
| Anomaly detection | ❌ | ✅ |
| Personalized recommendations | ❌ | ✅ |
| Expense forecasting | ❌ | ✅ |
| PDF monthly reports | ❌ | ✅ |

---

## 🧠 ML Pipeline

```
User adds transaction / pastes SMS
        │
        ▼
[NLP Classifier] TF-IDF + Logistic Regression → Category + confidence
        │
        ▼
[Anomaly Detector] Isolation Forest → Risk score + reason
        │
        ▼
[Database] Transaction stored
        │
        ▼
[Behavior Clustering] KMeans (k=4) → Spending personality
        │
        ▼
[Health Score Engine] Weighted rule engine → 0–100 score
        │
        ▼
[Recommendation Engine] Personality-adaptive suggestions
        │
        ▼
[Forecasting] Linear Regression / ARIMA → Next 30/90 day predictions
```

**Algorithm names:**
- Expense classification: **TF-IDF Vectorizer + Logistic Regression**
- SMS parsing: **Rule-Based Regex Pattern Matching**
- Behavior modeling: **KMeans Clustering (unsupervised)**
- Anomaly detection: **Isolation Forest (unsupervised)**
- Forecasting: **Linear Regression / ARIMA**
- Health score: **Weighted Rule Engine**

---

## 🗂️ Project Structure

```
FinanceIQ/
├── app/
│   ├── __init__.py          # Application factory (create_app)
│   ├── extensions.py        # db, login_manager, bcrypt
│   ├── models/              # SQLAlchemy models (11 tables)
│   ├── routes/              # Flask blueprints (14 modules)
│   ├── ml/                  # ML training + inference scripts
│   ├── services/            # Business logic services
│   ├── templates/           # Jinja2 HTML templates
│   └── static/              # CSS, JS, images
├── data/synthetic/          # Synthetic dataset generation
├── models/                  # Saved .pkl model files
├── tests/                   # Pytest test suite
├── config.py                # Dev/Prod/Test configuration
├── run.py                   # Flask entry point
├── requirements.txt
├── .env.example
└── README.md
```

---

## ⚙️ Setup

### Prerequisites
- Python 3.10+
- pip

### Quick Start

```bash
# 1. Clone
git clone https://github.com/your-username/financeiq.git
cd financeiq

# 2. Virtual environment
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows PowerShell

# 3. Install dependencies
pip install -r requirements.txt

# 4. Environment
cp .env.example .env
# Edit .env and set a strong SECRET_KEY

# 5. Initialize and seed the database
python init_db.py

# 6. Run
python run.py
```

Visit `http://localhost:5000`

> **Security note:** This repo does not include `instance/finance.db` or `.env` — they're git-ignored on purpose and contain generated/local data. The trained `.pkl` model files under `models/` **are** included so the app works immediately after cloning (the anomaly detector and behavior clustering models have no auto-retrain path — only the NLP classifier retrains automatically if missing). Running `init_db.py` recreates a fresh database seeded with the demo accounts below. Change the demo passwords (and set a real `SECRET_KEY`) before using this anywhere beyond local/demo purposes.

---

## 🔑 Demo Credentials

| Personality | Email | Password |
|---|---|---|
| ⚖️ Balanced | `demo@financeiq.com` | `demo123` |
| ⚡ Impulsive | `riya@financeiq.com` | `demo123` |
| 🐷 Saver | `priya@financeiq.com` | `demo123` |
| 💎 Luxury | `arjun@financeiq.com` | `demo123` |
| 🔧 Admin | `admin@financeiq.com` | `admin123` |

---

## 📦 Build Phases

| Phase | Module | Status |
|---|---|---|
| 1 | Foundation (Flask skeleton, auth, DB) | ✅ Complete |
| 2 | Database (11 tables, demo seed, 675 txns) | ✅ Complete |
| 3 | NLP Classifier (TF-IDF + LR, 14k dataset) | ✅ Complete |
| 4 | SMS Parser (14 banks, 6 stages) | ✅ Complete |
| 5 | Analytics Dashboard (5 Chart.js charts) | ✅ Complete |
| 6 | Behavior Clustering (KMeans + Health Score) | ✅ Complete |
| 7 | Anomaly Detection (Isolation Forest) + Recommendations | ✅ Complete |
| 8 | Forecasting (Linear Regression) + PDF Reports + Goals | ✅ Complete |
| 9 | Profile, Budget Management, Final Polish | ✅ Complete |

**Test coverage: 326 tests passing across all 9 phases.**

---

## 🧪 Running Tests

```bash
pytest tests/ -v
```

---

## 📄 License

MIT — see [LICENSE](LICENSE)
