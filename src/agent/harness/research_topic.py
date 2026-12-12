"""Shared purpose of a Scientist topic, independent of its UI or harness."""

def topic_context():
    from agent.rsi.artifacts.contract import guide
    return {
        'artifact_contract': guide(),
        'workflow': 'Scientist / RSI',
        'entry': 'One natural-language topic; optional wet-lab tables, sequences, structures, papers or notes.',
        'materials': {
            'experimental_data': 'Inspect actual columns, units, assay conditions, replicates, batches and missing values. '
                'Choose splits that match the scientific claim, keeping related variants, repeated measurements '
                'and held-out data separate as appropriate. Do not fabricate unavailable measurements.',
            'partial_papers': 'Read the supplied content. Distinguish reported evidence, unresolved questions and '
                'your proposed extension. Retrieve missing public details when possible; do not imply a full '
                'reproduction from an excerpt or invent unavailable experiments.',
            'prospective_models': 'Develop predictions or experiment-prioritization models with a declared scope '
                'and uncertainty. Separate retrospective validation from prospective wet-lab validation. '
                'Predicted candidates are hypotheses until measured.',
            'supplementary_models': 'Address a specific gap or limitation of the supplied study using its actual '
                'data and compatible public resources. Preserve provenance and state what was not reproduced.',
        },
        'cycle': ['PI direction', 'Plan', 'Implement and measure', 'Critic feedback',
                  'Revise and repeat', 'Independent Review', 'Deliver and register if admitted'],
        'model_outputs': ['reproducible source and fitted artifacts', 'measured baseline and revised generation',
                          'matched validation and final test report', 'prediction interface and model card',
                          'project README and downloadable package'],
        'completion': 'Use validated artifacts and the requested scientific outcome, not the number of iterations. '
            'A negative revision can justify retaining the baseline. Public registration remains an independent gate.',
    }
