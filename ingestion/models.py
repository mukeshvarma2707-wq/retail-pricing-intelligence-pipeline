from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator


class ProductSnapshot(BaseModel):
    scraped_at: datetime
    retailer: str
    sku_id: str
    category: str
    brand: str
    product_name: str
    mrp: float = Field(gt=0, description="Maximum Retail Price must be > 0")
    selling_price: float = Field(gt=0, description="Selling price must be > 0")
    bank_offer_text: Optional[str] = None
    bank_discount_amount: float = Field(ge=0, default=0.0)
    effective_price: float = Field(gt=0)
    in_stock: bool

    @field_validator("selling_price")
    @classmethod
    def selling_cannot_exceed_mrp(cls, v, info):
        mrp = info.data.get("mrp")
        if mrp and v > mrp * 1.05:  # 5% buffer for rare dynamic pricing quirks
            raise ValueError(f"Selling price ({v}) exceeds MRP ({mrp})")
        return v