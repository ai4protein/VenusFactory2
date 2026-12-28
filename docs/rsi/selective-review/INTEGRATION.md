# Integration observations before external evaluation

The first integrated run of the transition diagnostics passed 13 of
14 tests. The evaluator already read the new split by preceding harm but
the three-stage diagnostic had no such fields yet. The missing key was
e_harm_gain. Both sides now share the split. The affected synthetic
replay and all other study tests passed after integration.

The first delivery checker verified hashes but accepted inconsistent
synthetic records if the fixture also replaced the enclosing digest.
These cases included a trailing null in the exposure log, inconsistent
delivery status and issue lists, and a non-numeric cost. The checker now
enforces those invariants even when recomputing a digest.

An integrated test discovery run subsequently failed when an imported
delivery helper left another study directory first on the module search
path. That directory also had a test named test_independent. The public
meter now restores the search path after importing the locked delivery
helper. A separate test verifies the selected independent oracle and
delivery adapter directories.

None of these issues involved an external outcome or changed a writer request.
The earlier [sampling fixture issue](PREFLIGHT.md) predates dispatch.
