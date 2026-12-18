# Chapter 8: REST API Controllers

[Social Provider Contract](07_social_provider_contract_.md)

## Why do we need REST API Controllers?

Imagine a user wants to **publish a post** on a social platform (Twitter, Instagram, …).  
The user’s browser or mobile app sends an HTTP request to our backend.  
The **REST API Controller** is the first piece of code that receives that request, checks that it makes sense, and then forwards the work to the right service.  

In short, controllers are the *traffic directors* that turn an HTTP call into a piece of business logic.

---

## Key concepts (explained for beginners)

| Concept | Plain‑English explanation |
|---------|---------------------------|
| **Controller** | A class that receives HTTP requests, runs a method, and sends a response. |
| **Route** | The combination of a URL path (e.g., `/posts`) and an HTTP verb (e.g., `POST`). |
| **DTO (Data Transfer Object)** | A typed object that describes the shape of the request body; Nest validates it automatically. |
| **Service** | Business‑logic layer that receives data from the controller and calls the provider. |
| **Provider** | Concrete class that implements the **Social Provider Contract**; knows how to talk to a specific platform. |
| **Decorator** | Special annotation (`@Post`, `@Get`) that tells Nest which route to handle. |
| **Swagger** | Documentation that is generated automatically from the controller’s decorators, so front‑end developers see the API contract. |

---

## Solving the “publish a post” use case

1. **User sends** `POST /posts` with a JSON body: `{ "message": "Hello world!", "media": "https://example.com/img.jpg" }`.  
2. **Controller** receives the request, validates the DTO, and calls `postsService.create`.  
3. **Service** creates a database record and then calls `provider.post` (the concrete implementation of the Social Provider Contract).  
4. **Provider** uses the safe `fetch` helper (from the abstract base) to send the request to the platform’s API, handling authentication and errors.  
5. The platform replies with a success or error; the provider returns that result.  
6. **Service** returns the created post ID to the controller, which sends a JSON response back to the user.

### Example: Controller (≤ 10 lines)

```ts
@Post()
async createPost(@GetOrgFromRequest() org, @Body() dto: CreatePostDto) {
  return this.postsService.create(org.id, dto);
}
```

*Explanation*:  
- `@Post()` tells Nest this method handles `POST /posts`.  
- `@GetOrgFromRequest()` injects the organization the user belongs to.  
- `@Body() dto` receives the validated request body.  
- The method simply forwards the work to `postsService`.

### Example: DTO (≤ 10 lines)

```ts
export class CreatePostDto {
  @IsNotEmpty() message: string;
  @IsOptional() media?: string;
}
```

*Explanation*:  
- `@IsNotEmpty()` ensures `message` is not blank.  
- `@IsOptional()` allows `media` to be omitted.  
- Nest automatically checks these rules before the controller runs.

### Example: Service (≤ 10 lines)

```ts
async create(orgId: string, dto: CreatePostDto) {
  // 1️⃣ Save the post in the database
  const post = await this.prisma.post.create({ data: dto });
  // 2️⃣ Tell the social provider to publish it
  await this.provider.post(this.providerToken, {
    message: dto.message,
    media: dto.media,
  });
  return post;
}
```

*Explanation*:  
- The service persists the post using Prisma (the data‑access layer).  
- It then calls the provider’s `post` method, passing the auth token and the post data.

### Example: Provider (≤ 10 lines)

```ts
async post(token: string, details: any) {
  const resp = await this.fetch('https://api.example.com/post', {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
    body: JSON.stringify(details),
  });
  return resp;
}
```

*Explanation*:  
- The provider re‑uses the inherited `fetch` method, which adds SSRF protection and logging.  
- It sends a `POST` request with the required `Authorization` header and JSON payload.  
- The raw `Response` object is returned to the caller.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Controller
    participant Service
    participant Provider
    participant HTTP
    Controller->>Service: createPost(...)
    Service->>Provider: post(...)
    Provider->>HTTP: send request
    HTTP-->>Provider: response
    Provider-->>Service: result
    Service-->>Controller: response
```

*Explanation*:  
- The **Controller** triggers the flow.  
- **Service** delegates to the **Provider**.  
- **Provider** talks to the **HTTP** server (the platform API).  
- The **HTTP** server replies, and the **Provider** passes the result back through **Service** to **Controller**.

---

## What happens under the hood?

1. **Nest registers the controller** when the module is loaded (see `app.module.ts`).  
2. The **`@Post()` decorator** creates a route entry (`POST /posts`).  
3. When an HTTP request arrives, Nest matches the URL and method to this route.  
4. Nest **validates the DTO** using class‑validator before the controller method runs.  
5. The controller method executes, calling the service.  
6. The service invokes the provider’s `post` method.  
7. The provider’s `fetch` method (defined in `SocialAbstract`) adds a heartbeat log, uses the SSRF‑safe dispatcher, and checks the HTTP status.  
8. On success, the response is returned; on error, a typed exception (`BadBody`, `RefreshToken`, …) is thrown and handled by global filters.  

### Code‑light walkthrough (files)

**Controller file** – `src/api/routes/posts.controller.ts` (excerpt):

```ts
@Post()
async createPost(@GetOrgFromRequest() org, @Body() dto: CreatePostDto) {
  return this.postsService.create(org.id, dto);
}
```

*What this does*: registers the route, receives the organization and DTO, and forwards to the service.

**Service file** – `src/api/services/posts.service.ts` (excerpt):

```ts
async create(orgId: string, dto: CreatePostDto) {
  const post = await this.prisma.post.create({ data: dto });
  await this.provider.post(this.providerToken, {
    message: dto.message,
    media: dto.media,
  });
  return post;
}
```

*What this does*: saves the post in the database and tells the provider to actually publish it.

**Provider file** – `src/api/integrations/twitter.provider.ts` (excerpt):

```ts
export class TwitterProvider extends SocialProvider {
  identifier = 'twitter';
  async post(token: string, details: any) {
    const resp = await this.fetch('https://api.twitter.com/2/posts', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(details),
    });
    return resp;
  }
}
```

*What this does*: inherits the safe `fetch` from `SocialAbstract` and adds the platform‑specific endpoint and header.

---

## Quick recap

- **Controllers** receive HTTP requests and route them to the right method.  
- **DTOs** make sure the incoming data is correctly shaped and validated.  
- **Services** contain business logic and call the **Provider** (which implements the Social Provider Contract).  
- **Providers** use the shared `fetch` helper to talk safely to external platforms.  
- The whole flow is orchestrated by Nest’s routing and dependency‑injection system, keeping the code clean and reusable.

You now know how a simple HTTP call becomes a fully‑validated, logged, and error‑handled operation that talks to a social platform.

[Next Chapter: Throttling Middleware](09_throttling_middleware_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)