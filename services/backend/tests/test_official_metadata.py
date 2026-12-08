"""Official taxonomy migration; arbitrary origins still fail closed."""
import pytest
from app import sources


def test_taxonomy_follows_official_documented_labs_download(monkeypatch):
    url='https://labs.overturemaps.org/web-tools/taxonomy-explorer/taxonomy/2026-10-21.0/taxonomy.csv'
    calls=[]
    def fetch(value):
        calls.append(sources.trusted_url(value))
        if value==sources.TAXONOMY_PAGE:return ('<a href="'+url+'">Taxonomy</a>').encode()
        if value==url:return b'primary\nit_consultant\nmarketing_agency\n'
        raise AssertionError('Unexpected network request in offline fixture')
    monkeypatch.setattr(sources,'official_get',fetch)
    result=sources.taxonomy()
    assert result['url']==url and result['keys']==['it_consultant','marketing_agency']
    assert len(result['sha256'])==64 and calls==[sources.TAXONOMY_PAGE,url]


@pytest.mark.parametrize('url',[
    'http://labs.overturemaps.org/taxonomy.csv',
    'https://labs.overturemaps.org.evil.example/taxonomy.csv',
    'https://evil.example/labs.overturemaps.org/taxonomy.csv',
    'https://name:secret@labs.overturemaps.org/taxonomy.csv',
    'https://labs.overturemaps.org:8443/taxonomy.csv',
    'https://127.0.0.1/taxonomy.csv',
])
def test_metadata_origin_check_is_not_a_domain_suffix_exception(url):
    with pytest.raises(ValueError):sources.trusted_url(url)
