"""Mileage selection (decision D14).

Priority: 1) the user's own figure  2) approved official claimed  3) independent tests are shown for
comparison only, never used as the base  4) otherwise mileage is unavailable. Nothing is ever invented.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from fueltrip_api.models import MileageReference


@dataclass
class MileageChoice:
    basis: str  # user_entered | official_claimed | unavailable
    kmpl: Decimal | None
    reference: MileageReference | None = None
    comparisons: list[MileageReference] = field(default_factory=list)


def approved_references(db: Session, variant_id: uuid.UUID, allow_fixtures: bool) -> list[MileageReference]:
    stmt = select(MileageReference).where(
        MileageReference.variant_id == variant_id, MileageReference.review_status == "approved"
    )
    if not allow_fixtures:
        stmt = stmt.where(MileageReference.is_test_fixture.is_(False))
    stmt = stmt.order_by(MileageReference.verified_on.desc().nulls_last(), MileageReference.created_at.desc())
    return list(db.scalars(stmt))


def choose(refs: list[MileageReference], user_kmpl: Decimal | None) -> MileageChoice:
    official = [r for r in refs if r.category == "official_claimed"]
    independent = [r for r in refs if r.category == "independent_test"]
    if user_kmpl is not None:
        return MileageChoice("user_entered", user_kmpl, None, independent + official)
    if official:
        return MileageChoice("official_claimed", official[0].kmpl, official[0], independent)
    return MileageChoice("unavailable", None, None, independent)
