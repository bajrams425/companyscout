from typing import Literal
from pydantic import BaseModel, Field, model_validator, ConfigDict, StrictInt

LEGAL_FORMS = ['GmbH', 'UG (haftungsbeschränkt)', 'AG', 'OHG', 'KG', 'GmbH & Co. KG', 'e.K.']


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class ProfileInput(StrictModel):
    name: str = Field(min_length=2, max_length=140)
    keywords: list[str] = Field(min_length=1, max_length=60)
    exclusions: list[str] = Field(default_factory=list, max_length=60)
    taxonomy: list[str] = Field(min_length=1, max_length=30)
    decision_role_weights: dict[str,StrictInt] | None = None

    @model_validator(mode='after')
    def strings(self):
        for group in (self.keywords, self.exclusions, self.taxonomy):
            if any(not s.strip() or len(s) > 120 for s in group):
                raise ValueError('Profile entries must contain 1–120 characters.')
        from .decision_roles import validate_role_weights
        validate_role_weights(self.decision_role_weights)
        return self


class RunInput(StrictModel):
    title: str = Field(default='Company research', min_length=1, max_length=160)
    country: Literal['DE'] = 'DE'
    geography_mode: Literal['municipality', 'state', 'bbox'] = 'municipality'
    area_ids: list[str] = Field(default_factory=list, max_length=100)
    bbox: list[float] | None = None
    profile_ids: list[str] = Field(min_length=1, max_length=20)
    legal_forms: list[str] = Field(min_length=1, max_length=7)
    max_candidates: int = Field(default=200, ge=1, le=1000)
    target_results: int = Field(default=50, ge=1, le=1000)
    max_pages: int = Field(default=8, ge=1, le=20)
    max_websites: int = Field(default=200, ge=1, le=1000)
    include_review: bool = True
    refresh: bool = False
    source: Literal['overture', 'osm', 'both', 'csv'] = 'overture'
    csv_text: str | None = Field(default=None, max_length=250000)

    @model_validator(mode='after')
    def valid(self):
        if any(x not in LEGAL_FORMS for x in self.legal_forms):
            raise ValueError('Unsupported legal form.')
        if self.target_results > self.max_candidates:
            raise ValueError('Target must not exceed candidate ceiling.')
        if self.geography_mode == 'bbox':
            if not self.bbox or len(self.bbox) != 4:
                raise ValueError('Provide west, south, east, north bounds.')
            w, s, e, n = self.bbox
            if not (5.5 <= w < e <= 15.6 and 47 <= s < n <= 55.2):
                raise ValueError('Diagnostic bounds must lie within Germany.')
            if (e-w)*(n-s) > 0.25:
                raise ValueError('Diagnostic bbox is limited to 0.25 square degrees; use imported areas for larger regions.')
        elif not self.area_ids:
            raise ValueError('Select at least one imported geographic area.')
        if self.source == 'csv' and not self.csv_text:
            raise ValueError('CSV content is required.')
        return self


class ContinueInput(StrictModel):
    additional_candidates: int = Field(default=200,ge=1,le=1000)
    additional_websites: int = Field(default=50,ge=1,le=200)


class CheckInput(StrictModel):
    claim: Literal['identity/registration', 'status', 'management']
    state: Literal['manually_verified', 'conflicting']
    reference: str = Field(min_length=5, max_length=500)
    notes: str = Field(min_length=3, max_length=2000)
