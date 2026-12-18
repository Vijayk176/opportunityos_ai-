"""Response schemas for public statistics."""
from pydantic import BaseModel


class PublicStats(BaseModel):
    open_opportunities: int
    expired_opportunities: int
    categories: int
    countries: int
    fully_funded_open: int
    sample_data_only: bool  # true while every listing is seeded sample data
