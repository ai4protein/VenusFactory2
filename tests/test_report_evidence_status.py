"""Offline tests for report citation retention. No service, queue or model calls."""
from copy import deepcopy
from unittest.mock import AsyncMock, patch

import pytest

from backend.web_v2 import research_recovery as recovery
from backend.web_v2 import research_report as report


def article(key='index'):
    return {'kind': 'literature', 'title': 'Archive ' + key, 'url': 'https://fixture.invalid/' + key,
            'publication_source': 'Catalog', 'evidence_level': 'abstract', 'text': 'Archival description.'}


def page():
    return {'kind': 'web', 'title': 'Archive index', 'url': article()['url'], 'provider': 'index',
            'evidence_level': 'search_snippet', 'text': 'Preview.', 'aliases': ['Catalogue']}


def test_empty_duplicate_and_full_collection_are_distinct():
    sources = []
    assert report.search_retention([], []) == {'status': 'empty', 'count': 0}
    rows = [article(), article()]
    kept = report.store_search_sources(sources, rows, 1)
    assert report.search_retention(rows, kept) == {'status': 'completed', 'count': 1}
    assert [s['id'] for s in sources] == ['S1']
    rows = [article('missing'), article(), article('missing')]
    kept = report.store_search_sources(sources, rows, 1)
    assert kept == sources
    assert report.search_retention(rows, kept) == {
        'status': 'partial', 'count': 1, 'omitted': 1, 'code': 'evidence_capacity'}
    rows = [article('missing')]
    kept = report.store_search_sources(sources, rows, 1)
    assert report.search_retention(rows, kept) == {
        'status': 'unavailable', 'count': 0, 'omitted': 1, 'code': 'evidence_capacity'}


def test_literature_and_page_merge_with_actual_provenance_in_either_order():
    for first, second in [(page(), article()), (article(), page())]:
        sources = []
        existing, = report.store_search_sources(sources, [first], 1)
        kept = report.store_search_sources(sources, [second, second], 1)
        assert len(sources) == len(kept) == 1 and kept[0] is existing
        assert existing['id'] == 'S1' and existing['kind'] == 'literature'
        assert existing['publication_source'] == 'Catalog' and existing['text'] == article()['text']
        assert 'provider' not in existing
        alias, = existing['source_aliases']
        assert alias['provider'] == 'index' and alias['aliases'] == ['Catalogue']


def test_user_content_and_previously_cited_sources_are_never_overwritten():
    material = dict(page(), id='S3', kind='user_material', text='Original notes.')
    prior = dict(page(), id='S1')
    sources = [material, prior]
    original = deepcopy(sources)
    assert not report.store_search_sources(sources, [article()], 2, protected={'S1'})
    kept = report.store_search_sources(sources, [article()], 3, protected={'S1'})
    assert sources[:2] == original
    assert len(kept) == 1 and kept[0]['id'] == 'S4'
    assert report.store_search_sources(sources, [page(), article()], 3, protected={'S1'}) == kept
    assert sources[:2] == original and len(sources) == 3


def test_same_title_different_urls_and_distinct_provider_names_survive():
    first = page()
    second = dict(first, provider='mirror')
    third = dict(first, url=first['url'] + '-other')
    sources = []
    kept = report.store_search_sources(sources, [first, second, third], 2)
    assert [s['id'] for s in kept] == ['S1', 'S2']
    assert kept[0]['provider'] == 'index' and kept[0]['source_aliases'][0]['provider'] == 'mirror'


def receipt_state():
    chapter = {'id': 'catalog', 'literature_query': 'Archive index',
               'retrieval': [{'tool': 'literature', 'status': 'unavailable'}]}
    link = {'fixture': True}
    return {'sources': [], 'chapters': [chapter], 'tool_receipts': {'chapter:catalog:literature': link}}, chapter, link


def raw_article(key):
    row = article(key)
    return {'title': row['title'], 'url': row['url'], 'abstractText': row['text'], 'evidence_level': 'abstract'}


@pytest.mark.asyncio
async def test_recovery_of_an_empty_receipt_is_terminal_without_a_hit():
    state, chapter, link = receipt_state()
    read = AsyncMock(return_value={'status': 'empty', 'records': []})
    with patch.object(recovery, 'recover_result', read):
        for _ in range(2):
            assert await recovery.recover_evidence(state, lambda: None, lambda rows: []) == set()
    assert read.await_count == 1 and link['consumed']
    assert chapter['retrieval'][0]['status'] == 'empty' and not chapter['topic_source_ids']


@pytest.mark.asyncio
async def test_recovery_preserves_partial_progress_and_can_finish_once_space_is_available():
    state, chapter, link = receipt_state()
    value = {'status': 'completed', 'records': [raw_article('first'), raw_article('second')]}
    read = AsyncMock(return_value=value)

    def add(rows):
        return report.store_search_sources(state['sources'], rows, limit)

    with patch.object(recovery, 'recover_result', read):
        limit = 1
        assert await recovery.recover_evidence(state, lambda: None, add) == {'catalog'}
        assert chapter['retrieval'][0]['status'] == 'partial' and not link.get('consumed')
        assert chapter['topic_source_ids'] == ['S1']
        assert chapter['retrieval_recovery']['code'] == 'evidence_capacity'
        assert await recovery.recover_evidence(state, lambda: None, add) == set()
        limit = 2
        assert await recovery.recover_evidence(state, lambda: None, add) == {'catalog'}
        assert chapter['topic_source_ids'] == ['S1', 'S2']
        assert chapter['retrieval'][0]['status'] == 'completed' and link['consumed']
        assert 'code' not in chapter['retrieval'][0] and 'retrieval_recovery' not in chapter
        assert await recovery.recover_evidence(state, lambda: None, add) == set()
    assert read.await_count == 3 and len(state['sources']) == 2


@pytest.mark.asyncio
@pytest.mark.parametrize('binding', ['citation', 'topic', 'already_present', 'full'])
async def test_recovering_a_page_as_an_article_preserves_history_and_reopens_only_for_new_evidence(binding):
    state, chapter, link = receipt_state()
    saved = dict(page(), id='S1')
    original = deepcopy(saved)
    state['sources'] = [saved]
    chapter['source_ids'] = ['S1'] if binding == 'citation' else []
    chapter['topic_source_ids'] = ['S1']
    if binding == 'already_present':
        state['sources'].append(dict(article(), id='S2'))
        chapter['topic_source_ids'].append('S2')

    def add(rows):
        return report.store_topic_sources(state, rows, 1 if binding == 'full' else 2)

    read = AsyncMock(return_value={'status': 'completed', 'records': [raw_article('index')]})
    with patch.object(recovery, 'recover_result', read):
        reopened = await recovery.recover_evidence(state, lambda: None, add)
        assert reopened == ({'catalog'} if binding in {'citation', 'topic'} else set())
        assert saved == original and state['sources'][0] is saved
        assert chapter['source_ids'] == (['S1'] if binding == 'citation' else [])
        if binding == 'full':
            assert not link.get('consumed') and chapter['topic_source_ids'] == ['S1']
            assert chapter['retrieval'][0]['code'] == 'evidence_capacity'
            return
        assert link['consumed'] and chapter['topic_source_ids'] == ['S2']
        assert len(state['sources']) == 2 and state['sources'][1]['kind'] == 'literature'
        chapter['retrieval'][0]['status'] = 'unavailable'
        assert await recovery.recover_evidence(state, lambda: None, add) == set()
        assert chapter['topic_source_ids'] == ['S2'] and len(state['sources']) == 2
