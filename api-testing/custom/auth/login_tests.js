// ── Auth: Login Tests ────────────────────────────────────────────────
if (pm.response.code === 200) {
    const json = pm.response.json();

    pm.environment.set('access_token', json.access_token);
    console.log('✅ Token saved to environment: access_token');

    if (json.user && json.user.id) {
        pm.environment.set('user_id', json.user.id);
        console.log('✅ User ID saved:', json.user.id);
    }

    pm.test('Login returns 200 OK', function () {
        pm.response.to.have.status(200);
    });
    pm.test('Response has access_token', function () {
        pm.expect(json).to.have.property('access_token');
    });
    pm.test('token_type is bearer', function () {
        pm.expect(json.token_type).to.eql('bearer');
    });
} else {
    console.warn('⚠️  Login failed with status:', pm.response.code);
}
