from datetime import datetime

from ..extensions import db


class Website(db.Model):
    __tablename__ = "websites"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    url = db.Column(db.String(500), unique=True, nullable=False)
    selector_config = db.Column(db.JSON, nullable=True)
    discovery_config = db.Column(db.JSON, nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    last_scraped_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    products = db.relationship(
        "WebsiteProduct",
        backref="website",
        lazy="selectin",
        cascade="all, delete-orphan",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "url": self.url,
            "selector_config": self.selector_config,
            "discovery_config": self.discovery_config,
            "is_active": self.is_active,
            "last_scraped_at": self.last_scraped_at.isoformat() if self.last_scraped_at else None,
            "product_count": len(self.products),
        }


class WebsiteProduct(db.Model):
    __tablename__ = "website_products"
    __table_args__ = (
        db.UniqueConstraint("website_id", "product_url", name="uq_website_product_url"),
    )

    id = db.Column(db.Integer, primary_key=True)
    website_id = db.Column(db.Integer, db.ForeignKey("websites.id", ondelete="CASCADE"), nullable=False)
    product_url = db.Column(db.String(500), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    category = db.relationship("Category", lazy="joined")

    def to_dict(self):
        return {
            "id": self.id,
            "website_id": self.website_id,
            "product_url": self.product_url,
            "category_id": self.category_id,
            "category": self.category.to_dict() if self.category else None,
            "is_active": self.is_active,
        }
