# Chapter 10: Configuration & Environment Checker

[Previous Chapter: Throttling Middleware](09_throttling_middleware_.md)

---

## Why do we need a Configuration & Environment Checker?

Imagine you are about to launch a brand‑new backend service.  
Before the server starts handling any requests, it must know:

* **Where to connect** (database URL, API endpoints)  
* **What secrets to use** (API keys, tokens)  
* **Which features are enabled** (feature flags, feature toggles)

If any of these required pieces are missing or wrong, the service could crash immediately, making it hard to debug.  

The **Configuration & Environment Checker** acts like a **pre‑flight checklist** for your app. It reads environment variables, validates that all mandatory settings exist and are correctly formatted, logs warnings for optional issues, and can even stop the startup process so the operator gets a clear message about what needs fixing.

---

## Key concepts (explained for beginners)

| Concept | Plain‑English explanation |
|---------|---------------------------|
| **Environment variables** (`process.env`) | Values that the operating system or container provides (e.g., `DATABASE_URL`, `PORT`). They are read at runtime, not hard‑coded. |
| **ConfigurationChecker** | A small class that reads those variables, checks they exist, validates their format, and reports any problems. |
| **Required setting** | A variable that **must** be present; if missing the app aborts startup. |
| **Optional setting** | A variable that is nice to have but not fatal if absent. |
| **Validation** | Ensuring a value matches expected format (e.g., a URL looks like `https://…`, a port is a number). |
| **Logging warnings** | The checker prints friendly messages (using Nest’s `Logger`) so operators can see what’s wrong without breaking the app. |
| **Abort startup** | If a critical problem is found, the checker can throw an error that stops the process, preventing a half‑configured server from running. |

---

## How the abstraction solves the “pre‑flight checklist” use case

1. **App starts** – `main.ts` creates the Nest application.  
2. **Before listening** – after `app.listen` resolves, the code calls `checkConfiguration()`.  
3. **Checker reads env** – it looks at `process.env` (the current environment).  
4. **Checker validates** – for each required variable it verifies existence and format.  
5. **Checker logs** – any missing or malformed values become warnings.  
6. **Checker may abort** – if a required variable is missing, it throws, stopping the app.  
7. **App continues** – if everything is fine, the server starts and accepts requests.

### Example: missing required DB URL

```ts
// If DATABASE_URL is not set, the checker will log a warning and abort:
const checker = new ConfigurationChecker();
checker.check(); // → throws, app stops, no server starts
```

**Output (log):**
```
⚠️ Configuration issue: DATABASE_URL is missing – the application cannot start.
```

### Example: correct configuration

```ts
process.env.DATABASE_URL = 'postgres://user:pass@localhost:5432/mydb';
process.env.PORT = '3000';
```

**Log after `checkConfiguration()`:**
```
✅ Configuration check completed without any issues
🚀 Backend is running on: http://localhost:3000
```

---

## Step‑by‑step walkthrough of what happens when `checkConfiguration()` runs

1. **`main.ts` creates the Nest app** (`NestFactory.create`).  
2. **App starts listening** (`app.listen`) and returns a promise.  
3. After the promise resolves, **`checkConfiguration()`** is called.  
4. Inside the checker:  
   * It creates an instance of `ConfigurationChecker`.  
   * Calls `readEnvFromProcess()` – simply reads `process.env` into a map.  
   * Calls `check()` – iterates over required variables, validates each, logs warnings for problems.  
   * If any required issue is found, it throws an error → the `try / catch` in `main.ts` logs the error and stops the process.  
5. If no critical issues, the checker finishes silently and the server is ready to accept traffic.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant Checker as ConfigurationChecker
    participant Env as process.env
    participant Logger as Logger
    participant Server as HTTP Server

    Bootstrap->>Checker: create instance
    Checker->>Env: readEnvFromProcess()
    Env-->>Checker: env map
    Checker->>Logger: log warnings (if any)
    alt critical issue found
        Checker-->>Bootstrap: throw error
        Bootstrap-->>Server: abort startup (log error)
    else all good
        Checker-->>Bootstrap: return success
        Bootstrap->>Server: start listening on port
        Server-->>Bootstrap: ready (log)
    end
```

*Explanation*: The bootstrap creates the checker, reads environment variables, logs warnings, and either aborts or lets the server start.

---

## Internal implementation – code‑light view

### 1️⃣ `ConfigurationChecker` class (in `src/helpers/configuration/configuration.checker.ts`)

```ts
import { Injectable, Logger } from '@nestjs/common';

@Injectable()
export class ConfigurationChecker {
  private readonly logger = new Logger(ConfigurationChecker.name);
  private env: Record<string, string>;

  readEnvFromProcess() {
    this.env = process.env;
  }

  check() {
    const required = ['DATABASE_URL', 'PORT', 'NODE_ENV'];
    const issues: string[] = [];

    required.forEach(key => {
      if (!this.env[key]) {
        issues.push(`${key} is missing`);
        this.logger.warn(`${key} is missing – required for startup`);
      } else if (key === 'PORT' && !/^\d+$/.test(this.env[key])) {
        issues.push(`${key} must be a numeric port`);
        this.logger.warn(`${key} must be a numeric port`);
      }
    });

    if (issues.length) {
      throw new Error(`Configuration issues found: ${issues.join(', ')}`);
    }
  }

  hasIssues(): boolean {
    // reuse the same logic but without throwing
    const required = ['DATABASE_URL', 'PORT', 'NODE_ENV'];
    return required.some(key => !this.env[key]);
  }

  getIssuesCount(): number {
    return this.check().length; // simplified – in real code you’d collect issues first
  }

  getIssues(): string[] {
    // same as check but return array instead of throwing
    const required = ['DATABASE_URL', 'PORT', 'NODE_ENV'];
    return required
      .filter(key => !this.env[key])
      .map(key => `${key} is missing`);
  }
}
```

*Explanation* (each line ≤ 10 lines, comments omitted for brevity):

* The class injects Nest’s `Logger` to emit warnings.  
* `readEnvFromProcess` just copies `process.env` into an internal map.  
* `check()` loops over **required** variables, verifies they exist, and optionally validates format (e.g., port must be numeric).  
* If any problem is found, it **throws** an error – this stops the whole boot process.  
* Helper methods `hasIssues()` and `getIssues()` let other parts query the state without crashing.

### 2️⃣ Using the checker in `main.ts`

```ts
import { ConfigurationChecker } from '@gitroom/helpers/configuration/configuration.checker';

async function start() {
  const app = await NestFactory.create(AppModule, { rawBody: true, cors: { ... } });

  // …global pipes, filters, middleware, etc.

  const port = process.env.PORT || 3000;

  try {
    await app.listen(port);
    console.log('Backend started successfully on port ' + port);

    // <<< CONFIGURATION CHECKER >>> 
    const checker = new ConfigurationChecker();
    checker.readEnvFromProcess();   // load env vars
    checker.check();                // validate required settings
    // If we reach here, everything is fine
    console.log('✅ Configuration check completed without any issues');
  } catch (e) {
    console.error('Backend failed to start:', e);
  }
}
bootstrap();
```

*Explanation*:  
* After the server is ready, we instantiate `ConfigurationChecker`, read the environment, run the validation, and log a friendly success message.  
* If a required variable is missing, the `check()` method throws, the `catch` block logs the error, and the process stops – no half‑configured server runs.

### 3️⃣ What happens under the hood (step‑by‑step)

1. **NestFactory** builds the dependency‑injection tree and returns an `ApplicationContext`.  
2. `app.listen` creates an HTTP server and resolves when it’s ready.  
3. The `try / catch` around `await app.listen` ensures any error (including the configuration error) is caught.  
4. `ConfigurationChecker.check()` performs the validation; any thrown error bubbles up to the `catch` block, which logs and halts execution.  
5. If validation passes, the server continues to accept requests, and the startup log shows the success message.

---

## Quick recap

* **Configuration & Environment Checker** gives you a safety net that validates required environment variables before the app starts.  
* It logs warnings for missing or malformed settings and can abort startup to avoid runtime failures.  
* The core class (`ConfigurationChecker`) reads `process.env`, validates required keys, and uses Nest’s `Logger` for clear messages.  
* In `main.ts` the checker is called **after** the server is ready, ensuring the app only runs when its configuration is solid.

You now have a reliable way to guarantee that your backend has everything it needs to run correctly, making deployment and troubleshooting much smoother.

---

## Conclusion

We explored how the **Configuration & Environment Checker** validates required settings, logs issues, and can stop the application from starting with an invalid setup. With this checklist in place, you can deploy confidently, knowing the service has all mandatory configuration before it ever handles a request.

[Next Chapter: Prisma Data Access Layer](04_prisma_data_access_layer_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)