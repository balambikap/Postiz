# Chapter 4: Prisma Data Access Layer

[Previous Chapter: Temporal Workflow Engine](03_temporal_workflow_engine_.md)

---

## Why do we need a Data Access Layer?

Imagine a **user‑sign‑up flow**:

1. A new user registers on the website.  
2. We must store their profile in the database.  
3. We also need to send a welcome email and maybe schedule a follow‑up task.

If we wrote raw SQL every time, the code would become messy, error‑prone, and would break whenever the database schema changes.  

The **Prisma Data Access Layer** acts like a set of **specialized librarians**.  
You ask a librarian (a service) for a specific entity – e.g., *User* or *Post* – and the librarian fetches, stores, and organizes the data for you, handling all the low‑level details.

---

## Key Concepts (Beginner Friendly)

| Concept | What it means (in plain words) |
|---------|--------------------------------|
| **Prisma Client** | A type‑safe generated library that knows the shape of your database tables. It lets you write JavaScript/TypeScript queries without writing SQL. |
| **Service** | A business‑logic wrapper (the “librarian”) that groups related repository calls and adds extra steps like sending emails. |
| **Repository** | The low‑level object that actually talks to the database (reads and writes rows). |
| **Transaction** | A group of database operations that either all succeed together or all roll back, ensuring data consistency. |
| **Model** | A representation of a table (e.g., `User`, `Post`). Prisma creates these models from your schema. |

---

## Solving the “User Sign‑Up” Use Case

Below is a minimal, beginner‑friendly example that shows how the Prisma DAL helps us:

### 1️⃣ Create a **UserService** that uses the Prisma client

```ts
import { PrismaService } from '@gitroom/nestjs-libraries/database/prisma/prisma.service';
import { Injectable } from '@nestjs/common';

@Injectable()
export class UserService {
  constructor(private readonly prisma: PrismaService) {}

  // Input: email & name
  // Output: the newly created User record
  async createUser(email: string, name: string) {
    return this.prisma.user.create({ data: { email, name } });
  }
}
```

*What happens?*  
- `UserService` receives the `PrismaService`.  
- When `createUser` is called, Prisma translates the request into a safe, typed query and stores the new row.  
- The returned object is a JavaScript `User` instance, ready for further use.

### 2️⃣ Wrap multiple steps in a **Transaction**

```ts
async registerUser(email: string, name: string) {
  return this.prisma.$transaction(async (tx) => {
    const user = await tx.user.create({ data: { email, name } });
    await tx.email.create({ data: { to: email, subject: 'Welcome', body: 'Hello!' } });
    return user;               // everything succeeded
  });
}
```

*What happens?*  
- `$transaction` starts a database transaction.  
- Both the `user` and `email` creates run inside the same transaction.  
- If any step fails, the whole transaction rolls back, keeping data consistent.

### 3️⃣ Register the **DatabaseModule** (the “librarian registry”)

```ts
@Global()
@Module({
  providers: [PrismaService],
})
export class DatabaseModule {}
```

*What happens?*  
- The `@Global()` decorator makes `PrismaService` available everywhere without extra imports.  
- Nest creates a single `PrismaService` instance that holds the `PrismaClient`.

---

## Internal Implementation – What’s Under the Hood?

When the Nest application boots (`main.ts`), the following steps occur:

1. **`NestFactory.create(AppModule)`** builds the module graph.  
2. **`DatabaseModule`** registers the `PrismaService` provider.  
3. **`PrismaService`** extends the generated `PrismaClient`, exposing typed methods (`user.create`, `user.findMany`, …).  
4. When a service method like `createUser` is invoked, it calls the corresponding repository method, which in turn uses the `PrismaClient` to run the generated query against the database.  
5. If a transaction is requested (`$transaction`), Prisma opens a temporary transaction scope, runs all queries, and either commits or rolls back.

### Simple Sequence Diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant NestFactory as NestFactory.create()
    participant PrismaService as PrismaService
    participant PrismaClient as PrismaClient
    participant HTTP as HTTP Server
    Bootstrap->>NestFactory: create(AppModule)
    NestFactory->>PrismaService: register PrismaService
    PrismaService->>PrismaClient: connect to DB
    PrismaClient-->>PrismaService: ready
    PrismaService-->>NestFactory: ready
    NestFactory->>HTTP: start listening
    HTTP-->>Bootstrap: server ready (log)
```

*Explanation*:  
- The bootstrap creates the Nest app.  
- The app registers the Prisma service, which establishes a connection to the database.  
- Once ready, the HTTP server starts listening, and the whole system is prepared for data access.

### Deeper Look at the Core Files

**`DatabaseModule`** (libraries/nestjs-libraries/src/database/prisma/database.module.ts)

```ts
@Global()
@Module({
  providers: [PrismaService],
})
export class DatabaseModule {}
```

*Why this matters*:  
- The `@Global()` decorator tells Nest this module’s providers are singletons for the whole app, so any other module can inject `PrismaService` without importing the module again.

**`PrismaService`** (libraries/nestjs-libraries/src/database/prisma/prisma.service.ts)

```ts
import { Injectable } from '@nestjs/common';
import { PrismaClient } from '@prisma/client';

@Injectable()
export class PrismaService extends PrismaClient {
  async createUser(email: string, name: string) {
    return this.user.create({ data: { email, name } });
  }
}
```

*Why this matters*:  
- By extending `PrismaClient`, we get all the generated CRUD methods (`findUnique`, `create`, `update`, …) plus our own convenience helpers.  
- Each method is just a thin wrapper around the generated query, keeping the code clean and type‑safe.

---

## Quick Recap

- The **Prisma Data Access Layer** abstracts raw SQL with a type‑safe client.  
- **Services** (librarians) expose high‑level actions like `createUser`.  
- **Repositories** handle the low‑level database calls.  
- **Transactions** guarantee atomicity across multiple operations.  
- The **DatabaseModule** registers the `PrismaService` globally, making it easy to inject anywhere.

You now have a reliable way to store and retrieve data for any feature – from user profiles to post collections – without worrying about SQL details or schema changes.

---

## Conclusion

We’ve explored how the Prisma Data Access Layer simplifies database interactions by providing a clean, type‑safe API through services and repositories. With this layer in place, your application can safely create, read, update, and delete data, even within transactions, while keeping the codebase maintainable.

Ready to see how different systems in your app talk to each other? Follow the link below to the next chapter.

[Next Chapter: Integration Manager](05_integration_manager_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)