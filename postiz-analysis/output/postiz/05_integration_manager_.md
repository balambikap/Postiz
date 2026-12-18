# Chapter 5: Integration Manager

[Previous Chapter: Prisma Data Access Layer](04_prisma_data_access_layer_.md)

## Why do we need an Integration Manager?

Imagine a **reception desk** that knows every social platform (Twitter, Instagram, TikTok, …).  
When a user wants to “add a new channel”, the desk hands them the right **key** (provider) for that platform, hides the keys they don’t need, and can even swap an old key for a new one without the user noticing.  

The **Integration Manager** is that reception desk. It centralizes all integration concerns, decides which providers are active, hidden, or need migration, and supplies helpers for connecting, refreshing, and calling provider methods.

---

## Key concepts (explained in plain words)

| Concept | What it means (beginner friendly) |
|---------|-----------------------------------|
| **Provider** | A class that knows how to talk to a specific social platform (e.g., the “key” for Instagram). |
| **Integration** | The whole connection to a platform – the manager groups the provider(s) that belong together. |
| **Hidden provider** | A provider that is not shown in the UI. The manager checks the `HIDDEN_PROVIDERS` environment variable to decide. |
| **Migration target** | When you want to move from an old provider to a new one, the manager tells you which new provider to use. |
| **Callable** | Some provider methods can be run from the dashboard (e.g., “post”, “refresh”). The manager checks if the method exists and is allowed. |
| **Automation** | Actions that can be scheduled (e.g., “send welcome email”). The manager lists which providers support which automations. |
| **Plug** | Small features attached to a provider (e.g., “schedule posts”). The manager exposes them as a list. |
| **Rules description** | Human‑readable text that explains the rules for each provider (used in UI). |
| **Linkable socials** | Providers you can connect just by clicking a link – no extra setup needed. |

---

## Solving the “add a new social channel” use case

1. **List all available integrations** – the manager returns every provider that is not hidden.  
2. **Check if the desired platform is hidden** – if it is, the user cannot add it.  
3. **See which actions (tools) the provider offers** – to know what the user can do with that channel.  
4. **If a migration is needed** – ask the manager for the target provider and guide the user to reconnect.  

### Example: listing integrations and checking visibility

```ts
// main.ts (simplified)
import { IntegrationManager } from '@gitroom/nestjs-libraries/integrations/integration.manager';
import { NestFactory } from '@nestjs/core';
import { AppModule } from './app.module';

async function bootstrap() {
  const app = await NestFactory.create(AppModule);
  const manager = app.get(IntegrationManager);

  // 1️⃣ Get all integrations that are visible to the user
  const all = await manager.getAllIntegrations();
  console.log('Visible integrations:', all.social.map(i => i.identifier));

  // 2️⃣ Is Instagram hidden?
  const instagram = all.social.find(i => i.identifier === 'instagram');
  if (instagram) {
    console.log(`Instagram hidden? ${instagram.isHidden}`);
  }

  // 3️⃣ What tools can we use with Instagram?
  const tools = manager.getAllTools();
  console.log('Instagram tools:', tools.instagram);
}
bootstrap();
```

*What happens?*  
- The manager reads the environment, filters out hidden providers, and returns a list.  
- We look for “instagram” in that list and see if it’s hidden.  
- We then ask the manager for the tools (actions) that Instagram provides.

Both code blocks are **≤ 10 lines** and include comments that explain each step.

---

## How the Integration Manager works under the hood

When you call a method on `IntegrationManager`, the following steps occur:

1. **Read configuration** – environment variables (`HIDDEN_PROVIDERS`, `MIGRATE_PROVIDERS`, etc.) are split into arrays.  
2. **Filter the provider list** – hide providers that match `HIDDEN_PROVIDERS`.  
3. **Determine migration target** – look for a matching entry in `MIGRATE_PROVIDERS`.  
4. **Gather data** – for each provider, collect name, tooltip, editor UI, and other metadata.  
5. **Return the structured result** – the caller receives a clean object that can be displayed in the UI.

### Simple sequence diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant Manager as IntegrationManager
    participant Providers as SocialIntegrationList
    participant Env as Environment Variables
    participant UI as HTTP UI

    Bootstrap->>Manager: getAllIntegrations()
    Manager->>Env: read HIDDEN_PROVIDERS, MIGRATE_PROVIDERS
    Env-->>Manager: arrays of identifiers
    Manager->>Providers: filter out hidden ones
    Providers-->>Manager: filtered list
    Manager-->>Bootstrap: structured response
    Bootstrap->>UI: render integration list
```

*Explanation*:  
- The bootstrap (your `main.ts`) asks the manager for integrations.  
- The manager reads the environment, filters the provider list, and builds a tidy response.  
- The UI then shows the list to the user.

---

## Deeper look at the core implementation

Below are simplified excerpts from the actual `integration.manager.ts` file. Each block is kept under 10 lines and heavily commented for clarity.

### 1️⃣ Hidden provider check

```ts
// integration.manager.ts
@Injectable()
export class IntegrationManager {
  // Returns true if the given provider identifier is listed in HIDDEN_PROVIDERS
  isHiddenProvider(identifier: string) {
    const hiddenList = (process.env.HIDDEN_PROVIDERS || '')
      .split(',')                 // split the comma‑separated string
      .map(p => p.trim())         // remove surrounding spaces
      .filter(Boolean)            // drop empty entries
      .includes(identifier);      // final true/false result
    return hiddenList;
  }
}
```

*What it does*: reads the env var, splits it, cleans each piece, and checks if the identifier exists.

### 2️⃣ Get migration target (old → new provider)

```ts
  getMigrationTarget(identifier: string): string | undefined {
    const migrations = (process.env.MIGRATE_PROVIDERS || '')
      .split(',')
      .map(p => p.trim().split(':'))          // ["old","new"]
      .filter(([from, to]) => from === identifier && !!to);

    const target = migrations.find(([from, to]) => to !== identifier && to !== undefined);
    return target ? target[1] : undefined;      // return the new identifier
  }
}
```

*What it does*: looks for a “old:new” pair where the old identifier matches the argument, then returns the new identifier.

### 3️⃣ List all tools (actions) per provider

```ts
  getAllTools(): {
    [key: string]: {
      description: string;
      dataSchema: any;
      methodName: string;
    }[];
  } {
    return socialIntegrationList.reduce(
      (acc, cur) => ({
        ...acc,
        [cur.identifier]: Reflect.getMetadata('custom:tool', cur.constructor.prototype) || [],
      }),
      {}
    );
  }
```

*What it does*: iterates over every provider, pulls the `custom:tool` metadata (defined elsewhere), and builds an object keyed by provider identifier.

### 4️⃣ Dashboard‑callable check (can this method be run from the UI?)

```ts
  isDashboardCallable(provider: SocialProvider, methodName: string) {
    // Does the method exist on the provider class?
    if (typeof (provider as any)[methodName] !== 'function') {
      return false;
    }

    // Is it a tool (allowed) or a dashboard function (marked via metadata)?
    const tools = this.getAllTools()[provider.identifier] ?? [];
    const isTool = tools.some(t => t.methodName === methodName);

    const isDashboardFn = !!Reflect.getMetadata(
      'custom:dashboard_function',
      provider.constructor.prototype,
      methodName
    );

    return isTool || isDashboardFn;
  }
}
```

*What it does*: verifies the method exists, then checks if it’s a tool or a special dashboard function.

---

## Quick recap

- The **Integration Manager** is a central reception desk that knows every social platform.  
- It hides providers, decides which ones are active, and can migrate old providers to new ones.  
- It supplies helpers for connecting, refreshing, and calling provider methods, and decides which methods are available from the dashboard.  
- Key concepts include **providers**, **hidden providers**, **migration targets**, **callable methods**, **automations**, **plugs**, **rules descriptions**, and **linkable socials**.  

You now have a clear picture of how the manager works and how to use it to add, manage, or migrate social channels in your application.

[Next Chapter: Social Abstract Base](06_social_abstract_base_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)