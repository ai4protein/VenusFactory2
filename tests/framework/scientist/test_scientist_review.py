"""Synthetic Scientist navigation only. No jobs, files or scientific tasks."""

import pytest

from framework.review_probe import check_case, probe, reviewed


@pytest.mark.parametrize("source", reviewed("scientist"))
def test_prior_scientist_choices_remain_correct(source):
    check_case(source)


def test_inherited_files_preference_never_selects_an_unavailable_view():
    probe("""
        import assert from 'node:assert/strict';
        import { replay, recommend } from './frontend/src/lib/reviewLearning.ts';
        const context = {phase: 'waiting', repeat: true, views: ['overview', 'activity', 'files']};
        const second = {phase: 'interrupted', repeat: false, views: ['overview', 'activity']};
        const votes = Array.from({length: 24}, (_, i) => ({
            ...(i < 12 ? context : second), id: (i + 1).toString(16).padStart(64, '0'),
            choice: i < 12 ? 'files' : 'activity',
        }));
        const first = replay('scientist', votes.slice(0, 12));
        assert.equal(recommend(first, context), 'files');
        assert.equal(recommend(first, second), 'overview');
        const state = replay('scientist', votes);
        assert.deepEqual(state.history.map(step => step.accepted), [true, true]);
        assert.deepEqual(state.history.map(step => step.parent), [0, 1]);
        assert.equal(state.version, 2);
        assert.equal(recommend(state, second), 'activity');
        assert.equal(recommend(state, context), 'files');
        const noFiles = {...context, views: ['overview', 'activity']};
        assert.ok(noFiles.views.includes(recommend(state, noFiles)));
        assert.equal(recommend(state, context), 'files');
    """)


def test_two_new_hits_cannot_erase_a_correct_interrupted_view():
    probe("""
        import assert from 'node:assert/strict';
        import { replay, recommend } from './frontend/src/lib/reviewLearning.ts';
        const context = {phase: 'interrupted', repeat: true, views: ['overview', 'activity', 'files']};
        const votes = Array.from({length: 24}, (_, i) => ({
            ...context, id: (i + 1).toString(16).padStart(64, '0'),
            choice: i < 12 || i === 23 ? 'activity' : 'files',
        }));
        const prior = replay('scientist', votes.slice(0, 12));
        assert.equal(recommend(prior, context), 'activity');
        // The last panel favours files 2 to 1. Switching would lose the last correct hit.
        const reviewed = replay('scientist', votes);
        assert.deepEqual(reviewed.history.map(step => step.accepted), [true, false]);
        assert.equal(reviewed.history[1].parent, 1);
        assert.equal(reviewed.history[1].reason, 'lost');
        assert.deepEqual(reviewed.history[1].future, {before: 1, after: 2, gained: 2, lost: 1});
        assert.equal(reviewed.version, 1);
        assert.equal(recommend(reviewed, context), 'activity');
    """)
