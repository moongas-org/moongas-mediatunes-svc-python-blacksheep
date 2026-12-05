from sqlalchemy import create_engine

from app.utils.pagination import seeded_positions


def test_seeded_positions_are_stable_and_page_without_overlap() -> None:
    engine = create_engine("sqlite:///:memory:")
    identifiers = [str(identifier) for identifier in range(50)]
    complete = seeded_positions(engine, identifiers, "seed", 0, 0)
    pages = [
        seeded_positions(engine, identifiers, "seed", offset, 7)
        for offset in range(0, len(identifiers), 7)
    ]
    assert [position for page in pages for position in page] == complete
    assert len(set(complete)) == len(identifiers)
    assert seeded_positions(engine, identifiers, "different", 0, 0) != complete
