"""Synthetic Researcher navigation only. No reports or external sources."""

import pytest

from framework.review_probe import check_case, probe, reviewed


@pytest.mark.parametrize("source", reviewed("researcher"))
def test_prior_researcher_choices_remain_correct(source):
    check_case(source)


def test_final_three_report_choices_veto_an_earlier_sources_preference():
    probe("""
        import assert from 'node:assert/strict';
        import { replay, recommend } from './frontend/src/lib/reviewLearning.ts';
        const context = {phase: 'complete', repeat: true, views: ['overview', 'activity']};
        const votes = Array.from({length: 12}, (_, i) => ({
            ...context, id: (i + 1).toString(16).padStart(64, '0'),
            choice: i < 9 ? 'activity' : 'overview',
        }));
        const state = replay('researcher', votes);
        assert.deepEqual(state.history.map(step => step.accepted), [false]);
        const decision = state.history[0];
        assert.equal(decision.reason, 'lost');
        assert.deepEqual(decision.future, {before: 3, after: 0, gained: 0, lost: 3});
        assert.equal(decision.trials[decision.selected].validation.gained, 3);
        assert.equal(state.version, 0);
        assert.equal(recommend(state, context), 'overview');
        assert.throws(() => replay('researcher', [{...votes[0], choice: 'files'}]));
    """)
