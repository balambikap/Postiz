# Chapter 3: Temporal Workflow Engine

[Previous Chapter: NestJS Module System](02_nestjs_module_system_.md)

---

## Why a Temporal Workflow Engine?

Imagine you have a background job that needs to **send a welcome email**, **wait 24 hours**, then **send a reminder**.  
If you write this logic with plain timers or threads, the job can crash, lose its state, or run forever.  

The **Temporal Workflow Engine** acts like a **conductor**:

* It defines reusable units of work (**activities**) and long‑running sequences (**workflows**).  
* It can **pause**, **resume**, and **retry** those sequences safely.  
* It handles retries, timeouts, and persistence for you, so you can focus on the business logic instead of thread management.

> **Concrete use case** – a “welcome‑email” workflow:  
> 1. Activity: `sendWelcomeEmail` (immediate).  
> 2. Wait 24 h.  
> 3. Activity: `sendReminderEmail`.  
> If the worker crashes after step 1, the workflow is automatically replayed and continues from the wait step.

---

## Key Concepts (Beginner Friendly)

| Concept | Plain‑English Explanation |
|---------|---------------------------|
| **Activity** | A small, stateless function that does a single piece of work (e.g., send an email). |
| **Workflow** | A series of activities that can have pauses (waits) and retries. Think of it as a recipe. |
| **Task Queue** | The name of the channel where a workflow runs; multiple queues let you separate different types of work. |
| **Worker** | A process that listens to a task queue, runs activities, and coordinates workflows. |
| **Activity Class** | A class decorated with `@Activity()` that groups related activities. |
| **Workflow Definition** | A class decorated with `@Workflow()` that declares the steps (activities + waits). |
| **Worker Concurrency** | How many activities a worker can run at the same time. The engine splits this across multiple worker instances. |

---

## Using the Engine to Solve the Use Case

1. **Create an activity class** that contains the actual work.  
2. **Define a workflow class** that calls the activity and adds a wait.  
3. **Register a Temporal module** (the engine) in your Nest app.  
4. **Start a worker** (usually via the `main.ts` bootstrap).  

### Minimal Activity (≤ 10 lines)

```ts
import { Activity } from '@nestjs/temporal';

@Activity()
export class SendEmailActivity {
  async execute(email: string, subject: string, body: string) {
    // pretend we send an email here
    console.log(`📧 Sent to ${email}: ${subject}`);
  }
}
```

*Explanation*: The `@Activity()` decorator tells Temporal this class contains callable activities. The `execute` method is what the worker will run.

### Minimal Workflow (≤ 10 lines)

```ts
import { Workflow } from '@nestjs/temporal';
import { SendEmailActivity } from './send-email.activity';

@Workflow({ taskQueue: 'email' })
export class WelcomeWorkflow {
  @WorkflowStep()
  async run(email: string) {
    const activity = new SendEmailActivity();
    await activity.execute(email, 'Welcome!', 'Your account is ready.');
    // wait 24 hours before next step
    await new Promise(res => setTimeout(res, 24 * 60 * 60 * 1000));
    await activity.execute(email, 'Reminder', 'Don\'t forget to complete your profile.');
  }
}
```

*Explanation*: The `@Workflow` decorator creates a workflow named `WelcomeWorkflow` that runs on the `email` task queue. It performs two activities with a 24‑hour pause in between.

### Registering the Temporal Module (≤ 10 lines)

```ts
import { TemporalModule } from 'nestjs-temporal-core';
import { WelcomeModule } from './welcome.module';

export const getWelcomeModule = (isWorker: boolean) => 
  TemporalModule.register({
    isGlobal: true,
    connection: { address: 'localhost:7233' },
    taskQueue: 'email',
    workers: isWorker
      ? [{ identifier: 'main', maxConcurrentJob: 5 }]
      : [],
  });
```

*Explanation*: This registers Temporal globally, points to a local Temporal server, and tells it to run workers on the `email` queue when `isWorker` is true (i.e., when you start the worker process).

### Starting the Worker (in `main.ts`)

```ts
import { NestFactory } from '@nestjs/core';
import { AppModule } from './app.module';
import { getWelcomeModule } from './welcome.module';

async function bootstrap() {
  const app = await NestFactory.create(AppModule, {
    rawBody: true,
  });
  // start a worker process (simplified)
  const workerModule = getWelcomeModule(true);
  await app.init();               // boots the Nest context
  await workerModule.register();  // launches the Temporal worker
  await app.listen(3000);
}
bootstrap();
```

*Explanation*: `NestFactory.create` builds the Nest app, `getWelcomeModule(true)` creates the Temporal worker configuration, and `app.listen` starts the HTTP server while the worker runs in the background.

---

## What Happens Under the Hood? (Step‑by‑Step)

1. **`main.ts` calls `NestFactory.create(AppModule)`** – Nest builds the module graph.  
2. **`TemporalModule.register(...)`** is executed, creating a **Temporal client** and a **worker** that listens to the `email` task queue.  
3. The **worker** registers each activity class (`SendEmailActivity`) and each workflow (`WelcomeWorkflow`) with Temporal.  
4. When a **HTTP request** triggers the workflow (e.g., via a controller), Nest **serializes** the workflow execution and sends it to Temporal.  
5. Temporal **persists** the workflow state, schedules the wait, and guarantees that if a worker crashes, the workflow is **re‑executed** on any available worker.  

### Simple Sequence Diagram (≤ 5 participants)

```mermaid
sequenceDiagram
    participant Bootstrap as main.ts (Bootstrap)
    participant NestFactory as NestFactory.create()
    participant TemporalModule as TemporalModule.register()
    participant Worker as Temporal Worker
    participant HTTP as HTTP Server

    Bootstrap->>NestFactory: create(AppModule)
    NestFactory->>TemporalModule: register({taskQueue:'email', workers:true})
    TemporalModule->>Worker: start listening on 'email' queue
    Worker->>HTTP: receive workflow command (via HTTP)
    HTTP->>Bootstrap: ready (log)
```

*Explanation*: The bootstrap creates the Nest app, which registers Temporal and starts a worker. The worker then receives a workflow command (triggered by an HTTP request) and executes it.

---

## Deeper Look at the Core Implementation

The heavy lifting lives in `libraries/nestjs-libraries/src/temporal/temporal.module.ts` (the file you saw earlier). Below is a **simplified** view of how it registers workers:

```ts
// libraries/nestjs-libraries/src/temporal/temporal.module.ts
import { TemporalModule } from 'nestjs-temporal-core';
import { socialIntegrationList } from '@gitroom/nestjs-libraries/integrations/integration.manager';
import { emailQueues } from '@gitroom/nestjs-libraries/temporal/email.queues';

export const getTemporalModule = (
  isWorkers: boolean,
  path?: string,
  activityClasses?: any[]
) => {
  const excludeQueues = (process.env.EXCLUDE_QUEUE || '')
    .split(',')
    .map(s => s.trim())
    .filter(Boolean);

  const divider = Math.max(1, Number(process.env.WORKER_CONCURRENCY_DIVIDER) || 1);

  return TemporalModule.register({
    isGlobal: true,
    connection: {
      address: process.env.TEMPORAL_ADDRESS || 'localhost:7233',
      ...(process.env.TEMPORAL_TLS === 'true' ? { tls: true } : {}),
      ...(process.env.TEMPORAL_API_KEY ? { apiKey: process.env.TEMPORAL_API_KEY } : {}),
      namespace: process.env.TEMPORAL_NAMESPACE || 'default',
    },
    taskQueue: 'main',
    logLevel: 'error',
    ...(isWorkers
      ? {
          workers: [
            // main worker (no specific queue)
            { identifier: 'main', maxConcurrentJob: undefined },

            // integration workers (activities only)
            ...socialIntegrationList
              .filter(f => f.identifier.indexOf('-') === -1)
              .map(f => ({
                integration: f,
                taskQueue: f.identifier.split('-')[0],
                ...(f.identifier.split('-')[0] === 'main' ? { workflowsPath: path! } : {}),
                activityClasses: activityClasses!,
                autoStart: true,
                workerOptions: {
                  maxHeartbeatThrottleInterval: '15s',
                  maxConcurrentActivityTaskExecutions:
                    f.maxConcurrentJob ? Math.max(1, Math.floor(f.maxConcurrentJob / divider)) : 1000000,
                },
              }))
              .filter(({ taskQueue }) => !excludeQueues.includes(taskQueue)),
            // email‑only workers (rate‑limited)
            ...Object.values(emailQueues)
              .filter(({ taskQueue }) => !excludeQueues.includes(taskQueue))
              .map(({ taskQueue, perSecond }) => ({
                taskQueue,
                activityClasses: activityClasses!,
                autoStart: true,
                workerOptions: {
                  maxConcurrentActivityTaskExecutions: 10,
                  maxTaskQueueActivitiesPerSecond: perSecond,
                },
              })),
          ],
        : {}),
  });
};
```

*Key points for beginners*:

* **`isWorkers`** decides whether this module creates worker processes (true) or only registers activities (false).  
* **`excludeQueues`** lets you pin a queue to a single server by listing its name in the environment variable `EXCLUDE_QUEUE`.  
* **`divider`** spreads the global concurrency limit across multiple worker instances, keeping the total number of concurrent activities correct.  
* **`workerOptions`** fine‑tune heartbeat timing and activity limits for each queue.

### How the Worker Is Started

When `getWelcomeModule(true)` is called, the `TemporalModule` internally does:

```ts
// pseudo‑code from the library
if (isWorkers) {
  // spawn a child process that runs the Temporal SDK worker
  const child = spawn('node', ['worker.js', '--queue', 'email']);
  child.on('error', err => console.error('Worker error', err));
}
```

The **worker script** (`worker.js`) loads the Temporal SDK, registers the activities and workflows defined in the module, and then **listens** for tasks on the specified queue. If the process crashes, Temporal will automatically retry the workflow execution on any other worker that becomes available.

---

## Quick Recap

* **Activities** are tiny functions; **workflows** are recipes that can pause and retry.  
* The **Temporal Workflow Engine** abstracts away thread management, retries, and state persistence.  
* You define activities and workflows, register a Temporal module, and start a worker – the rest is handled for you.  
* The engine runs in the background, persists workflow state, and guarantees reliable execution even when workers fail.

---

## Conclusion

We now understand how the **Temporal Workflow Engine** lets us write reliable, long‑running background jobs without worrying about threads, queues, or manual retries. With activities and workflows defined, the engine handles the heavy lifting, and NestJS integrates it smoothly via a dedicated module.

[Next Chapter: Prisma Data Access Layer](04_prisma_data_access_layer_.md)

---

Generated by [AI Codebase Knowledge Builder](https://github.com/The-Pocket/Tutorial-Codebase-Knowledge)