// ── Shared: Auth Guard ───────────────────────────────────────────────
// Verifies that an access_token exists before sending the request.
// Inject this as a prerequest for any endpoint that REQUIRES auth.
const token = pm.environment.get('access_token');
if (!token || token === '') {
    console.error('❌ No access_token found in environment!');
    console.error('   → Run Signup or Login first to get a token.');
} else {
    console.log('✅ Token present, proceeding with request...');
}
