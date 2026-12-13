"""Synthetic Agent navigation only. No chat or provider calls."""

import pytest

from framework.review_probe import check_case, probe, reviewed


@pytest.mark.parametrize("source", reviewed("agent"))
def test_prior_agent_choices_remain_correct(source):
    check_case(source)


def test_process_view_is_learned_only_after_a_complete_batch():
    probe("""
        import assert from 'node:assert/strict';
        import { replay, recommend } from './frontend/src/lib/reviewLearning.ts';
        const context = {phase: 'complete', repeat: false, views: ['overview', 'activity']};
        const votes = Array.from({length: 12}, (_, i) => ({
            ...context, id: (i + 1).toString(16).padStart(64, '0'), choice: 'activity',
        }));
        const pending = replay('agent', votes.slice(0, 11));
        assert.equal(pending.frozen, true);
        assert.equal(pending.pending, 11);
        assert.equal(pending.version, 0);
        assert.equal(pending.history.length, 0);
        assert.equal(recommend(pending, context), 'overview');
        const ready = replay('agent', votes);
        assert.deepEqual(ready.history.map(step => step.accepted), [true]);
        assert.deepEqual(ready.history[0].future, {before: 0, after: 3, gained: 3, lost: 0});
        assert.equal(ready.version, 1);
        assert.equal(recommend(ready, context), 'activity');
    """)


def test_invalid_or_reused_record_ids_cannot_cast_extra_votes():
    probe("""
        import assert from 'node:assert/strict';
        import { replay } from './frontend/src/lib/reviewLearning.ts';
        const vote = {
            id: 'a'.repeat(64), phase: 'complete', repeat: false,
            views: ['overview', 'activity'], choice: 'activity',
        };
        assert.throws(() => replay('agent', [{...vote, id: 'invalid'}]));
        assert.throws(() => replay('agent', [vote, {...vote, repeat: true, choice: 'overview'}]));
    """)
