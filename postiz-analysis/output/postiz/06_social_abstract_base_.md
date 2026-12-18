# Chapter 6: Social Abstract Base

[Previous Chapter: Integration Manager](05_integration_manager_.md)

## Why do we need a Social Abstract Base?

Imagine a user wants to **publish a post** on several different social platforms (Twitter, Instagram, TikTok, …).  
Each platform has its own API, authentication flow, and quirks.  
If we wrote a separate implementation for every platform, the code would become a tangled mess and any change (e.g., a new authentication token) would have to be duplicated everywhere.

The **Social Abstract Base** is a *common blueprint* that all providers inherit from.  
It gives us:

* a shared way to make safe HTTP requests,
* utilities for media handling,
* a standard error‑classification system,
* the basic contract for actions like **posting**, **mentioning**, and **checking status**.

By extending this class, each provider only needs to supply the platform‑specific details, while common logic such as retry handling, token management, and response formatting is reused automatically.

### Key concepts (beginner friendly)

| Concept | Plain‑English explanation |
|---------|---------------------------|
| **Social Abstract Base** | A base class that defines the common API (post, check, etc.) and shared helpers. All providers inherit from it. |
| **Provider** | A concrete class that implements the abstract methods for a specific platform (e.g., Twitter). |
| **Identifier** | A short name (`twitter`, `instagram`) that uniquely identifies the provider. |
| **Token** | The authentication credential (Bearer token, API key, etc.) used to talk to the platform. |
| **Media** | Images, videos, or other files that a post may contain. |
| **Error classification** | Errors are turned into typed objects (`RefreshToken`, `BadBody`, `Disconnect`, …) so the caller can react appropriately. |
| **Safe fetch** | A wrapper around `fetch` that prevents Server‑Side Request Forgery (SSRF) attacks. |

## How to use the abstraction to solve the “publish a post” use case

1. **Create a concrete provider** that extends `SocialAbstract`.  
2. **Implement the required methods** (`post`, `checkValidity`, `finalizePost`, …).  
3. **Call the method** from your controller or service, passing the user’s token, the post data, and the integration object.  
4. The provider re‑uses the base class helpers (safe `fetch`, error classification) and returns a normal `Response` or throws a specific error.

### Example: a minimal Twitter provider (≤ 10 lines)

```ts
import { SocialAbstract } from '@gitroom/nestjs-libraries/integrations/social.abstract';

export class TwitterProvider extends SocialAbstract {
  identifier = 'twitter';

  async post(token: string, data: any, integration: any) {
    const resp = await this.fetch(
      'https://api.twitter.com/2/posts',
      {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify(data),
      }
    );
    return resp;
  }
}
```

*Explanation*:  
- The class sets its `identifier`.  
- The `post` method calls the inherited `fetch` helper, adds the required `Authorization` header, and sends the JSON payload.  
- The method returns the raw `Response` object, which the caller can inspect (`resp.ok`, `resp.json()`, …).

### Example: using the provider (≤ 5 lines)

```ts
const twitter = new TwitterProvider();
const result = await twitter.post(userToken, { text: 'Hello world!' }, integration);
console.log('Posted?', result.ok);
```

*Explanation*:  
- We instantiate the provider, call `post` with the user’s token and the post data, and log whether the request succeeded.

### Example: checking post validity (≤ 5 lines)

```ts
const ok = await twitter.checkValidity(
  [{ path: 'uploads/photo.jpg' }],
  {},
  {}
);
console.log('Media valid?', ok);
```

*Explanation*:  
- The base class supplies a default implementation that always returns `true`.  
- If a provider needs custom validation (e.g., image dimensions), it overrides this method.

## What happens when `post` is called? (step‑by‑step)

1. **Controller** receives an HTTP request to create a post.  
2. It creates an instance of the concrete provider (e.g., `TwitterProvider`).  
3. The provider’s `post` method is invoked, which in turn calls the **protected `fetch`** method from the abstract base.  
4. `fetch` logs the request (`setHeartbeatDetails`), performs the HTTP request through the **SSRF‑safe dispatcher**, and checks the HTTP status.  
5. If the status is an error (≥ 400), `handleErrors` classifies the failure (e.g., `refresh-token`, `bad-body`) and either throws a specific error or returns a `BadBody` response.  
6. On success, the `Response` object is returned to the caller, which can then format the result for the user.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Controller as HTTP Controller
    participant Abstract as SocialAbstract
    participant Provider as TwitterProvider
    participant Server as HTTP Server
    Controller->>Abstract: call post(...)
    Abstract->>Provider: delegate to provider.post()
    Provider->>Server: send HTTP request (fetch)
    Server-->>Provider: response (200 or error)
    Provider-->>Abstract: return response or throw error
    Abstract-->>Controller: return result
```

*Explanation*:  
- The **Controller** triggers the workflow.  
- The **Abstract** class forwards the work to the concrete **Provider**.  
- The **Provider** talks to the **Server** via the safe `fetch`.  
- The **Server** replies, and the **Abstract** passes the result back to the **Controller**.

## Deeper look at the internal implementation

The core of the abstraction lives in `libraries/nestjs-libraries/src/integrations/social.abstract.ts`.  
Below is a simplified excerpt that shows the **`fetch`** method (the heart of safe HTTP calls). Each line is kept under 10 lines.

```ts
protected async fetch(
  url,
  options = {},
  identifier = ''
) {
  setHeartbeatDetails(`fetch ${stripQuery(url)}`);
  const request = await fetch(url, { ...options, dispatcher: getSsrfSafeDispatcher() });
  if (request.status >= 400) {
    const json = await request.text();
    const err = this.handleErrors(json, request.status);
    if (err) throw err;
    throw new BadBody(identifier, json, options.body || '{}', 'Unknown Error');
  }
  return request;
}
```

*Explanation of each line*:

1. **Log the request** – `setHeartbeatDetails` records the URL for monitoring.  
2. **Perform the request** – `fetch` is called with the **SSRF‑safe dispatcher** to block malicious URLs.  
3. **Error handling** – If the HTTP status is 400 or higher, we read the response body, classify the error with `handleErrors`, and either re‑throw the classified error or wrap it in a `BadBody`.  
4. **Success** – Otherwise the original `Response` object is returned unchanged.

Other important helpers in the same file (e.g., `readOrFetch`, `mediaChunk`, `mediaStream`) all follow the same pattern: they use the **SSRF‑safe** utilities, enforce timeouts, and translate low‑level errors into the typed `ApplicationFailure` hierarchy (`BadBody`, `RefreshToken`, `Disconnect`, …). This keeps the public API simple while giving providers a robust, reusable foundation.

## Conclusion

We now have a clear, beginner‑friendly view of the **Social Abstract Base**:

* It provides a shared blueprint for all social platform providers.  
* Common concerns (safe HTTP, media handling, error classification) are implemented once and reused.  
* Concrete providers only need to implement the platform‑specific details, keeping their code short and focused.

You can now build new integrations quickly, reuse existing logic across projects, and maintain a consistent experience for end users.

[Next Chapter: Social Provider Contract](07_social_provider_contract_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)