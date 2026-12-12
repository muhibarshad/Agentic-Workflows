"""
External integration adapters (Phase 9).

Each integration has an abstract base + a SIMULATED adapter that records
the side effect in our own DB (``outbound_messages`` / ``leads``) instead of
calling a third-party API. Real connectors (SMTP, HubSpot, WhatsApp Cloud)
plug in behind the same interface later, selected per workspace via
``BusinessProfile.integrations``.
"""
