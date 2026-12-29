# References for the integration design

All pages were read on 30 December 2026. Numbers match the brackets in `integration-design.html`. This is a student's reading of public documents, not legal advice.

## Telephony
1. Twilio, `<Gather>`: https://www.twilio.com/docs/voice/twiml/gather. Used for collecting key presses and speech, the `action` webhook, and Hindi (`hi-IN`) support.
2. Twilio, Webhooks security: https://www.twilio.com/docs/usage/webhooks/webhooks-security. Used for checking `X-Twilio-Signature`.
3. Twilio, Webhook connection overrides: https://www.twilio.com/docs/usage/webhooks/webhooks-connection-overrides. Used for the default 15-second limit, and the default of one retry, on connection failure only.
4. Twilio, Call resource: https://www.twilio.com/docs/voice/api/call-resource. Used for the call API, final call statuses, and `SequenceNumber` for out-of-order callbacks. We saw no idempotency key for creating a call.
5. Exotel, Connect Number to Call Flow: https://developer.exotel.com/docs/voice-v1/api-reference/connect-to-flow. Used for the call API path. The page mentions no idempotency key.
6. Exotel, Webhooks and Callbacks: https://developer.exotel.com/docs/references/webhooks. Used for the 15-second limit, up to 2 retries, duplicate webhooks, and the advice to check IP ranges. The page describes no signature.
7. Exotel, StatusCallback: https://developer.exotel.com/docs/voice-v1/api-reference/status-callback. Used for final statuses and `CustomField`, which can carry our visit reference.
8. Exotel, Gather applet: https://docs.exotel.com/business-phone-system/gather-applet. Used for keypad input and the 5-second limit on the dynamic URL. The page covers keypad digits only, so spoken details on Exotel would need a separate speech step.

## Reliability
9. LangGraph, Interrupts: https://docs.langchain.com/oss/python/langgraph/interrupts. Used for `Command(resume=...)`, `thread_id`, and the rule that a resumed node reruns from its start.
10. microservices.io, Transactional outbox: https://microservices.io/patterns/data/transactional-outbox.html. Used for the outbox, and for why receivers must accept repeats.
11. Stripe, Idempotent requests: https://docs.stripe.com/api/idempotent_requests. Used as the model for the `Idempotency-Key` header.

## Indian rules
12. TRAI, TCCCPR (Third Amendment) Regulations, 18 September 2026: https://www.trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf. Used for the meaning of "service call" and the duty to declare automated (A2P) calls and caller numbers in advance. That duty starts 60 days after Gazette publication; we did not confirm the Gazette date.
13. TRAI, 1601-series direction (Phase I), 10 August 2026: https://www.trai.gov.in/sites/default/files/2026-08/Direction_10082026.pdf. Used for 1601 covering sectors other than banking, finance, insurance and government, with no promotional calls.
14. TRAI, Press Release 164/2026 (Phase II), 27 November 2026: https://www.trai.gov.in/sites/default/files/2026-11/PR_No164of2026.pdf. Used for the list of added sectors, which does not name home-appliance repair.
15. PIB, DPDP Rules 2025 note, 17 November 2025: https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf. Used for the 14 November 2025 notification, the 18-month phase-in, and breach notices.
16. Cyril Amarchand Mangaldas, client alert on the DPDP Rules, November 2025: https://www.cyrilshroff.com/wp-content/uploads/2025/11/Client-Alert-DPDP-Rules-Nov-2025.pdf. Used for one-year log retention, access controls and 72-hour breach reporting. This is a law firm's summary; we did not read the Gazette text.
