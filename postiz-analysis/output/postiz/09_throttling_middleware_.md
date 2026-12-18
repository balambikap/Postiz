# Chapter 9: Throttling Middleware

[REST API Controllers](08_rest_api_controllers_.md)

## Why do we need a Throttling Middleware?

Imagine a user who wants to **post a message** on a social platform.  
If that user (or a bot) sends **hundreds of requests per minute**, the backend can become overloaded, slowing down every other user.  

A **throttling middleware** works like a **bouncer at a nightclub**:

* It watches how many people try to enter in a given time window.  
* If the limit is reached, it politely says “please wait” (HTTP 429 Too Many Requests).  
* Otherwise, it lets the request pass to the controller.

By limiting traffic, we protect our services from abuse, keep response times low, and ensure fair usage of API resources.

## Key concepts (explained for beginners)

| Concept | Plain‑English explanation |
|---------|---------------------------|
| **Throttling Middleware / Guard** | A piece of code that checks a request and decides whether to allow it or block it based on a rate limit. |
| **Rate limit** | A rule such as “max 90 requests per hour per user”. |
| **TTL (Time‑To‑Live)** | How long the counter for a request stays stored before it is automatically cleared. |
| **Redis** | An in‑memory data store that remembers the request counts across all servers. |
| **ThrottlerModule** | NestJS module that configures the middleware (limits, TTL, storage backend). |
| **ThrottlerGuard** | The built‑in guard class that the middleware uses to perform the check. |
| **429 Too Many Requests** | HTTP status code that tells the client it has exceeded its quota and must wait. |

## How to use the middleware to solve the “post many messages” use case

1. **Define a limit** (e.g., 90 posts per hour) when you configure `ThrottlerModule`.  
2. **Attach the guard** globally (or per‑route) in `main.ts` so every request passes through it.  
3. The guard extracts an identifier – usually the authenticated user’s ID or the client IP.  
4. It looks up a counter in Redis, increments it, and checks if the limit is exceeded.  
5. If the limit is exceeded, the guard throws a `TooManyRequestsException`; Nest’s global filter converts it to a **429** response.  
6. The request never reaches the controller, protecting the backend.

### Example: configuring the throttler (≤ 10 lines)

```ts
import { ThrottlerModule } from '@nestjs/throttler';
import { ThrottlerStorageRedisService } from '@nest-lab/throttler-storage-redis';
import { ioRedis } from '@gitroom/nestjs-libraries/redis/redis.service';

@Module({
  imports: [
    ThrottlerModule.forRoot({
      throttlers: [
        {
          ttl: 3600000,          // 1 hour in ms
          limit: 90,             // max 90 requests per hour
        },
      ],
      storage: new ThrottlerStorageRedisService(ioRedis), // Redis backend
    }),
  ],
})
export class AppModule {}
```

*Explanation*:  
- `ttl` = how long the counter lives.  
- `limit` = max requests allowed in that period.  
- The guard stores the count in Redis, so all servers share the same limits.

### Example: attaching the guard globally (≤ 5 lines)

```ts
async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  app.use(ThrottlerGuard);          // <‑‑ global throttling
  await app.listen(3000);
}
bootstrap();
```

*Explanation*: `ThrottlerGuard` runs before any controller, checking the rate limit for every incoming request.

### Example: a controller that creates a post (≤ 5 lines)

```ts
@Post()
async create(@GetOrgFromRequest() org, @Body() dto: CreatePostDto) {
  return this.postsService.create(org.id, dto);
}
```

*Explanation*: Even though the controller looks simple, the request first passes the throttler guard. If the user has already made 90 posts in the last hour, the guard returns `false` and Nest sends a **429** response without calling the controller.

## What happens under the hood? (step‑by‑step)

1. **`main.ts`** creates the Nest application (`NestFactory.create`).  
2. The **`ThrottlerGuard`** is attached via `app.use`, so it runs for **every** incoming HTTP request.  
3. For each request, the guard:  
   * extracts an identifier (e.g., JWT payload `userId` or IP address),  
   * builds a Redis key like `throttle:user:123`,  
   * reads the current count and the timestamp,  
   * increments the count and sets a TTL if the key does not exist,  
   * checks if the new count exceeds the configured `limit`.  
4. If the limit is exceeded, the guard **throws** a `TooManyRequestsException`.  
5. Nest’s **global filter** catches that exception and returns a **429** response with a JSON body (`{ message: "Too many requests" }`).  
6. If the request passes, the guard returns `true` and the request continues to the controller.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant NestFactory as NestFactory.create()
    participant Throttler as ThrottlerGuard
    participant HTTP as HTTP Server
    participant Controller as PostsController

    Bootstrap->>NestFactory: create(AppModule)
    NestFactory->>Throttler: attach global guard
    Throttler->>HTTP: intercept incoming request
    HTTP->>Throttler: check identifier & limit (Redis)
    alt limit not exceeded
        Throttler-->>HTTP: allow request (true)
        HTTP->>Controller: forward to PostsController
    else limit exceeded
        Throttler-->>HTTP: reject (429)
        HTTP-->>Bootstrap: 429 response logged
    end
```

*Explanation*:  
- The **Bootstrap** creates the Nest app and registers the throttler guard.  
- The **HTTP Server** receives a request and hands it to the **Throttler**.  
- The **Throttler** checks the limit in Redis; if OK, it lets the request pass to the **Controller**, otherwise it returns a **429** directly.

## Deeper look at the internal implementation

### 1️⃣ ThrottlerGuard source (simplified)

```ts
@Injectable()
export class ThrottlerGuard implements CanActivate {
  constructor(private readonly throttler: Throttler) {}

  async canActivate(context: ExecutionContext): Promise<boolean> {
    const request = context.switchToHttp().getRequest();
    const identifier = this.extractIdentifier(request); // userId or IP
    const key = `throttle:${identifier}`;

    // Redis operations (pipeline) are handled inside the Throttler service
    const allow = await this.throttler.throttle(identifier, key);
    return allow;
  }

  private extractIdentifier(request: Request) {
    // Example: read JWT payload; fallback to IP
    const auth = request.headers.authorization?.split(' ')[1];
    return auth ? decodeJwt(auth).userId : request.ip;
  }
}
```

*Explanation*:  
- `canActivate` is called for every request.  
- It extracts a unique identifier and asks the **Throttler** service whether the request should be allowed.

### 2️⃣ Throttler service (core logic)

```ts
@Injectable()
export class Throttler {
  constructor(private readonly storage: ThrottlerStorageRedisService) {}

  async throttle(identifier: string, key: string): Promise<boolean> {
    const now = Date.now();
    const ttl = this.storage.getTtl(key) ?? 3600000; // default 1 h
    const count = await this.storage.incr(key, ttl);
    return count <= this.limit;
  }
}
```

*Explanation*:  
- The service receives the identifier and the Redis key.  
- It reads the current TTL, increments the counter, and returns `true` if the count is still within the configured limit.

### 3️⃣ Registering the guard in `AppModule`

```ts
@Module({
  providers: [
    {
      provide: APP_GUARD,
      useClass: ThrottlerBehindProxyGuard, // wrapper that adds IP handling
    },
  ],
})
export class AppModule {}
```

*Explanation*: The `APP_GUARD` token tells Nest to use this guard for **all** routes. The wrapper adds extra logic (e.g., handling reverse‑proxy headers) before delegating to the core `ThrottlerGuard`.

## Quick recap

* **Throttling Middleware** limits how many requests a client can make in a time window.  
* It uses **Redis** to keep a shared counter across all servers.  
* The **ThrottlerModule** configures the limit and TTL; the **ThrottlerGuard** enforces the rule before any controller runs.  
* When the limit is exceeded, a **429** response is sent automatically, protecting the backend from overload.

You now have a clear, beginner‑friendly understanding of how to protect your API from traffic spikes using NestJS’s built‑in throttling middleware.

[Next Chapter: Configuration & Environment Checker](10_configuration___environment_checker_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)