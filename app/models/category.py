"""Category and MerchantDictionary models."""

from app.extensions import db


class Category(db.Model):
    """Expense category (Food, Transport, Bills, etc.)."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    icon = db.Column(db.String(10))       # emoji
    color = db.Column(db.String(10))      # hex color
    is_essential = db.Column(db.Boolean, default=False)

    transactions = db.relationship("Transaction", backref="category", lazy="dynamic")
    budgets = db.relationship("Budget", backref="category", lazy="dynamic")
    merchant_dict = db.relationship("MerchantDictionary", backref="category", lazy="dynamic")

    def __repr__(self):
        return f"<Category {self.name}>"


class MerchantDictionary(db.Model):
    """Maps known merchant names to categories for fast lookup."""

    __tablename__ = "merchant_dictionary"

    id = db.Column(db.Integer, primary_key=True)
    merchant_name = db.Column(db.String(200), unique=True, nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"))
    is_indian = db.Column(db.Boolean, default=True)

    def __repr__(self):
        return f"<Merchant {self.merchant_name}>"
