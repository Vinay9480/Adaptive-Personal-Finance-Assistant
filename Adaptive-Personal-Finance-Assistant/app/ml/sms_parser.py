"""
SMS Invoice Parser
Algorithm: Rule-Based Regex Pattern Matching

Supports Indian bank SMS formats:
  SBI, HDFC, ICICI, Axis, Kotak, PNB, BOB, Canara,
  IndusInd, Yes Bank, IDFC, Federal + Generic UPI alerts

Parse fields:
  amount, merchant, date, account_suffix, bank, txn_type

Entry point:
  parse_sms(sms_text: str) -> SMSParseResult
  parse_bulk(sms_list: list[str]) -> BulkParseResult
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


# ── Result Types ───────────────────────────────────────────────────────────────

@dataclass
class SMSParseResult:
    raw_sms:        str
    status:         str            # success | failed | skipped_income | skipped_otp
    bank:           Optional[str]  = None
    txn_type:       Optional[str]  = None   # debit | credit
    amount:         Optional[float] = None
    merchant:       Optional[str]  = None
    account_suffix: Optional[str]  = None
    txn_date:       Optional[date] = None
    parse_source:   Optional[str]  = None   # which regex pattern matched
    error:          Optional[str]  = None

    @property
    def is_expense(self) -> bool:
        return self.status == "success" and self.txn_type == "debit"

    def to_dict(self) -> dict:
        return {
            "status":         self.status,
            "bank":           self.bank,
            "txn_type":       self.txn_type,
            "amount":         self.amount,
            "merchant":       self.merchant,
            "account_suffix": self.account_suffix,
            "txn_date":       self.txn_date.isoformat() if self.txn_date else None,
            "parse_source":   self.parse_source,
            "error":          self.error,
        }


@dataclass
class BulkParseResult:
    total:     int
    success:   int
    failed:    int
    skipped:   int
    results:   list[SMSParseResult] = field(default_factory=list)

    @property
    def success_rate(self) -> float:
        return (self.success / self.total * 100) if self.total else 0.0

    @property
    def expenses(self) -> list[SMSParseResult]:
        return [r for r in self.results if r.is_expense]


# ── Bank Identification ────────────────────────────────────────────────────────

BANK_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("SBI",       re.compile(r"\bSBI\b|State Bank",              re.I)),
    ("HDFC",      re.compile(r"\bHDFC\b",                        re.I)),
    ("ICICI",     re.compile(r"\bICICI\b",                       re.I)),
    ("Axis",      re.compile(r"\bAxis\s*Bank\b",                 re.I)),
    ("Kotak",     re.compile(r"\bKotak\b",                       re.I)),
    ("PNB",       re.compile(r"\bPNB\b|Punjab National",         re.I)),
    ("BOB",       re.compile(r"\bBOB\b|Bank of Baroda",          re.I)),
    ("Canara",    re.compile(r"\bCanara\b",                       re.I)),
    ("IndusInd",  re.compile(r"\bIndusInd\b",                    re.I)),
    ("Yes Bank",  re.compile(r"\bYes\s*Bank\b",                  re.I)),
    ("IDFC",      re.compile(r"\bIDFC\b",                        re.I)),
    ("Federal",   re.compile(r"\bFederal\s*Bank\b",              re.I)),
    ("Paytm",     re.compile(r"\bPaytm\b",                       re.I)),
    ("PhonePe",   re.compile(r"\bPhonePe\b",                     re.I)),
    ("GPay",      re.compile(r"\bGoogle\s*Pay\b|GPay\b",         re.I)),
]


def identify_bank(text: str) -> Optional[str]:
    for name, pattern in BANK_PATTERNS:
        if pattern.search(text):
            return name
    return "Unknown"


# ── Amount Patterns ────────────────────────────────────────────────────────────
# Capture group 1 = amount value

AMOUNT_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("inr_prefix",   re.compile(r"(?:INR|Rs\.?|₹)\s*([\d,]+(?:\.\d{1,2})?)", re.I)),
    ("debited_by",   re.compile(r"debited\s+(?:by|with|for)?\s*(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)", re.I)),
    ("spent",        re.compile(r"spent\s+(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)", re.I)),
    ("debit_of",     re.compile(r"debit\s+of\s+(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)", re.I)),
    ("amount_colon", re.compile(r"amount[:\s]+(?:INR|Rs\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)", re.I)),
    ("generic_num",  re.compile(r"([\d]{2,6}(?:\.\d{2})?)\s*(?:debited|deducted|charged)", re.I)),
]


def extract_amount(text: str) -> Optional[float]:
    for _, pattern in AMOUNT_PATTERNS:
        m = pattern.search(text)
        if m:
            raw = m.group(1).replace(",", "")
            try:
                val = float(raw)
                if 1 <= val <= 10_000_000:   # sanity: ₹1 – ₹1cr
                    return round(val, 2)
            except ValueError:
                continue
    return None


# ── Transaction Type ───────────────────────────────────────────────────────────

DEBIT_SIGNALS  = re.compile(
    r"\b(debited|debit|spent|purchase|payment|charged|withdrawn|deducted)\b", re.I
)
CREDIT_SIGNALS = re.compile(
    r"\b(credited|credit|received|refund|cashback|deposited|added)\b", re.I
)

OTP_SIGNALS    = re.compile(r"\b(otp|one.time|password|verification|verify)\b", re.I)


def identify_txn_type(text: str) -> Optional[str]:
    has_debit  = bool(DEBIT_SIGNALS.search(text))
    has_credit = bool(CREDIT_SIGNALS.search(text))
    if has_debit and not has_credit:
        return "debit"
    if has_credit and not has_debit:
        return "credit"
    if has_debit and has_credit:
        # "debited ... refund" — treat as debit
        return "debit"
    return None


# ── Merchant Extraction ────────────────────────────────────────────────────────

# High-value merchant tokens to look for (order matters — first match wins)
KNOWN_MERCHANTS = [
    "Zomato", "Swiggy", "McDonald", "Dominos", "Pizza Hut", "KFC", "Subway",
    "Starbucks", "BigBasket", "Blinkit", "Zepto", "DMart", "D-Mart",
    "Reliance Fresh", "Ola", "Uber", "Rapido", "IRCTC", "IndiGo",
    "Air India", "SpiceJet", "MakeMyTrip", "Goibibo", "OYO",
    "Amazon", "Flipkart", "Myntra", "Nykaa", "Ajio", "Meesho",
    "Netflix", "Hotstar", "Spotify", "BookMyShow", "PVR", "INOX",
    "Apollo", "MedPlus", "1mg", "PharmEasy", "Practo",
    "Udemy", "Coursera", "BYJU", "Unacademy",
    "BESCOM", "BWSSB", "Airtel", "Jio", "Vodafone", "Vi", "BSNL",
    "LIC", "HDFC Life", "SBI Life", "Bajaj", "Tata",
]

_MERCHANT_RE = re.compile(
    r"\b(?:" + r"|".join(re.escape(m) for m in KNOWN_MERCHANTS) + r")\b", re.I
)

_BLOCKLIST_WORDS = {
    "account", "balance", "bank", "card", "limit", "info",
    "upi", "ref", "neft", "imps", "your", "avl", "available",
    "mobile", "number", "details", "payment", "transaction",
    "towards", "from", "the", "and", "for",
}

# UPI VPA pattern: merchant@upibank
_UPI_VPA_RE = re.compile(r"([a-zA-Z0-9.\-_]+)@([a-zA-Z]+)", re.I)

# Pattern: "at MERCHANT", "to MERCHANT", "via MERCHANT"
_AT_TO_RE = re.compile(
    r"(?:at|to|@|via|thru|through)\s+([A-Z][A-Za-z0-9\s&'.\-]{2,30}?)(?:\.|,|\s{2,}|$)",
    re.I,
)


_MERCHANT_BLOCKLIST = _BLOCKLIST_WORDS   # alias


def extract_merchant(text: str) -> Optional[str]:
    # 1. Known brand match (word-boundary aware, highest confidence)
    m = _MERCHANT_RE.search(text)
    if m:
        return m.group(0).strip()

    # 2. UPI VPA — extract merchant name before @
    m = _UPI_VPA_RE.search(text)
    if m:
        vpa_name = m.group(1).replace(".", " ").strip()
        first_word = vpa_name.split()[0].lower() if vpa_name.split() else ""
        if (len(vpa_name) >= 3
                and first_word not in _BLOCKLIST_WORDS):
            return vpa_name.title()

    # 3. "at / to / @" contextual pattern
    m = _AT_TO_RE.search(text)
    if m:
        candidate = m.group(1).strip().rstrip(".,;:")
        first_word = candidate.split()[0].lower() if candidate.split() else ""
        if (len(candidate) >= 3
                and not candidate.isdigit()
                and first_word not in _BLOCKLIST_WORDS):
            return candidate

    return None


# ── Account Number ─────────────────────────────────────────────────────────────

_ACCOUNT_RE = re.compile(
    r"(?:A/?c|account|a/c|acct?)[#\s:]*(?:[Xx*]+)?(\d{3,6})"
    r"|(?:[Xx*]{2,})(\d{3,6})",   # also matches ****5678 or XX5678 directly
    re.I
)


def extract_account_suffix(text: str) -> Optional[str]:
    m = _ACCOUNT_RE.search(text)
    if m:
        raw = m.group(1) or m.group(2)
        return raw[-4:] if raw else None
    return None


# ── Date Extraction ────────────────────────────────────────────────────────────

_DATE_PATTERNS: list[tuple[str, str]] = [
    # dd-Mon-yy or dd-Mon-yyyy
    (r"(\d{1,2})[/-]([A-Za-z]{3})[/-](\d{2,4})", "%d-%b-%y"),
    # dd/mm/yy or dd/mm/yyyy
    (r"(\d{1,2})/(\d{1,2})/(\d{2,4})", None),
    # dd-mm-yy or dd-mm-yyyy
    (r"(\d{1,2})-(\d{1,2})-(\d{2,4})", None),
    # yyyy-mm-dd
    (r"(\d{4})-(\d{1,2})-(\d{1,2})", "iso"),
]

_MONTH_ABBR = {
    "jan":1,"feb":2,"mar":3,"apr":4,"may":5,"jun":6,
    "jul":7,"aug":8,"sep":9,"oct":10,"nov":11,"dec":12,
}


def extract_date(text: str) -> Optional[date]:
    # Pattern 0: ISO yyyy-mm-dd (try first — most unambiguous)
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except (ValueError, TypeError):
            pass

    # Pattern 1: dd-Mon-yy (e.g. 15-Jun-26)
    m = re.search(r"(\d{1,2})[/-]([A-Za-z]{3})[/-](\d{2,4})", text)
    if m:
        try:
            d, mon_str, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
            mon = _MONTH_ABBR.get(mon_str[:3])
            if mon:
                year = 2000 + y if y < 100 else y
                return date(year, mon, d)
        except (ValueError, TypeError):
            pass

    # Pattern 2: dd/mm/yy or dd-mm-yy (numeric only)
    m = re.search(r"(\d{1,2})[/\-](\d{1,2})[/\-](\d{2,4})", text)
    if m:
        try:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            year = 2000 + y if y < 100 else y
            if 1 <= d <= 31 and 1 <= mo <= 12:
                return date(year, mo, d)
        except (ValueError, TypeError):
            pass

    return date.today()


# ── Main Parser ────────────────────────────────────────────────────────────────

def parse_sms(sms_text: str) -> SMSParseResult:
    """
    Parse a single bank SMS message.

    Returns SMSParseResult with status one of:
      success        — debit transaction parsed
      skipped_income — credit/refund (not an expense)
      skipped_otp    — OTP/verification message
      failed         — could not extract amount or txn_type
    """
    if not sms_text or not sms_text.strip():
        return SMSParseResult(raw_sms=sms_text or "", status="failed",
                              error="Empty input")

    text = sms_text.strip()

    # Skip OTP messages immediately
    if OTP_SIGNALS.search(text):
        return SMSParseResult(raw_sms=text, status="skipped_otp",
                              error="OTP/verification message")

    bank     = identify_bank(text)
    txn_type = identify_txn_type(text)
    amount   = extract_amount(text)

    # Skip income/credit transactions
    if txn_type == "credit":
        return SMSParseResult(
            raw_sms=text, status="skipped_income",
            bank=bank, txn_type=txn_type, amount=amount,
        )

    # Must have at least an amount
    if amount is None:
        return SMSParseResult(raw_sms=text, status="failed",
                              bank=bank, error="Amount not found")

    # If txn_type ambiguous but amount found — assume debit
    if txn_type is None:
        txn_type = "debit"

    merchant       = extract_merchant(text)
    account_suffix = extract_account_suffix(text)
    txn_date       = extract_date(text)

    return SMSParseResult(
        raw_sms=text,
        status="success",
        bank=bank,
        txn_type=txn_type,
        amount=amount,
        merchant=merchant or "Unknown Merchant",
        account_suffix=account_suffix,
        txn_date=txn_date,
        parse_source="regex_pattern_matching",
    )


# ── Bulk Parser ────────────────────────────────────────────────────────────────

def parse_bulk(sms_list: list[str]) -> BulkParseResult:
    """
    Parse a list of SMS messages.
    Splits on common delimiters (blank lines, SMS separators).
    """
    results = [parse_sms(sms) for sms in sms_list if sms.strip()]

    success = sum(1 for r in results if r.status == "success")
    failed  = sum(1 for r in results if r.status == "failed")
    skipped = sum(1 for r in results if r.status.startswith("skipped"))

    return BulkParseResult(
        total=len(results),
        success=success,
        failed=failed,
        skipped=skipped,
        results=results,
    )


def split_sms_text(raw_text: str) -> list[str]:
    """
    Split a pasted block of SMS messages into individual messages.
    Handles double-newline, '---' and numbered SMS separators.
    """
    # Try double-newline split first
    parts = re.split(r"\n{2,}", raw_text.strip())
    if len(parts) >= 2:
        return [p.strip() for p in parts if p.strip()]

    # Try numbered SMS separators: "1.", "2.", etc.
    parts = re.split(r"\n(?=\d+[\.\)])", raw_text.strip())
    if len(parts) >= 2:
        return [p.strip() for p in parts if p.strip()]

    # Try "---" or "===" separators
    parts = re.split(r"\n[-=]{3,}\n", raw_text.strip())
    if len(parts) >= 2:
        return [p.strip() for p in parts if p.strip()]

    # Fallback: treat whole text as one SMS
    return [raw_text.strip()]
