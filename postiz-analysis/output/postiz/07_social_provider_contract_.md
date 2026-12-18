# Chapter 7: Social Provider Contract

[Previous Chapter: Social Abstract Base](06_social_abstract_base_.md)

## Why do we need a Social Provider Contract?

Imagine a user wants to **publish a post** on several different social platforms (Twitter, Instagram, TikTok, …).  
Each platform has its own API, authentication flow, and quirks.  
If we wrote a separate implementation for every platform, the code would become a tangled mess and any change (e.g., a new authentication token) would have to be duplicated everywhere.

The **Social Provider Contract** is a *common blueprint* that all providers inherit from.  
It tells the framework:

* how to identify the provider (`identifier`);
* how to pass the authentication token;
* what a “post” looks like (`PostDetails`);
* how to schedule a post, check its status, and finalize it;
* which error types can appear (`RefreshToken`, `BadBody`, `Disconnect`, …).

By extending this contract, each provider only needs to supply the platform‑specific details, while common logic such as safe HTTP calls, retry handling, and response formatting is reused automatically.

### Key concepts (explained in plain words)

| Concept | Plain‑English explanation |
|---------|---------------------------|
| **Social Provider Contract** | A base class that defines the contract (methods, types, errors) every social integration must follow. |
| **Identifier** | A short name (`twitter`, `instagram`) that uniquely identifies the provider. |
| **Token** | The authentication credential (Bearer token, API key, etc.) used to talk to the platform. |
| **PostDetails** | The data structure that describes a post (message, settings, optional media). |
| **Pending / Ready / Completed** | States that describe where a post is in its lifecycle (the workflow may need to poll or call `finalizePost`). |
| **Error classification** | Errors are turned into typed objects so the caller can react appropriately (e.g., refresh the token). |
| **Safe fetch** | A wrapper around `fetch` that blocks malicious URLs (SSRF protection) and adds logging. |

## Solving the “publish a post” use case

1. **Create a concrete provider** that extends `SocialProvider`.  
2. **Implement the required methods** (`post`, `checkPostStatus`, `finalizePost`, …).  
3. **Call the method** from a controller or service, passing the user’s token, the post data, and the integration object.  
4. The provider re‑uses the base class helpers (safe `fetch`, error classification) and returns a normal `Response` or throws a specific error.

### Example: a minimal Twitter provider (≤ 10 lines)

```ts
import { SocialProvider } from '@gitroom/nestjs-libraries/integrations/social/social.provider.contract';

export class TwitterProvider extends SocialProvider {
  identifier = 'twitter';

  async post(id: string, token: string, posts: any, integration: any) {
    const resp = await this.fetch(
      'https://api.twitter.com/2/posts',
      { method: 'POST', headers: { Authorization: `Bearer ${token}` }, body: JSON.stringify(posts) }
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
const provider = new TwitterProvider();
const result = await provider.post('post-123', userToken, [{ message: 'Hello world!' }], integration);
console.log('Posted?', result.ok);
```

*Explanation*:  
- We instantiate the provider, invoke `post` with the user’s token and the post data, and log whether the request succeeded.

### Example: checking post status (≤ 5 lines)

```ts
const status = await provider.checkPostStatus(userToken, pending, integration);
console.log('Status:', status);
```

*Explanation*:  
- The base class supplies a default implementation that always returns `{ status: 'pending' }`.  
- If a provider needs custom polling logic, it overrides this method.

## What happens when `post` is called? (step‑by‑step)

1. **Controller** receives an HTTP request to create a post.  
2. It creates an instance of the concrete provider (e.g., `TwitterProvider`).  
3. The provider’s `post` method is invoked, which in turn calls the **protected `fetch`** method from the abstract base.  
4. `fetch` logs the request, performs the HTTP request through the **SSRF‑safe dispatcher**, and checks the HTTP status.  
5. If the status is an error (≥ 400), `handleErrors` classifies the failure (e.g., `refresh-token`, `bad-body`) and either throws a specific error or wraps it in a `BadBody`.  
6. On success, the `Response` object is returned to the caller, which can then format the result for the user.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Controller as HTTP Controller
    participant Provider as TwitterProvider
    participant Abstract as SocialAbstract
    participant Server as HTTP Server
    Controller->>Provider: call post(...)
    Provider->>Abstract: delegate to post()
    Abstract->>Server: send HTTP request (fetch)
    Server-->>Abstract: response (200 or error)
    Abstract-->>Provider: return result or throw error
    Provider-->>Controller: return response
```

*Explanation*:  
- The **Controller** triggers the workflow.  
- The **Abstract** class forwards the work to the concrete **Provider**.  
- The **Provider** talks to the **Server** via the safe `fetch`.  
- The **Server** replies, and the **Abstract** passes the result back to the **Controller**.

## Deeper look at the internal implementation

The contract lives in `libraries/nestjs-libraries/src/integrations/social/social.provider.contract.ts`.  
Below is a simplified excerpt that shows the **`post`** method signature and the **`fetch`** helper (each block ≤ 10 lines).

### 1️⃣ Post method signature (contract)

```ts
post(
  id: string,
  accessToken: string,
  postDetails: PostDetails[],
  integration: Integration
): Promise<PostResponse[]>;
```

*What it means*:  
- `id` – internal DB id of the post being scheduled.  
- `accessToken` – the auth token for the provider.  
- `postDetails` – array describing the post (message, settings, media).  
- `integration` – metadata about the connected channel.  
- Returns an array of `PostResponse` objects (each contains `id`, `postId`, `status`, …).

### 2️⃣ Safe `fetch` helper (core of the contract)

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

Other helpers (`readOrFetch`, `mediaChunk`, `mediaStream`) follow the same pattern: they use the **SSRF‑safe** utilities, enforce timeouts, and translate low‑level errors into the typed `ApplicationFailure` hierarchy (`BadBody`, `RefreshToken`, `Disconnect`, …). This keeps the public API simple while giving providers a robust, reusable foundation.

## Quick recap

* The **Social Provider Contract** gives every integration a shared blueprint.  
* Common concerns (safe HTTP, media handling, error classification) are implemented once in the abstract base.  
* Concrete providers only need to implement platform‑specific details, keeping their code short and focused.  
* The contract defines the full post lifecycle (`post`, `checkPostStatus`, `finalizePost`) and the possible states (`pending`, `ready`, `completed`).  

You now have a clear, beginner‑friendly view of how to build new social integrations quickly, reuse existing logic across projects, and maintain a consistent experience for end users.

[Next Chapter: REST API Controllers](08_rest_api_controllers_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)