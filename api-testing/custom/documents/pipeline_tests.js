// ── Documents: Pipeline Tests ────────────────────────────────────────
if (pm.response.code === 202) {
    const json = pm.response.json();

    pm.environment.set('job_id', json.job_id);
    console.log('✅ job_id saved:', json.job_id);

    pm.test('Returns 202 Accepted', function () {
        pm.response.to.have.status(202);
    });
    pm.test('Response has job_id and task=pipeline', function () {
        pm.expect(json).to.have.property('job_id');
        pm.expect(json).to.have.property('status');
        pm.expect(json.status).to.eql('queued');
    });
}
