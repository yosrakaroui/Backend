from datetime import datetime

from ..extensions import db


class Promo(db.Model):
    __tablename__ = "promos"
    __table_args__ = (
        db.UniqueConstraint("website_id", "product_url", name="uq_promo_website_product"),
    )

    id = db.Column(db.Integer, primary_key=True)
    website_id = db.Column(db.Integer, db.ForeignKey("websites.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True)

    title = db.Column(db.String(255), nullable=True)
    product_url = db.Column(db.String(500), nullable=False)
    price = db.Column(db.Float, nullable=True)
    old_price = db.Column(db.Float, nullable=True)
    discount_percentage = db.Column(db.Float, nullable=True)
    image_url = db.Column(db.String(500), nullable=True)
    currency = db.Column(db.String(8), nullable=True)

    scraped_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    website = db.relationship("Website", lazy="joined")
    category = db.relationship("Category", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "website": {"id": self.website.id, "name": self.website.name} if self.website else None,
            "category": self.category.to_dict() if self.category else None,
            "title": self.title,
            "product_url": self.product_url,
            "price": self.price,
            "old_price": self.old_price,
            "discount_percentage": self.discount_percentage,
            "image_url": self.image_url,
            "currency": self.currency,
            "scraped_at": self.scraped_at.isoformat() if self.scraped_at else None,
        }
