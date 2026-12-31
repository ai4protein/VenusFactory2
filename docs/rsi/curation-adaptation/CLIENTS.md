# Public reconstruction of the delivery change

The [first six calls](TOOL_EVENTS.md) used the original client configuration. Check the assigned configuration of each later call in the release using the digests of `authoring.lock` and `delivery.lock`. Run from this directory on a checkout with LF endings.

```sh
python -B -S verify_usage.py AUTHORING
python -B -S verify_clients.py AUTHORING DELIVERY
```

The first command checks the assignment order, reservation and terminal projections, response status and quantities by generation, arm and cell. The second command checks that the original six slots still match their locked projection and that their three excluded offers remain absent. It verifies the amendment files, client argument digests, counts under both configurations and rejection case identifiers, using no private messages. An interrupted slot without a receipt must have a missing argument digest. All 156 slots remain in the assigned budget.

The public records certify consistency of the saved accounting. They cannot show the internal service configuration, the cost of unreported tokens or what operation an unclassified event attempted. Model and reasoning labels describe requests unless a separate confirmation is present.

The first artificial test reused a sequence with missing proposals outside the three specified failures. The stricter reader rejected this inconsistent fixture. The corrected fixture sets the three allowed deliveries to valid programs in this test alone. It retains a later interrupted reservation. The initial log has SHA-256 `28bfc0e3e54c0780d30666942252c9bc9db9bbd1e7f4758897f033aa26ddcb31`. The corrected test log has SHA-256 `41dc6b2e7eae19835c0269edaeb3f0915129250e94024c45ae9af7817cf5d1ad`.
