"""
SMS Parser Tests — Phase 4.
Run: pytest tests/test_sms_parser.py -v
"""

import pytest
from datetime import date
from app.ml.sms_parser import (
    parse_sms, parse_bulk, split_sms_text,
    identify_bank, extract_amount, extract_merchant,
    extract_account_suffix, extract_date, identify_txn_type,
    SMSParseResult, BulkParseResult,
)


# ── Bank Identification ────────────────────────────────────────────────────────

class TestBankIdentification:
    CASES = [
        ("SBI A/c XX1234 debited by Rs.850",               "SBI"),
        ("Your HDFC Bank Card ending 5678",                "HDFC"),
        ("ICICI Bank: INR 350 debited",                    "ICICI"),
        ("Axis Bank a/c XX9012 debited",                   "Axis"),
        ("Your Kotak Bank a/c XX7890",                     "Kotak"),
        ("PNB a/c XX3456 debited by Rs.200",               "PNB"),
        ("Bank of Baroda: INR 1500 debited",               "BOB"),
        ("Canara Bank a/c XX1111 debited",                 "Canara"),
        ("IndusInd Bank Card XX2222 used",                 "IndusInd"),
        ("Yes Bank: Rs.500 debited",                       "Yes Bank"),
        ("Alert: INR 299 spent via Paytm",                 "Paytm"),
        ("PhonePe: Rs.750 paid",                           "PhonePe"),
        ("Google Pay: Rs.1200 sent",                       "GPay"),
        ("Random text with no bank mention",               "Unknown"),
    ]

    @pytest.mark.parametrize("sms,expected", CASES)
    def test_bank_detection(self, sms, expected):
        assert identify_bank(sms) == expected


# ── Amount Extraction ──────────────────────────────────────────────────────────

class TestAmountExtraction:
    CASES = [
        ("debited by Rs.850",           850.0),
        ("INR 1,299.00 debited",        1299.0),
        ("₹2,500.50 spent",             2500.5),
        ("Rs 150 charged",              150.0),
        ("debit of INR 10000",          10000.0),
        ("amount: 450.00",              450.0),
        ("Rs.12,345.67 debited",        12345.67),
        ("no amount here at all",       None),
        ("Rs.0 debited",                None),   # below ₹1 threshold
    ]

    @pytest.mark.parametrize("sms,expected", CASES)
    def test_amount(self, sms, expected):
        result = extract_amount(sms)
        assert result == expected


# ── Transaction Type ───────────────────────────────────────────────────────────

class TestTxnType:
    def test_debit_detected(self):
        assert identify_txn_type("Your a/c XX1234 debited by Rs.500") == "debit"

    def test_credit_detected(self):
        assert identify_txn_type("Rs.75000 credited to your a/c") == "credit"

    def test_refund_is_credit(self):
        assert identify_txn_type("Refund of Rs.499 credited") == "credit"

    def test_purchase_is_debit(self):
        assert identify_txn_type("Rs.1200 spent on Amazon") == "debit"

    def test_payment_is_debit(self):
        assert identify_txn_type("Payment of Rs.600 to Zomato") == "debit"

    def test_withdrawal_is_debit(self):
        assert identify_txn_type("Rs.5000 withdrawn from ATM") == "debit"


# ── Merchant Extraction ────────────────────────────────────────────────────────

class TestMerchantExtraction:
    CASES = [
        ("debited Rs.850 at ZOMATO",                       "ZOMATO"),
        ("Rs.2500 spent on AMAZON",                        "Amazon"),
        ("payment to Swiggy for food",                     "Swiggy"),
        ("Rs.1299 charged via Netflix",                    "Netflix"),
        ("cab ride with Ola",                              "Ola"),
        ("BookMyShow ticket purchase",                     "BookMyShow"),
        ("sent to zomato@upi via UPI",                     "Zomato"),   # known brand match
        ("Rs.500 debited from your account balance",       None),
    ]

    @pytest.mark.parametrize("sms,expected", CASES)
    def test_merchant(self, sms, expected):
        result = extract_merchant(sms)
        if expected is None:
            assert result is None or result == "Unknown Merchant"
        else:
            assert result is not None
            assert expected.lower() in result.lower()


# ── Account Extraction ─────────────────────────────────────────────────────────

class TestAccountExtraction:
    def test_xx_suffix(self):
        result = extract_account_suffix("SBI A/c XX1234 debited")
        assert result == "1234"

    def test_star_suffix(self):
        result = extract_account_suffix("HDFC Card ****5678 used")
        assert result == "5678"

    def test_no_account(self):
        result = extract_account_suffix("Rs.500 debited from your account")
        assert result is None


# ── Date Extraction ────────────────────────────────────────────────────────────

class TestDateExtraction:
    def test_dd_mon_yy(self):
        result = extract_date("on 15-Jun-26")
        assert result == date(2026, 6, 15)

    def test_dd_slash_mm_slash_yy(self):
        result = extract_date("on 15/06/26")
        assert result.month == 6
        assert result.day == 15

    def test_dd_mm_yyyy(self):
        result = extract_date("on 15-06-2026")
        assert result == date(2026, 6, 15)

    def test_iso_format(self):
        result = extract_date("2026-06-15")
        assert result == date(2026, 6, 15)

    def test_no_date_returns_today(self):
        result = extract_date("No date in this SMS at all")
        assert result == date.today()


# ── Full SMS Parse (Real Bank Formats) ────────────────────────────────────────

class TestRealBankFormats:
    """Test against real-world Indian bank SMS formats."""

    def test_sbi_format(self):
        sms = "SBI A/c XX1234 debited by Rs.850 on 15-Jun-26 at ZOMATO. Avl Bal Rs.12,450"
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.bank == "SBI"
        assert r.amount == 850.0
        assert r.txn_type == "debit"
        assert "ZOMATO" in r.merchant.upper()
        assert r.account_suffix == "1234"

    def test_hdfc_format(self):
        sms = "Your HDFC Bank Card ending 5678 has been used for Rs.2,500.00 at AMAZON on 15-06-26."
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.bank == "HDFC"
        assert r.amount == 2500.0
        assert "Amazon" in r.merchant or "AMAZON" in r.merchant

    def test_icici_format(self):
        sms = "ICICI Bank: INR 350.00 debited from A/c XX9012 on 16/06/26. Info: OLA CAB. Avl Bal: INR 8,920.50"
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.bank == "ICICI"
        assert r.amount == 350.0

    def test_axis_format(self):
        sms = "Alert: INR 1,299 spent on Netflix via Axis Bank Card XX3456 on 17-Jun-26."
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.bank == "Axis"
        assert r.amount == 1299.0
        assert "Netflix" in r.merchant

    def test_kotak_format(self):
        sms = "Your Kotak Bank a/c XX7890 is debited by Rs.180.00 on 18-Jun-26 towards Rapido."
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.bank == "Kotak"
        assert r.amount == 180.0

    def test_generic_upi_format(self):
        sms = "INR 450 debited from your A/c XX5432 via UPI. Merchant: zomato@upi. Ref: 123456"
        r = parse_sms(sms)
        assert r.status == "success"
        assert r.amount == 450.0

    def test_credit_is_skipped(self):
        sms = "SBI A/c XX1234 credited by Rs.75,000 on 19-Jun-26. Salary credit. Avl Bal Rs.87,450."
        r = parse_sms(sms)
        assert r.status == "skipped_income"
        assert r.txn_type == "credit"

    def test_otp_is_skipped(self):
        sms = "Your OTP for SBI login is 483921. Valid for 10 minutes. Do not share."
        r = parse_sms(sms)
        assert r.status == "skipped_otp"

    def test_empty_sms_fails(self):
        r = parse_sms("")
        assert r.status == "failed"

    def test_unrelated_text_fails(self):
        r = parse_sms("Happy birthday! Have a great day ahead.")
        assert r.status == "failed"


# ── SMSParseResult Properties ─────────────────────────────────────────────────

class TestSMSParseResult:
    def test_is_expense_true(self):
        r = SMSParseResult(raw_sms="test", status="success", txn_type="debit")
        assert r.is_expense is True

    def test_is_expense_false_credit(self):
        r = SMSParseResult(raw_sms="test", status="skipped_income", txn_type="credit")
        assert r.is_expense is False

    def test_is_expense_false_failed(self):
        r = SMSParseResult(raw_sms="test", status="failed")
        assert r.is_expense is False

    def test_to_dict_keys(self):
        r = parse_sms("SBI A/c XX1234 debited by Rs.500 on 15-Jun-26 at Zomato")
        d = r.to_dict()
        assert "status" in d
        assert "amount" in d
        assert "merchant" in d
        assert "bank" in d
        assert "txn_date" in d


# ── Bulk Parser ────────────────────────────────────────────────────────────────

class TestBulkParser:
    SMS_BATCH = [
        "SBI A/c XX1234 debited by Rs.850 on 15-Jun-26 at ZOMATO. Avl Bal Rs.12,450",
        "Rs.2500 spent on AMAZON via HDFC Card XX5678 on 15-06-26",
        "SBI A/c XX1234 credited by Rs.75,000. Salary.",
        "Your OTP is 123456. Do not share.",
        "Happy birthday! This is not a bank SMS.",
    ]

    def test_bulk_counts(self):
        result = parse_bulk(self.SMS_BATCH)
        assert result.total == 5
        assert result.success == 2
        assert result.skipped == 2
        assert result.failed == 1

    def test_bulk_expenses_filter(self):
        result = parse_bulk(self.SMS_BATCH)
        expenses = result.expenses
        assert len(expenses) == 2
        assert all(e.is_expense for e in expenses)

    def test_bulk_success_rate(self):
        result = parse_bulk(self.SMS_BATCH)
        assert result.success_rate == 40.0

    def test_bulk_empty(self):
        result = parse_bulk([])
        assert result.total == 0
        assert result.success == 0

    def test_bulk_result_type(self):
        result = parse_bulk(self.SMS_BATCH)
        assert isinstance(result, BulkParseResult)


# ── SMS Splitter ───────────────────────────────────────────────────────────────

class TestSmsSplitter:
    def test_double_newline_split(self):
        text = "SMS 1 content here\n\nSMS 2 content here\n\nSMS 3 content here"
        parts = split_sms_text(text)
        assert len(parts) == 3

    def test_single_sms_no_split(self):
        text = "SBI A/c XX1234 debited by Rs.850 at Zomato"
        parts = split_sms_text(text)
        assert len(parts) == 1

    def test_empty_parts_removed(self):
        text = "SMS 1\n\n\n\nSMS 2\n\n   \n\nSMS 3"
        parts = split_sms_text(text)
        assert len(parts) == 3
        assert all(p.strip() for p in parts)


# ── SMS Route Tests ────────────────────────────────────────────────────────────

class TestSMSRoutes:
    @pytest.fixture(scope="class")
    def app(self):
        from app import create_app
        flask_app = create_app("testing")
        with flask_app.app_context():
            from app.services.seed_service import run_all_seeds
            run_all_seeds(verbose=False)
        yield flask_app

    def _login(self, client):
        client.post("/login", data={
            "email": "demo@financeiq.com", "password": "demo123", "csrf_token": ""
        })

    def test_sms_page_loads(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/sms")
            assert resp.status_code == 200
            assert b"SMS" in resp.data

    def test_sms_requires_login(self, app):
        with app.test_client() as c:
            resp = c.get("/sms", follow_redirects=False)
            assert resp.status_code == 302

    def test_parse_single_ajax(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.post("/sms/parse-single",
                json={"sms": "SBI A/c XX1234 debited by Rs.850 on 15-Jun-26 at ZOMATO."})
            assert resp.status_code == 200
            data = resp.get_json()
            assert data["status"] == "success"
            assert data["amount"] == 850.0
            assert data["bank"] == "SBI"

    def test_parse_single_otp(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.post("/sms/parse-single",
                json={"sms": "Your OTP is 483921. Do not share."})
            data = resp.get_json()
            assert data["status"] == "skipped_otp"

    def test_history_page(self, app):
        with app.test_client() as c:
            self._login(c)
            resp = c.get("/sms/history")
            assert resp.status_code == 200
