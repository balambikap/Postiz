# Chapter 1: NestJS Application Bootstrap

## NestJS Application Bootstrap

Imagine you have a brand‑new backend service that must **start up**, **configure** itself, and then **listen** for HTTP requests.  
All the heavy lifting – wiring modules, setting global pipes/filters, loading external services, checking configuration – is done by one function called the **bootstrap**.  
In this chapter we’ll see how that function works, why it matters, and how you can use it to get a server running with just a few lines of code.

---

### Key Concepts

| Concept | What it does (in plain words) |
|---------|------------------------------|
| **Bootstrap function** | The entry point (`main.ts`) that creates the Nest app and starts the HTTP server. |
| **AppModule** | The root module that brings together all feature modules, providers, and controllers. |
| **NestFactory** | Helper that builds the application object from the root module. |
| **Global pipes** | Tools that automatically transform and validate incoming request data. |
| **Global filters** | Code that catches exceptions and returns proper HTTP responses. |
| **Middleware** | Functions that run before/after route handlers (e.g., compression, cookie parsing). |
| **External services** | Libraries like Sentry, Temporal, Redis that are initialized early so the app is ready. |
| **ConfigurationChecker** | Reads environment variables and warns you if something is missing. |

---

### How to Use the Bootstrap Abstraction

1. **Create the root module** (`AppModule`) – this is where you import other modules (see [NestJS Module System](02_nestjs_module_system_.md)).  
2. **Call `NestFactory.create`** with your module and desired options.  
3. **Apply global pipes, filters, and middleware** to the app instance.  
4. **Start listening** on a port – the framework handles the HTTP server for you.

#### Minimal bootstrap code (≤ 10 lines)

```ts
import { NestFactory } from '@nestjs/core';
import { AppModule } from './app.module';

async function bootstrap() {
  const app = await NestFactory.create(AppModule, {
    rawBody: true,
    cors: { credentials: true },
  });
  await app.listen(3000);
}
bootstrap();
```

*What happens?*  
- `NestFactory.create` builds the whole Nest application tree.  
- `app.listen` starts an HTTP server on port 3000 and returns a promise that resolves when the server is ready.

---

### Step‑by‑step Walkthrough of the Real `main.ts`

Below is a **high‑level, code‑light description** of what occurs when the `start()` function in `main.ts` runs.

1. **Environment prep** – sets `process.env.TZ` to UTC and installs the Temporal worker runtime.  
2. **Initialize external services** – e.g., Sentry (`initializeSentry`) and any other libs you need.  
3. **Create the Nest app** – `NestFactory.create(AppModule, {...})` builds the module graph.  
4. **Register global utilities** –  
   - `useGlobalPipes` adds a `ValidationPipe`.  
   - `useGlobalFilters` adds exception filters (`SubscriptionExceptionFilter`, `PostValidationExceptionFilter`, `HttpExceptionFilter`).  
   - `use` adds custom middleware for `/copilot`, `/posts`, `/public/automations`, and cookie parsing.  
5. **Load Swagger** – makes API documentation available.  
6. **Configure keep‑alive** – tweaks the HTTP server’s timeout values to avoid ALB 502 errors.  
7. **Start listening** – `app.listen(port)` launches the server, logs success, runs `checkConfiguration()`, then prints a friendly start‑up message.

---

### Internal Implementation (What’s Under the Hood?)

1. **`NestFactory.create`** (in `@nestjs/core`) does three things:  
   - Instantiates the **root module** (`AppModule`).  
   - Builds the **dependency injection tree** (providers, controllers, providers).  
   - Returns an **`ApplicationContext`** that holds the whole app.  

2. **Global pipes/filters/middleware** are attached via `app.useGlobalPipes`, `app.useGlobalFilters`, and `app.use`.  
   - Each of these methods simply stores the handler in the app’s internal list; they run **before** any route handler.  

3. **`app.listen`** creates an **HTTP server** (`http.createServer`) and tells Nest to forward incoming requests through the prepared pipeline.  

4. **External service initialization** (Sentry, Temporal, Redis) is performed **before** the app is created, so they are ready when the first request hits.

---

### Simple Sequence Diagram

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant NestFactory as NestFactory.create()
    participant AppModule as AppModule (src/app.module.ts)
    participant Middleware as Global Middleware
    participant HTTP as HTTP Server

    Bootstrap->>NestFactory: create(AppModule, options)
    NestFactory->>AppModule: instantiate modules & providers
    AppModule->>Middleware: apply global pipes, filters, middleware
    Middleware->>HTTP: start listening on port
    HTTP->>Bootstrap: ready (log)
```

*Only five participants – the diagram stays easy to read.*

---

### Putting It All Together

When you run `node dist/main.js` (or `ts-node src/main.ts`), the **bootstrap function**:

- Sets up the environment (timezone, Temporal worker).  
- Initializes external services (Sentry, etc.).  
- Creates the Nest application from `AppModule`.  
- Registers global pipes, filters, and middleware.  
- Starts the HTTP server and logs that the backend is running.

You now have a fully‑configured NestJS server ready to accept requests, with all the “plumbing” already in place.

---

## Conclusion

We’ve seen how the **NestJS Application Bootstrap** abstracts away the complex startup process into a single, easy‑to‑call function. By understanding this foundation, you can confidently build the rest of your backend – adding modules, controllers, and business logic – knowing the server is already wired, validated, and secure.

Ready to explore how NestJS organizes its **module system**? Follow the link below to the next chapter.

[Next Chapter: NestJS Module System](02_nestjs_module_system_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)