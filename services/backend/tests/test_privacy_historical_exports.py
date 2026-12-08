"""Explicit privacy actions remove retained invalid exports, never outside files."""
from types import SimpleNamespace as NS

from app.config import settings
from app.db import Export
from app.privacy import invalidate_exports


def test_explicit_privacy_removes_valid_and_retained_invalid_workbooks(monkeypatch,tmp_path):
    data=tmp_path/'data';exports=data/'exports';extracts=data/'extracts'
    exports.mkdir(parents=True);extracts.mkdir()
    records=[NS(id='current-workbook',valid=True),NS(id='historical-workbook',valid=False),NS(id='../unrelated',valid=False)]
    for record in records[:2]:(exports/f'{record.id}.xlsx').write_bytes(b'OFFLINE private contact workbook')
    unrelated=data/'unrelated.xlsx';unrelated.write_bytes(b'unrelated retained bytes')
    other=exports/'not-a-record.xlsx';other.write_bytes(b'unrelated workbook')
    cache=extracts/'discovery.json';cache.write_text('{"OFFLINE":"contact evidence"}')
    class FakeDB:
        def scalars(self,statement):
            # Exercise actual SQL selection against the fake records. The old
            # valid-only predicate would leave historical bytes behind.
            assert statement.column_descriptions[0]['entity'] is Export
            return [r for r in records if r.valid] if statement._where_criteria else records
    monkeypatch.setattr(settings,'data_dir',data)
    invalidate_exports(FakeDB())
    assert all(record.valid is False for record in records)
    assert not (exports/'current-workbook.xlsx').exists()
    assert not (exports/'historical-workbook.xlsx').exists()
    assert not cache.exists()
    assert unrelated.read_bytes()==b'unrelated retained bytes'
    assert other.read_bytes()==b'unrelated workbook'


def test_privacy_never_deletes_through_linked_export_directory(monkeypatch,tmp_path):
    data=tmp_path/'data';data.mkdir();outside=tmp_path/'unrelated';outside.mkdir()
    original=outside/'historical.xlsx';original.write_bytes(b'not owned by the application')
    (data/'exports').symlink_to(outside,target_is_directory=True)
    record=NS(id='historical',valid=False)
    class FakeDB:
        def scalars(self,statement):return [record]
    monkeypatch.setattr(settings,'data_dir',data)
    invalidate_exports(FakeDB())
    assert original.read_bytes()==b'not owned by the application' and record.valid is False
