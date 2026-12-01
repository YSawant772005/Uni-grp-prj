"""Register reference field names only, without seeding fictional universities or programmes.

Run with: python -m app.db.sync_field_taxonomy
"""
from sqlalchemy import select

from app.db.seed import FIELDS  # Existing reference taxonomy; no seed function is called.
from app.db.session import SessionLocal
from app.models import Field


def main() -> None:
    with SessionLocal() as db:
        known = set(db.scalars(select(Field.key)).all())
        missing = [(key, label) for key, label in FIELDS if key not in known]
        for key, label in missing:
            db.add(Field(key=key, display_name=label, is_active=True))
        db.commit()
        print(f"Reference fields available: {len(known) + len(missing)}; added: {len(missing)}")
        print("Only taxonomy rows were added; no universities/programmes/evidence were created.")


if __name__ == "__main__":
    main()
