# Pipedream Webhook Integration (Phase 0)

This integration enables Blue Manta to send event webhooks to Pipedream or similar platforms. This document describes the minimal event contract, headers, and payloads for Phase 0.

## Headers

- `X-Event-Type`: Event type string (e.g. `lead.created`)
- `X-Signature`: HMAC-SHA256 signature of the request body. Format: `sha256=<hex>`
- `Content-Type`: `application/json`

## Example Event Payloads

### LEAD_CREATED
```json
{
  "event_type": "lead.created",
  "timestamp": "2025-07-22T11:25:00Z",
  "organization": { "id": 12, "name": "Acme Co" },
  "chatbot": { "id": 5, "name": "SupportBot" },
  "lead": {
    "id": 345,
    "name": "John Doe",
    "email": "john@example.com",
    "phone": "+1-555-1212",
    "status": "new"
  }
}
```

### CONVERSATION_CLOSED
```json
{
  "event_type": "conversation.closed",
  "timestamp": "2025-07-22T11:27:10Z",
  "organization": { "id": 12, "name": "Acme Co" },
  "chatbot": { "id": 5, "name": "SupportBot" },
  "conversation": {
    "id": 789,
    "ended_at": "2025-07-22T11:27:00Z",
    "transcript_url": "https://app.example.com/conversations/789"
  },
  "visitor": {
    "id": 990,
    "email": "john@example.com",
    "name": "John Doe"
  }
}
```

### VISITOR_IDENTIFIED
```json
{
  "event_type": "visitor.identified",
  "timestamp": "2025-07-22T11:20:00Z",
  "organization": { "id": 12, "name": "Acme Co" },
  "chatbot": { "id": 5, "name": "SupportBot" },
  "visitor": {
    "id": 990,
    "session_id": "sess_abc123",
    "email": "john@example.com",
    "name": "John Doe"
  }
}
```

## Signature Verification

The signature is calculated as:

```
HMAC_SHA256(secret, body) -> hex digest
```

Header value:

```
X-Signature: sha256=<hex>
```

### Node.js Example
```js
const crypto = require('crypto');
const secret = process.env.WEBHOOK_SECRET;
const body = JSON.stringify(payload); // raw string
const signature = crypto.createHmac('sha256', secret).update(body).digest('hex');
// Compare to req.headers['x-signature'].replace('sha256=', '')
```

### Python Example
```python
import hmac
import hashlib
secret = b'supersecret'
body = b'{...}'  # raw request body
sig = hmac.new(secret, body, hashlib.sha256).hexdigest()
# Compare to request.headers['X-Signature'].replace('sha256=', '')
```

---

*All timestamps are UTC ISO8601 (e.g. 2025-07-22T11:25:00Z).*
*All keys are snake_case.*

// TODO: Add more event types, error handling, and dispatcher logic in future phases.
