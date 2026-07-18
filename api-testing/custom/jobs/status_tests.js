// ── Jobs: Status Tests ───────────────────────────────────────────────
pm.test('Returns 200 OK', function () {
    pm.response.to.have.status(200);
});
pm.test('Job has status field', function () {
    const json = pm.response.json();
    pm.expect(json).to.have.property('job_id');
    pm.expect(json).to.have.property('status');
    console.log('Job status:', json.status, '| Result:', JSON.stringify(json.result));
});
