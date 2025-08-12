from pydantic import BaseModel, Field
from typing import Optional

class ProductCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=64, description="Unique SKU")
    name: str = Field(..., min_length=1, max_length=200)
    price: float = Field(..., gt=0) #price must be greater than 0
    stock: int  = Field(..., ge=0) #stock must be greater than or equal to 0

class Product(ProductCreate):
    id: int = Field(..., ge=1) #id must be greater than or equal to 1


class ProductUpdate(BaseModel):
    sku: Optional[str] = Field(None, min_length=1, max_length=64)
    name: Optional[str] = Field(None, min_length=1, max_length=200)
    price: Optional[float] = Field(None, gt=0) #price must be greater than 0
    stock: Optional[int] = Field(None, ge=0) #stock must be greater than or equal to 0