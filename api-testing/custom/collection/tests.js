// ── Collection-level Test ────────────────────────────────────────────
// Runs after EVERY response. Baseline performance check.
pm.test('Response time is under 10s', function () {
    pm.expect(pm.response.responseTime).to.be.below(10000);
});
