"""
Veyra Platform - Common Schemas
"""
from typing import Generic, TypeVar, List
from pydantic import BaseModel, Field

T = TypeVar("T")

class MessageResponse(BaseModel):
    message: str
    success: bool = True

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int
